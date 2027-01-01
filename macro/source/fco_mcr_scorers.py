"""독립형 내 팀 득점자 OCR 모듈 (백그라운드 스레드 처리).

미니PC 부담으로 기능이 필요 없을 경우:
1) fco_mcr_config.py 의 SCORER_OCR_ENABLED = False 로 설정하면 스레드/감시/OCR이 전부 비활성화됩니다.
2) 또는 이 파일 import 및 호출 3곳(reset / check_and_queue / get_my_scorers)만 제거하면 완전히 분리됩니다.
"""

import difflib
import os
import re
import threading
import time
from datetime import datetime
from queue import Empty, Full, Queue

import cv2
import numpy as np
import pyautogui
import pytesseract

import fco_mcr_config as config
from fco_mcr_common import find_image_in_frame

_lock = threading.Lock()
_ocr_queue = Queue(maxsize=4)
_idle_event = threading.Event()
_idle_event.set()
_worker_started = False

_accumulated = []          # [{"minute": "13'", "playerName": "즐라탄"}, ...]
_seen_keys = set()         # {(player_norm, minute_norm)}
_hit_counts = {}           # {(player_norm, minute_norm): 관측 횟수}
_my_players_map = {}       # {공백제거명: 표시명} (fco_settings.json의 my_players 선택 설정)
_my_players_jamo = {}      # {공백제거명: 한글자모분해문자열}
_my_players_loaded = False
_HANGUL_CHOSEONG = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
_HANGUL_JUNGSEONG = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"
_HANGUL_JONGSEONG = (
    "", "ㄱ", "ㄲ", "ㄳ", "ㄴ", "ㄵ", "ㄶ", "ㄷ", "ㄹ", "ㄺ", "ㄻ", "ㄼ", "ㄽ", "ㄾ", "ㄿ", "ㅀ",
    "ㅁ", "ㅂ", "ㅄ", "ㅅ", "ㅆ", "ㅇ", "ㅈ", "ㅊ", "ㅋ", "ㅌ", "ㅍ", "ㅎ",
)
_last_queued_ts = 0.0
_last_diag_ts = 0.0
_prev_anchor_visible = False
_last_anchor_edge_ts = 0.0
_burst_until = 0.0
_goal_watch_until = 0.0
_burst_captures = 0
_BURST_DURATION_SEC = 8.0
_GOAL_BURST_DURATION_SEC = 12.0
_BURST_REQUEUE_SEC = 0.25
_MAX_BURST_CAPTURES = 8
_EARLY_BURST_DEFER_SEC = 2.8
_MIN_ROW1_BRIGHT_PX = 20
_ANCHOR_CONFIDENCE = 0.70

# 경량 진단 카운터 (윈도우 단위 + 경기 누적 단위, 추가 캡처 없음)
def _new_diag():
    return {
        "open": False,
        "goal_triggered": False,
        "started_at": 0.0,
        "goals_before": 0,
        "ticks": 0,
        "anchor_miss": 0,
        "max_anchor": 0.0,
        "board_miss": 0,
        "best_board": (0.0, 0.0, 0.0),
        "px_miss": 0,
        "max_px": 0,
        "q": 0,
        "full": 0,
        "ocr_empty": 0,
        "my_score": None,
    }

_win_diag = _new_diag()
_match_diag = _new_diag()
_match_diag_windows = 0


def _write_diag_log(line):
    """콘솔 스크롤 유실 대비: 누락/요약 1줄 로그만 logs/scorer_diag_YYYYMMDD.log에도 저장합니다."""
    print(line)
    try:
        log_dir = os.path.join(config.BASE_DIR, "logs")
        os.makedirs(log_dir, exist_ok=True)
        now = datetime.now()
        log_path = os.path.join(log_dir, f"scorer_diag_{now.strftime('%Y%m%d')}.log")
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(f"[{now.strftime('%Y-%m-%d %H:%M:%S')}] {line}\n")
    except Exception:
        pass


def _update_best_board(diag, wr, ld, rd):
    cur = diag["best_board"]
    if (wr + ld + rd) > (cur[0] + cur[1] + cur[2]):
        diag["best_board"] = (float(wr), float(ld), float(rd))


