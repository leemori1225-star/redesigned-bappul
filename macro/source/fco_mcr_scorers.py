"""독립형 내 팀 득점자 OCR 모듈 (백그라운드 스레드 처리).

미니PC 부담으로 기능이 필요 없을 경우:
1) fco_mcr_config.py 의 SCORER_OCR_ENABLED = False 로 설정하면 스레드/감시/OCR이 전부 비활성화됩니다.
2) 또는 이 파일 import 및 호출 3곳(reset / check_and_queue / get_my_scorers)만 제거하면 완전히 분리됩니다.
"""

import difflib
import re
import threading
import time
from queue import Empty, Full, Queue

import cv2
import numpy as np
import pyautogui
import pytesseract

import fco_mcr_config as config
from fco_mcr_common import find_image_in_frame

_lock = threading.Lock()
_ocr_queue = Queue(maxsize=2)
_worker_started = False

_accumulated = []          # [{"minute": "13'", "playerName": "즐라탄"}, ...]
_seen_keys = set()         # {(player_norm, minute_norm)}
_my_players_map = {}       # {공백제거명: 표시명} (fco_settings.json의 my_players 선택 설정)
_my_players_loaded = False
_last_queued_score = -1
_last_queued_ts = 0.0
_last_diag_ts = 0.0
_MIN_REQUEUE_SEC = 5.0
_MIN_ROW1_BRIGHT_PX = 20
_ANCHOR_CONFIDENCE = 0.70


def _ensure_worker():
    global _worker_started
    with _lock:
        if _worker_started:
            return
        _worker_started = True
        threading.Thread(target=_worker_loop, daemon=True).start()


def _stretch_invert(crop, scale=3.0, bg_factor=0.6):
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
    """\"55', 68'\", \"026'\", \"112'\" 등에서 선행 0을 제거한 유효 득점 분(1~135) 목록을 추출합니다."""
    if not raw:
        return []
    tokens = re.findall(r"(\d{1,3}(?:\+\d{1,2})?)", str(raw))
    result = []
    for tok in tokens:
        parts = tok.split("+")
        base = int(parts[0])
        if 1 <= base <= 135:
            if len(parts) == 2:
                result.append(f"{base}+{int(parts[1])}'")
            else:
                result.append(f"{base}'")
    return result


def _reload_my_players():
    """fco_settings.json의 선택 항목 'my_players' 목록을 메모리에 로드합니다."""
    global _my_players_map, _my_players_loaded
    mapping = {}
    try:
        cfg = config.load_config() or {}
        players = cfg.get("my_players") or []
        if isinstance(players, list):
            for p in players:
                label = str(p).strip()
                key = re.sub(r"\s+", "", label)
                if key:
                    mapping[key] = label
    except Exception:
        mapping = {}
    _my_players_map = mapping
    _my_players_loaded = True


def _match_my_player(name):
    """my_players 설정이 있을 때만 유사도 매칭으로 오타를 보정합니다 (미설정 시 원본 유지)."""
    if not name:
        return ""
    if not _my_players_loaded:
        _reload_my_players()
    if not _my_players_map:
        return name
    compact = re.sub(r"\s+", "", name)
    if compact in _my_players_map:
        return _my_players_map[compact]
    matches = difflib.get_close_matches(compact, list(_my_players_map.keys()), n=1, cutoff=0.45)
    if matches:
        return _my_players_map[matches[0]]
    return name


def _ocr_name(crop):
    pytesseract.pytesseract.tesseract_cmd = config.TESSERACT_PATH
    img = _stretch_invert(crop, scale=3.0, bg_factor=0.6)
    txt = pytesseract.image_to_string(img, lang="kor", config="--psm 7 --oem 3").strip()
    name = _clean_player_name(txt)
    if name:
        return _match_my_player(name)
    img2 = _otsu_invert(crop, scale=3.0)
    txt2 = pytesseract.image_to_string(img2, lang="kor", config="--psm 7 --oem 3").strip()
    return _match_my_player(_clean_player_name(txt2))


def _ocr_minutes(crop):
    pytesseract.pytesseract.tesseract_cmd = config.TESSERACT_PATH
    wl = "0123456789,+" + chr(39)
    cfg = f"--psm 7 --oem 3 -c tessedit_char_whitelist={wl}"
    # 1차: 가로 여백 정리 후 배경 보정 그레이스케일 (55' 등 얇은 획 보존)
    cols = np.where((crop > 150).sum(axis=0) > 0)[0]
    trimmed = crop[:, max(0, int(cols[0]) - 8):min(crop.shape[1], int(cols[-1]) + 8)] if len(cols) else crop
    img1 = _stretch_invert(trimmed, scale=3.5, bg_factor=0.6)
    raw1 = pytesseract.image_to_string(img1, lang="eng", config=cfg).strip()
    mins1 = _parse_minutes(raw1)
    # 2차 폴백: 1차 실패 시 Otsu 이진화 재시도
    if not mins1:
        img2 = _otsu_invert(trimmed, scale=3.5)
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