def _flush_window_diag(reason="expire"):
    """감시 창 종료 시 목표 득점이 추가되지 않았으면 원인 1줄을 콘솔+파일에 남깁니다."""
    global _match_diag_windows
    with _lock:
        if not _win_diag["open"]:
            return
        d = dict(_win_diag)
        _win_diag.update(_new_diag())
        _match_diag_windows += 1
        goals_now = len(_accumulated)

    if goals_now > d["goals_before"]:
        return
    ms = d["my_score"]
    # 실제 득점 상황(goal_triggered) 또는 보드/큐잉/OCR 시도가 있었던 창에서 누락된 경우만 출력 (0:0 노이즈 방지)
    should_log = (
        (ms is not None and ms > 0 and d["goal_triggered"])
        or (ms is not None and ms > goals_now and (d["board_miss"] > 0 or d["q"] > 0 or d["full"] > 0 or d["px_miss"] > 0))
    )
    if not should_log:
        return

    wr, ld, rd = d["best_board"]
    dur = max(0.0, time.time() - d["started_at"]) if d["started_at"] > 0 else 0.0
    line = (
        f"[SCORER MISS] end={reason} dur={dur:.1f}s ticks={d['ticks']} my_score={ms} got={goals_now} | "
        f"anchor_miss={d['anchor_miss']}(max={d['max_anchor']:.2f}) | "
        f"board_miss={d['board_miss']}(best wr={wr:.2f},ld={ld:.2f},rd={rd:.2f}) | "
        f"px_miss={d['px_miss']}(max={d['max_px']}) | "
        f"q={d['q']} full={d['full']} ocr_empty={d['ocr_empty']}"
    )
    _write_diag_log(line)


def log_match_summary(my_score, opp_score, captured_count):
    """경기 종료 시 실제 득점보다 적게 인식된 경우에만 1줄 요약을 콘솔+파일에 남깁니다."""
    if my_score is None or my_score <= 0 or captured_count >= my_score:
        return
    _flush_window_diag("finish")
    with _lock:
        d = dict(_match_diag)
        wins = _match_diag_windows
    wr, ld, rd = d["best_board"]
    line = (
        f"[SCORER SUMMARY] {my_score}:{opp_score} got={captured_count}/{my_score} | "
        f"wins={wins} ticks={d['ticks']} | "
        f"anchor_miss={d['anchor_miss']}(max={d['max_anchor']:.2f}) "
        f"board_miss={d['board_miss']}(best wr={wr:.2f},ld={ld:.2f},rd={rd:.2f}) "
        f"px_miss={d['px_miss']}(max={d['max_px']}) | "
        f"q={d['q']} full={d['full']} ocr_empty={d['ocr_empty']}"
    )
    _write_diag_log(line)


def _ensure_worker():
    global _worker_started
    with _lock:
        if _worker_started:
            return
        _worker_started = True
        threading.Thread(target=_worker_loop, daemon=True).start()


def _fixed_thresh_invert(crop, scale=3.0, thresh=190):
    """반투명 잔디 배경 위의 흰 글씨만 분리해 움직이는 배경 노이즈 영향을 최소화합니다."""
    c = cv2.resize(crop, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    _, bw = cv2.threshold(c, thresh, 255, cv2.THRESH_BINARY)
    return cv2.copyMakeBorder(255 - bw, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)


def _stretch_invert(crop, scale=3.0, bg_factor=0.9):
    """반투명 잔디 배경 밝기를 배경 중앙값 기준으로 보정해 안티앨리어싱을 보존한 흑백 이미지를 만듭니다."""
    bg = float(np.median(crop)) * bg_factor
    c = cv2.resize(crop, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    c = np.clip((c.astype(np.float32) - bg) * (255.0 / max(1.0, 255.0 - bg)), 0, 255).astype(np.uint8)
    return cv2.copyMakeBorder(255 - c, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)


def _otsu_invert(crop, scale=3.0):
    c = cv2.resize(crop, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    _, bw = cv2.threshold(c, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return cv2.copyMakeBorder(255 - bw, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)


def _clean_player_name(raw):
    """Tesseract 한글 출력의 글자 사이 공백과 노이즈 문자를 정리하고 비정상 오인식을 차단합니다."""
    if not raw:
        return ""
    compact = re.sub(r"\s+", "", str(raw))
    # 숫자가 섞여 있으면 잔디/오브젝트 오인식으로 간주하고 제외
    if re.search(r"\d", compact):
        return ""
    cleaned = re.sub(r"[^가-힣a-zA-Z.]", "", compact)
    # 영문 이니셜 뒤(예: P.칼룰루)가 아닌 위치의 잘못 찍힌 온점(.) 제거
    cleaned = re.sub(r"(?<![A-Z])\.", "", cleaned).strip(".")
    # 최소 2글자 이상 & 한글 또는 영문 2글자 이상만 허용
    if len(cleaned) < 2 or not re.search(r"[가-힣a-zA-Z]{2}", cleaned):
        return ""
    return cleaned


def _parse_minutes(raw):
    """\"55', 68'\", \"026'\", \"45+1'\", \"45 2'\" 등에서 선행 0을 제거한 유효 득점 분(1~120) 목록을 추출합니다."""
    if not raw:
        return []
    text = str(raw).strip()
    # OCR에서 '+'가 공백/따옴표/쉼표/온점으로 오인식된 추가시간('45 1', "45', 1'", "105.1'")을 '45+1'로 복원
    text = re.sub(r"\b(45|90|105|120)[\s',.;:]+([1-9]|1[0-2])(?=\D|$)", r"\1+\2", text)
    tokens = re.findall(r"(\d{1,3}(?:\+\d{1,2})?)", text)
    result = []
    for tok in tokens:
        parts = tok.split("+")
        base = int(parts[0])
        if 1 <= base <= 120:
            if len(parts) == 2:
                result.append(f"{base}+{int(parts[1])}'")
            else:
                result.append(f"{base}'")
    return result


def _to_jamo(text):
    """한글 완성형 글자를 초성·중성·종성 자모 문자열로 분해합니다."""
    out = []
    for ch in text:
        code = ord(ch)
        if 0xAC00 <= code <= 0xD7A3:
            v = code - 0xAC00
            out.append(_HANGUL_CHOSEONG[v // 588])
            out.append(_HANGUL_JUNGSEONG[(v % 588) // 28])
            jong = v % 28
            if jong:
                out.append(_HANGUL_JONGSEONG[jong])
        else:
            out.append(ch)
    return "".join(out)


def _reload_my_players():
    """fco_settings.json의 선택 항목 'my_players' 목록을 메모리에 로드합니다."""
    global _my_players_map, _my_players_jamo, _my_players_loaded
    mapping = {}
    jamo_map = {}
    try:
        cfg = config.load_config() or {}
        players = cfg.get("my_players") or []
        if isinstance(players, list):
            for p in players:
                label = str(p).strip()
                key = re.sub(r"\s+", "", label)
                if key:
                    mapping[key] = label
                    jamo_map[key] = _to_jamo(key)
    except Exception:
        mapping = {}
        jamo_map = {}
    _my_players_map = mapping
    _my_players_jamo = jamo_map
    _my_players_loaded = True


def _match_my_player_ex(name):
    """my_players 설정 시 (보정명, 등록일치여부)를 반환합니다 (미설정 시 (name, False)).

    우선순위: 정확히 일치 -> 한글 자모 유사도(길이별 임계값 분리) -> 완성형 보조(>=3자, cutoff=0.60).
    """
    if not name:
        return "", False
    if not _my_players_loaded:
        _reload_my_players()
    if not _my_players_map:
        return name, False
    compact = re.sub(r"\s+", "", name)
    if compact in _my_players_map:
        return _my_players_map[compact], True

    # 1) 한글 자모 유사도 우선 매칭 (짧은 이름의 완성형 difflib 오매칭 방지)
    compact_jamo = _to_jamo(compact)
    scored = []
    for key, key_jamo in _my_players_jamo.items():
        len_diff = abs(len(compact) - len(key))
        max_len_diff = 0 if len(key) <= 2 else 1
        if len_diff > max_len_diff:
            continue
        scored.append((difflib.SequenceMatcher(None, compact_jamo, key_jamo).ratio(), key))
    if scored:
        scored.sort(reverse=True)
        best_score, best_key = scored[0]
        second_score = scored[1][0] if len(scored) > 1 else 0.0
        min_score = 0.65 if len(compact) <= 2 else (0.55 if len(compact) <= 5 else 0.42)
        min_margin = 0.12 if len(compact) <= 2 else (0.10 if len(compact) <= 5 else 0.08)
        if best_score >= min_score and (best_score - second_score) >= min_margin:
            return _my_players_map[best_key], True

    # 2) 보조: 3글자 이상 미매칭 이름만 길이 차 <= 1, 엄격한 완성형 유사도(cutoff=0.60)로 재확인
    if len(compact) >= 3:
        cands = [k for k in _my_players_map.keys() if abs(len(compact) - len(k)) <= 1]
        matches = difflib.get_close_matches(compact, cands, n=1, cutoff=0.60)
        if matches:
            return _my_players_map[matches[0]], True

    return name, False


def _match_my_player(name):
    """my_players 설정이 있을 때만 유사도(정확 -> 자모 -> 완성형 보조) 매칭으로 오타를 보정합니다."""
    return _match_my_player_ex(name)[0]


def _ocr_name(crop):
    pytesseract.pytesseract.tesseract_cmd = config.TESSERACT_PATH
    img = _fixed_thresh_invert(crop, scale=3.0, thresh=190)
    txt = pytesseract.image_to_string(img, lang="kor", config="--psm 7 --oem 3").strip()
    name = _clean_player_name(txt)
    if name:
        matched, is_known = _match_my_player_ex(name)
        if is_known or not _my_players_map:
            return matched

    # 1차가 빈 값이거나 my_players 미일치(노이즈 의심)면 2차 배경 보정 OCR 폴백 실행
    img2 = _stretch_invert(crop, scale=3.0, bg_factor=0.9)
    txt2 = pytesseract.image_to_string(img2, lang="kor", config="--psm 7 --oem 3").strip()
    name2 = _clean_player_name(txt2)
    if name2:
        matched2, is_known2 = _match_my_player_ex(name2)
        if is_known2 or not name:
            return matched2

    # 둘 다 미일치면 신규 영입 선수 누락 방지를 위해 원본(1차 우선) 반환
    return name or name2


def _ocr_minutes(crop):
    pytesseract.pytesseract.tesseract_cmd = config.TESSERACT_PATH
    wl = "0123456789,+" + chr(39)
    cfg = f"--psm 7 --oem 3 -c tessedit_char_whitelist={wl}"
    # 1차: 가로 여백 정리 후 고정 임계값(190) 흑백 분리 (0913.mp4 실측 7/7)
    cols = np.where((crop > 150).sum(axis=0) > 0)[0]
    trimmed = crop[:, max(0, int(cols[0]) - 8):min(crop.shape[1], int(cols[-1]) + 8)] if len(cols) else crop
    img1 = _fixed_thresh_invert(trimmed, scale=3.0, thresh=190)
    raw1 = pytesseract.image_to_string(img1, lang="eng", config=cfg).strip()
    mins1 = _parse_minutes(raw1)
    # 2차 폴백: 1차 실패 시 배경 보정 그레이스케일(0.9) 재시도
    if not mins1:
        img2 = _stretch_invert(trimmed, scale=3.5, bg_factor=0.9)
        raw2 = pytesseract.image_to_string(img2, lang="eng", config=cfg).strip()
        mins1 = _parse_minutes(raw2)
    return mins1


def parse_scorers_from_strip(gray_strip):
    """미리 캡처된 왼쪽 득점자 영역 흑백 이미지에서 득점 목록을 추출합니다 (동기 함수)."""
    entries = []
    if gray_strip is None or gray_strip.size == 0:
        return entries

    base_y_bottom = config.SCORER_BASE_Y_BOTTOM - config.SCORER_LEFT_STRIP[1]
    row_h = config.SCORER_ROW_HEIGHT
    nx1, nx2 = config.SCORER_NAME_X_REL
    mx1, mx2 = config.SCORER_MIN_X_REL

    for idx in range(config.SCORER_MAX_ROWS):
        y2 = base_y_bottom - (idx * row_h)
        y1 = y2 - 30
        if y1 < 0 or y2 > gray_strip.shape[0]:
            break

        name_crop = gray_strip[y1:y2, nx1:nx2]
        min_crop = gray_strip[y1:y2, mx1:mx2]
        # 빈 줄이면 즉시 위로 탐색 종료 (불필요한 Tesseract 호출 방지)
        if int((name_crop > 160).sum()) < _MIN_ROW1_BRIGHT_PX:
            break

        player_name = _ocr_name(name_crop)
        if not player_name:
            continue

        minutes = _ocr_minutes(min_crop)
        if not minutes:
            continue
        for m in minutes:
            entries.append({"minute": m, "playerName": player_name})

    return entries


_STOPPAGE_BASES = {"45'", "90'", "105'", "120'"}
_STOPPAGE_EXTRAS = {f"{i}'" for i in range(1, 10)}


def _is_known_player(name):
    """my_players가 설정된 경우에만 등록 선수 여부를 판별합니다 (미설정 시 모두 True)."""
    if not _my_players_map:
        return True
    compact = re.sub(r"\s+", "", name or "")
    return compact in _my_players_map


def _merge_scorers(new_entries, max_count=None):
    with _lock:
        for item in new_entries:
            if max_count is not None and max_count > 0 and len(_accumulated) >= max_count:
                break
            name = item.get("playerName") or ""
            minute = item.get("minute")
            if not name or not minute:
                continue
            # 이미 해당 선수의 추가시간(예: 45+2')이 기록되어 있으면 뒤따라 다시 들어온 기본 분(45')은 중복 누적 방지
            if minute in _STOPPAGE_BASES:
                prefix = f"{minute[:-1]}+"
                stoppage_match = next(
                    (e for e in _accumulated if e["playerName"] == name and e["minute"].startswith(prefix)),
                    None,
                )
                if stoppage_match is not None:
                    skey = (name, stoppage_match["minute"])
                    _hit_counts[skey] = _hit_counts.get(skey, 0) + 1
                    continue
            # 같은 선수가 '45'/'90'/'105'/'120' + '1'~'9'로 쪼개져 들어오면 추가시간(예: 45+1', 105+1')으로 병합
            if minute in _STOPPAGE_EXTRAS:
                merged_idx = None
                for i, existing in enumerate(_accumulated):
                    if existing["playerName"] == name and existing["minute"] in _STOPPAGE_BASES:
                        merged_idx = i
                        break
                if merged_idx is not None:
                    old_min = _accumulated[merged_idx]["minute"]
                    base_min = old_min[:-1]
                    extra_min = minute[:-1]
                    new_min = f"{base_min}+{extra_min}'"
                    old_key = (name, old_min)
                    new_key = (name, new_min)
                    old_hits = _hit_counts.pop(old_key, 1)
                    _seen_keys.discard(old_key)
                    if new_key in _seen_keys:
                        # 이미 '45+2''가 존재하면 중복 append 대신 기존 항목의 관측 횟수만 증가시키고 '45'' 제거
                        _accumulated.pop(merged_idx)
                        _hit_counts[new_key] = _hit_counts.get(new_key, 0) + old_hits
                    else:
                        _accumulated[merged_idx]["minute"] = new_min
                        _seen_keys.add(new_key)
                        _hit_counts[new_key] = _hit_counts.get(new_key, 0) + old_hits
                    continue
                # 이미 '45+2'' 등 같은 선수의 추가시간 골이 존재하면 뒤따라 다시 들어온 '+2'' 조각('2'')은 중복 방지
                extra_suffix = f"+{minute}"
                existing_stoppage = next(
                    (e for e in _accumulated if e["playerName"] == name and e["minute"].endswith(extra_suffix)),
                    None,
                )
                if existing_stoppage is not None:
                    skey = (name, existing_stoppage["minute"])
                    _hit_counts[skey] = _hit_counts.get(skey, 0) + 1
                    continue
            key = (name, minute)
            if key in _seen_keys:
                _hit_counts[key] = _hit_counts.get(key, 0) + 1
                continue
            _seen_keys.add(key)
            _hit_counts[key] = _hit_counts.get(key, 0) + 1
            _accumulated.append({"minute": minute, "playerName": name})


def _worker_loop():
    while True:
        try:
            gray_strip = _ocr_queue.get(timeout=1.0)
        except Empty:
            _idle_event.set()
            continue
        try:
            entries = parse_scorers_from_strip(gray_strip)
            if entries:
                _merge_scorers(entries)
                if config.DEBUG_MODE:
                    print(f"[SCORER] 인식 완료: {_accumulated}")
            else:
                with _lock:
                    _win_diag["ocr_empty"] += 1
                    _match_diag["ocr_empty"] += 1
                if config.DEBUG_MODE:
                    print("[SCORER] 유효 득점자 없음 (스킵)")
        except Exception as e:
            if config.DEBUG_MODE:
                print(f"[SCORER OCR 오류]: {e}")
        finally:
            if _ocr_queue.empty():
                _idle_event.set()


def wait_until_idle(timeout=4.0):
    """경기 종료 저장 직전, 처리 중인 백그라운드 OCR이 있으면 최대 timeout초만 대기합니다."""
    if not getattr(config, "SCORER_OCR_ENABLED", False):
        return
    _idle_event.wait(timeout=timeout)


def get_anchor_state():
    """전술 변경 타이밍 동기화를 위한 읽기 전용 앵커 상태(노출 여부, 최근 False->True 전환 시각) 반환."""
    with _lock:
        return _prev_anchor_visible, _last_anchor_edge_ts


def is_in_early_burst(window_sec=None):
    """리플레이 종료 직후 스코어보드 노출 초반(기본 2.8s)인지 반환 (비긴급 루프 작업 유예용)."""
    if not getattr(config, "SCORER_OCR_ENABLED", False):
        return False
    dur = _EARLY_BURST_DEFER_SEC if window_sec is None else float(window_sec)
    with _lock:
        if not _prev_anchor_visible or _last_anchor_edge_ts <= 0.0:
            return False
        if _burst_captures >= _MAX_BURST_CAPTURES:
            return False
        return (time.time() - _last_anchor_edge_ts) < dur


def reset_scorers():
    """로비 진입 또는 경기 종료 시 누적 득점자 상태를 초기화하고 my_players를 다시 읽습니다."""
    global _last_queued_ts, _prev_anchor_visible, _last_anchor_edge_ts, _burst_until, _goal_watch_until, _burst_captures, _match_diag_windows
    with _lock:
        _accumulated.clear()
        _seen_keys.clear()
        _hit_counts.clear()
        _last_queued_ts = 0.0
        _prev_anchor_visible = False
        _last_anchor_edge_ts = 0.0
        _burst_until = 0.0
        _goal_watch_until = 0.0
        _burst_captures = 0
        _win_diag.update(_new_diag())
        _match_diag.update(_new_diag())
        _match_diag_windows = 0
    _reload_my_players()
    while True:
        try:
            _ocr_queue.get_nowait()
        except Empty:
            break
    _idle_event.set()


def get_my_scorers(max_count=None):
    """현재까지 인식·누적된 내 팀 득점자 목록을 반환합니다.

    max_count(예: 실제 my_score)가 주어지면:
    1) 동일 '분'에 등록 선수와 미등록(깨진) 이름이 섞여 있으면 등록 선수만 남깁니다.
    2) 여전히 max_count를 초과하면 (등록 선수 여부, 관측 횟수, 최초 관측 순서) 기준으로 상위 max_count건만 확정합니다.
    """
    with _lock:
        if max_count is not None and max_count <= 0:
            return []
        items = list(enumerate(_accumulated))
        if not items or max_count is None:
            return [dict(item) for _, item in items]

        # 1) 같은 분에 my_players 일치 항목이 있으면 동일 분의 미등록(오인식) 이름 제거
        if _my_players_map:
            known_minutes = {
                item["minute"]
                for _, item in items
                if _is_known_player(item["playerName"])
            }
            items = [
                (idx, item)
                for idx, item in items
                if item["minute"] not in known_minutes or _is_known_player(item["playerName"])
            ]

        # 2) 초과 시 (등록 선수 우선, 반복 관측 횟수 우선, 먼저 감지된 순) 상위 max_count건 확정
        if len(items) > max_count:
            ranked = sorted(
                items,
                key=lambda pair: (
                    1 if _is_known_player(pair[1]["playerName"]) else 0,
                    _hit_counts.get((pair[1]["playerName"], pair[1]["minute"]), 1),
                    -pair[0],
                ),
                reverse=True,
            )[:max_count]
            ranked.sort(key=lambda pair: pair[0])
            items = ranked

        return [dict(item) for _, item in items]


def _has_bottom_scoreboard(gray_frame):
    """요구사항1.png 하단 스코어보드(흰 점수판 + 좌우 어두운 팀명 바)가 실제로 떠 있는지 확인합니다."""
    fh, fw = gray_frame.shape[:2]
    if fh < 685 or fw < 1325:
        return False, 0.0, 0.0, 0.0
    white_ratio = float((gray_frame[624:682, 872:1048] > 220).mean())
    left_dark = float((gray_frame[624:682, 600:865] < 60).mean())
    right_dark = float((gray_frame[624:682, 1055:1320] < 60).mean())
    ok = white_ratio >= 0.55 and left_dark >= 0.65 and right_dark >= 0.65
    return ok, white_ratio, left_dark, right_dark


def _anchor_max_score(gray_frame):
    from fco_mcr_common import _load_gray_template
    tmpl = _load_gray_template(config.IMG_SCORER_ANCHOR)
    if tmpl is None:
        return None
    fh, fw = gray_frame.shape[:2]
    th, tw = tmpl.shape[:2]
    rx, ry, rw, rh = config.REGION_SCORER_ANCHOR
    x1, y1 = max(0, int(rx)), max(0, int(ry))
    x2, y2 = min(fw, int(rx + rw)), min(fh, int(ry + rh))
    if (x2 - x1) < tw or (y2 - y1) < th:
        return -1.0
    res = cv2.matchTemplate(gray_frame[y1:y2, x1:x2], tmpl, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, _ = cv2.minMaxLoc(res)
    return float(max_val)


def notify_goal_scored(duration_sec=None):
    """내 팀 득점(스코어 증가) 감지 시 앵커 전환을 놓쳐도 득점자 창을 열 수 있게 감시 창을 활성화합니다."""
    global _goal_watch_until, _burst_captures, _last_queued_ts
    if not getattr(config, "SCORER_OCR_ENABLED", False):
        return
    dur = _GOAL_BURST_DURATION_SEC if duration_sec is None else float(duration_sec)
    now = time.time()
    with _lock:
        _goal_watch_until = max(_goal_watch_until, now + dur)
        _burst_captures = 0
        _last_queued_ts = 0.0
        if not _win_diag["open"]:
            _win_diag.update(_new_diag())
            _win_diag["open"] = True
            _win_diag["started_at"] = now
            _win_diag["goals_before"] = len(_accumulated)
        _win_diag["goal_triggered"] = True
    if config.DEBUG_MODE:
        print(f"[SCORER] 득점 감지 보조 창 활성화 ({int(dur)}s)")


def check_and_queue_scorers(gray_frame=None, my_score=None):
    """리플레이/세레머니 종료 직후 앵커가 다시 나타나는 전환 시점 및 득점 감지 직후에만 집중 캡처합니다.

    일반 인게임 중에는 앵커가 계속 유지되므로 하단 스코어보드/OCR 검사를 건너뛰어 CPU를 아끼고,
    앵커가 안 보였다가 다시 뜨는 순간 8초간(또는 득점 스코어 증가 후 12초간) 0.45초 간격(최대 5회)으로
    득점자 영역을 캡처해 미니PC에서도 짧은 노출 창을 놓치지 않습니다.
    """
    global _last_queued_ts, _last_diag_ts, _prev_anchor_visible, _last_anchor_edge_ts, _burst_until, _goal_watch_until, _burst_captures
    if not getattr(config, "SCORER_OCR_ENABLED", False):
        return False

    now = time.time()
    try:
        if gray_frame is None:
            gray_frame = np.array(pyautogui.screenshot().convert("L"))

        score_val = _anchor_max_score(gray_frame)
        if score_val is None:
            _prev_anchor_visible = False
            if config.DEBUG_MODE and (now - _last_diag_ts) >= 20.0:
                _last_diag_ts = now
                print(f"[SCORER] 앵커 이미지 없음: {config.IMG_SCORER_ANCHOR}")
            return False

        anchor_visible = score_val >= _ANCHOR_CONFIDENCE
        if not anchor_visible:
            # 리플레이·세레머니·하프타임 등으로 전술바 앵커가 사라짐 -> 다음 등장을 새 전환으로 감지
            with _lock:
                if _win_diag["open"] or now <= _goal_watch_until:
                    _win_diag["anchor_miss"] += 1
                    _win_diag["max_anchor"] = max(_win_diag["max_anchor"], score_val)
                    _match_diag["anchor_miss"] += 1
                    _match_diag["max_anchor"] = max(_match_diag["max_anchor"], score_val)
                    if my_score is not None:
                        _win_diag["my_score"] = my_score
            _prev_anchor_visible = False
            _burst_until = 0.0
            _burst_captures = 0
            return False

        # 앵커 미노출 -> 노출 전환(리플레이/세레머니 종료 직후) 시 집중 캡처 창 오픈
        if not _prev_anchor_visible:
            with _lock:
                _prev_anchor_visible = True
                _last_anchor_edge_ts = now
                if not _win_diag["open"]:
                    _win_diag.update(_new_diag())
                    _win_diag["open"] = True
                    _win_diag["started_at"] = now
                    _win_diag["goals_before"] = len(_accumulated)
                if my_score is not None:
                    _win_diag["my_score"] = my_score
            _burst_until = now + _BURST_DURATION_SEC
            _burst_captures = 0
            _last_queued_ts = 0.0

        # 집중 캡처 창 밖이거나 최대 횟수에 도달한 일반 인게임 중에는 즉시 스킵 (열려 있던 창 진단 출력)
        active_until = max(_burst_until, _goal_watch_until)
        if now > active_until or _burst_captures >= _MAX_BURST_CAPTURES:
            if _win_diag["open"]:
                _flush_window_diag("cap" if _burst_captures >= _MAX_BURST_CAPTURES else "expire")
            return False

        with _lock:
            _win_diag["ticks"] += 1
            _match_diag["ticks"] += 1
            if my_score is not None:
                _win_diag["my_score"] = my_score

        if (now - _last_queued_ts) < _BURST_REQUEUE_SEC:
            return False

        # 하단 스코어보드(흰 점수판 + 좌우 어두운 팀명 바) 미노출 시 일반 전환(0:0 킥오프 등) 스킵
        has_board, wr, ld, rd = _has_bottom_scoreboard(gray_frame)
        if not has_board:
            with _lock:
                _win_diag["board_miss"] += 1
                _update_best_board(_win_diag, wr, ld, rd)
                _match_diag["board_miss"] += 1
                _update_best_board(_match_diag, wr, ld, rd)
            return False

        sx, sy, sw, sh = config.SCORER_LEFT_STRIP
        strip = gray_frame[sy:sy + sh, sx:sx + sw]
        # 1번째 득점자 줄에 흰 글씨 픽셀이 실제로 떴을 때만 큐잉
        base_y_bottom = config.SCORER_BASE_Y_BOTTOM - sy
        nx1, nx2 = config.SCORER_NAME_X_REL
        row1_px = int((strip[base_y_bottom - 30:base_y_bottom, nx1:nx2] > 160).sum())
        if row1_px < _MIN_ROW1_BRIGHT_PX:
            with _lock:
                _win_diag["px_miss"] += 1
                _win_diag["max_px"] = max(_win_diag["max_px"], row1_px)
                _match_diag["px_miss"] += 1
                _match_diag["max_px"] = max(_match_diag["max_px"], row1_px)
            if config.DEBUG_MODE and (now - _last_diag_ts) >= 15.0:
                _last_diag_ts = now
                print(f"[SCORER] 스코어보드 감지됨 / 득점자 줄 대기중(px={row1_px}, my_score={my_score})")
            return False

        strip_copy = strip.copy()
        _ensure_worker()
        _idle_event.clear()
        try:
            _ocr_queue.put_nowait(strip_copy)
        except Full:
            with _lock:
                _win_diag["full"] += 1
                _match_diag["full"] += 1
            return False

        with _lock:
            _win_diag["q"] += 1
            _match_diag["q"] += 1
        _last_queued_ts = now
        _burst_captures += 1
        if config.DEBUG_MODE:
            print(f"[SCORER] 득점자 집중 캡처 큐잉 ({_burst_captures}/{_MAX_BURST_CAPTURES}, anchor={score_val:.3f}, px={row1_px}, my_score={my_score})")
        return True
    except Exception as e:
        if config.DEBUG_MODE and (now - _last_diag_ts) >= 15.0:
            _last_diag_ts = now
            print(f"[SCORER] 체크 오류: {e}")
        return False