def _merge_scorers(new_entries, max_count=None):
    with _lock:
        for item in new_entries:
            if max_count is not None and max_count > 0 and len(_accumulated) >= max_count:
                break
            name = item.get("playerName") or ""
            minute = item.get("minute")
            if not name or not minute:
                continue
            key = (name, minute)
            if key in _seen_keys:
                continue
            _seen_keys.add(key)
            _accumulated.append({"minute": minute, "playerName": name})


def _worker_loop():
    while True:
        try:
            item = _ocr_queue.get(timeout=1.0)
        except Empty:
            continue
        try:
            gray_strip, target_score = item
            entries = parse_scorers_from_strip(gray_strip)
            if entries:
                _merge_scorers(entries, max_count=target_score)
                if config.DEBUG_MODE:
                    print(f"[SCORER] 인식 완료: {_accumulated}")
            elif config.DEBUG_MODE:
                print("[SCORER] 유효 득점자 없음 (스킵)")
        except Exception as e:
            if config.DEBUG_MODE:
                print(f"[SCORER OCR 오류]: {e}")


def reset_scorers():
    """로비 진입 또는 경기 종료 시 누적 득점자 상태를 초기화하고 my_players를 다시 읽습니다."""
    global _last_queued_score, _last_queued_ts
    with _lock:
        _accumulated.clear()
        _seen_keys.clear()
        _last_queued_score = -1
        _last_queued_ts = 0.0
    _reload_my_players()
    while True:
        try:
            _ocr_queue.get_nowait()
        except Empty:
            break


def get_my_scorers():
    """현재까지 인식·누적된 내 팀 득점자 목록의 복사본을 반환합니다."""
    with _lock:
        return list(_accumulated)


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


def check_and_queue_scorers(gray_frame=None, my_score=None):
    """메인 루프에서 호출되는 초경량 앵커 확인 + 크롭 복사 함수 (OCR은 백그라운드 실행)."""
    global _last_queued_score, _last_queued_ts, _last_diag_ts
    if not getattr(config, "SCORER_OCR_ENABLED", False):
        return False
    if my_score is not None and my_score <= 0:
        return False

    now = time.time()
    with _lock:
        cur_count = len(_accumulated)
    if my_score is not None and cur_count >= my_score:
        return False
    if my_score is not None and my_score == _last_queued_score and (now - _last_queued_ts) < _MIN_REQUEUE_SEC:
        return False
    if (now - _last_queued_ts) < 1.5:
        return False

    try:
        if gray_frame is None:
            gray_frame = np.array(pyautogui.screenshot().convert("L"))

        score_val = _anchor_max_score(gray_frame)
        if score_val is None:
            if config.DEBUG_MODE and (now - _last_diag_ts) >= 15.0:
                _last_diag_ts = now
                print(f"[SCORER] 앵커 이미지 없음: {config.IMG_SCORER_ANCHOR}")
            return False

        if score_val < _ANCHOR_CONFIDENCE:
            if config.DEBUG_MODE and (now - _last_diag_ts) >= 15.0:
                _last_diag_ts = now
                print(f"[SCORER] 앵커 미감지 (score={score_val:.3f} < {_ANCHOR_CONFIDENCE}, my_score={my_score})")
            return False

        # 하단 스코어보드(흰 점수판 + 좌우 어두운 팀명 바) 미노출 시 일반 인게임 잔디 오탐 차단
        has_board, wr, ld, rd = _has_bottom_scoreboard(gray_frame)
        if not has_board:
            if config.DEBUG_MODE and (now - _last_diag_ts) >= 15.0:
                _last_diag_ts = now
                print(f"[SCORER] 하단 스코어보드 대기중 (white={wr:.2f}, Ldark={ld:.2f}, Rdark={rd:.2f}, my_score={my_score})")
            return False

        sx, sy, sw, sh = config.SCORER_LEFT_STRIP
        strip = gray_frame[sy:sy + sh, sx:sx + sw]
        # 1번째 득점자 줄에 흰 글씨 픽셀이 실제로 떴을 때만 큐잉 (빈 화면 낭비 방지 + 즉시 포착)
        base_y_bottom = config.SCORER_BASE_Y_BOTTOM - sy
        nx1, nx2 = config.SCORER_NAME_X_REL
        row1_px = int((strip[base_y_bottom - 30:base_y_bottom, nx1:nx2] > 160).sum())
        if row1_px < _MIN_ROW1_BRIGHT_PX:
            if config.DEBUG_MODE and (now - _last_diag_ts) >= 15.0:
                _last_diag_ts = now
                print(f"[SCORER] 스코어보드 감지됨 / 득점자 줄 대기중(px={row1_px}, my_score={my_score})")
            return False

        strip_copy = strip.copy()
        _ensure_worker()
        try:
            _ocr_queue.put_nowait((strip_copy, my_score))
        except Full:
            return False

        _last_queued_score = my_score if my_score is not None else -1
        _last_queued_ts = now
        if config.DEBUG_MODE:
            print(f"[SCORER] 득점자 캡처 큐잉 (anchor={score_val:.3f}, px={row1_px}, my_score={my_score})")
        return True
    except Exception as e:
        if config.DEBUG_MODE and (now - _last_diag_ts) >= 15.0:
            _last_diag_ts = now
            print(f"[SCORER] 체크 오류: {e}")
        return False
