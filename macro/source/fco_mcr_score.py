import pyautogui,  cv2, pytesseract
import fco_mcr_config as config
import numpy as np
from datetime import datetime
import sys
import os
import re

def get_live_score():
    """인게임 실시간 스코어를 이미지 매칭으로 판독하여 (내 점수, 상대 점수) 튜플을 반환합니다."""
    try:
        # 1. 인게임 화면인지 먼저 체크 (좁은 region으로 CPU 절약)
        ingame_check = pyautogui.locateOnScreen(
            config.IMG_INGAME,
            confidence=0.7,
            grayscale=True,
            region=config.REGION_INGAME,
        )
        if not ingame_check:
            # 인게임 이미지를 못 찾으면 조용히 넘어감 (로그 도배 방지)
            return None

        # 2. 내 점수와 상대 점수를 이미지 매칭으로 판독 (5골+ 인식 누락 방지를 위해 end_num=6, 없는 6.png는 자동 스킵)
        my_score_str = recognize_score(config.IN_MY_SCORE_AREA, start_num=0, end_num=6, mode='livescore')
        opp_score_str = recognize_score(config.IN_OPP_SCORE_AREA, start_num=0, end_num=6, mode='livescore')

        # 둘 중 하나라도 인식을 못했다면 None 반환
        if not my_score_str or not opp_score_str:
            return None

        return int(my_score_str), int(opp_score_str)
    except Exception:
        return None


def read_opp_nickname(region=None):
    """상단 스코어보드 상대 닉네임(참고용)을 경기당 1회 OCR로 읽습니다.

    순수 한글은 kor+eng 결과를 그대로 사용하고, 순수 영문/숫자는 eng 전용으로 재판독합니다.
    한글+영문 혼합 닉네임은 4x+Otsu 반전 이미지의 세로 빈 열 기준으로 폭별 스팬을 분리해
    한글(kor) / 영문·숫자(eng) 전용 --psm 7로 읽으며, 한글 수가 줄어들면 원본 결과로 폴백합니다.
    """
    try:
        pytesseract.pytesseract.tesseract_cmd = config.TESSERACT_PATH
        target_region = region or config.IN_OPP_NICK_AREA

        # 1. 이미지 캡처 및 4x 확대 + Otsu 이진화 + 반전 (블러 제거로 복잡한 한글 획 보존)
        img = pyautogui.screenshot(region=target_region).convert('L')
        arr = np.array(img)
        arr = cv2.resize(arr, None, fx=4.0, fy=4.0, interpolation=cv2.INTER_CUBIC)
        _, bw = cv2.threshold(arr, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        inv = 255 - bw

        # 2. 세로 빈 열 기준으로 글자 런(x/y 범위) 추출 및 클럽/티어 엠블럼 아이콘 제거
        #    (실측: 드록바.png 엠블럼 w=87, h=76 / 일반 한글 max w<=64, h<=66)
        ink = (inv == 0).astype(np.uint8)
        col_sum = ink.sum(axis=0)
        raw_runs = []
        in_run = False
        start = 0
        for i, v in enumerate(col_sum):
            if v > 0 and not in_run:
                start = i
                in_run = True
            elif v == 0 and in_run:
                raw_runs.append((start, i))
                in_run = False
        if in_run:
            raw_runs.append((start, len(col_sum)))

        runs = []
        for a, b in raw_runs:
            if (b - a) < 4 or int(ink[:, a:b].sum()) < 20:
                continue
            ys = np.where(ink[:, a:b].sum(axis=1) > 0)[0]
            ww = b - a
            hh = int(ys[-1] - ys[0] + 1)
            # 클럽/티어 엠블럼 아이콘 제거 (실측: 드록바.png 엠블럼 h=76 / 붙은 한글 '아웅'은 w=81, h=65)
            if hh >= 70:
                inv[:, a:b] = 255
                continue
            runs.append({
                'x0': a, 'x1': b, 'w': ww,
                'y0': int(ys[0]), 'y1': int(ys[-1]),
                'h': hh,
            })

        padded = cv2.copyMakeBorder(inv, 25, 25, 25, 25, cv2.BORDER_CONSTANT, value=255)

        def _clean_nick(s):
            s = re.sub(r'\s+', '', (s or '').strip())
            return re.sub(r'[^가-힣ㄱ-ㅎㅏ-ㅣa-zA-Z0-9]', '', s)

        def _count_kor(s):
            return len(re.findall(r'[가-힣]', s))

        ke_cfg = '--psm 7 --oem 3 -c preserve_interword_spaces=0'
        kor_cfg = '--psm 7 --oem 3 -c preserve_interword_spaces=0'
        eng_cfg = (
            '--psm 7 --oem 3 -c preserve_interword_spaces=0 '
            '-c tessedit_char_whitelist=abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
        )

        # 3. 1차 전체 라인 OCR (kor+eng, 엠블럼 제거된 이미지)
        raw_ke = pytesseract.image_to_string(padded, lang='kor+eng', config=ke_cfg).strip()
        ke_clean = _clean_nick(raw_ke)
        ke_kor_cnt = _count_kor(ke_clean)

        # 순수 한글(영문/숫자/오인식 기호 없음) -> 즉시 반환
        if ke_clean and not re.search(r'[0-9a-zA-Z*{}\[\]<>《》|+_\\/~`^@#$%『』]', raw_ke):
            result = ke_clean
        else:
            # 4. 혼합 / 영문 분기 처리
            result = ke_clean

            # FC 온라인 4배 확대(높이 22px) 스코어보드 영문·숫자 기준선 (A,G,W,f,c,2 실측: y1≈71, h<=59)
            def _is_ascii_band(r):
                return (68 <= r['y1'] <= 73) and (r['h'] <= 61)

            has_wide_run = any(r['w'] >= 44 for r in runs)

            # 한글도 없고 넓은(>=44px) 글자도 없으면 순수 영문/숫자 -> eng 전용 재판독
            if ke_kor_cnt == 0 and not has_wide_run:
                raw_e = pytesseract.image_to_string(padded, lang='eng', config=eng_cfg)
                result = _clean_nick(raw_e) or ke_clean
            elif runs and len(runs) <= 24:
                # 한글 분리 음절(예: '마' -> 'ㅁ'(y1=59) + 'ㅏ'(h=65))만 병합 (영문 'AGW'/'fc2'는 기준선 일치로 미병합)
                merged = []
                for r in runs:
                    if merged:
                        prev = merged[-1]
                        gap = r['x0'] - prev['x1']
                        comb_w = r['x1'] - prev['x0']
                        if gap <= 10 and comb_w <= 64 and (not _is_ascii_band(prev) or not _is_ascii_band(r)):
                            prev['x1'] = r['x1']
                            prev['w'] = comb_w
                            prev['y0'] = min(prev['y0'], r['y0'])
                            prev['y1'] = max(prev['y1'], r['y1'])
                            prev['h'] = prev['y1'] - prev['y0'] + 1
                            continue
                    merged.append(dict(r))

                def _classify_run(r):
                    if not _is_ascii_band(r):
                        return 'kor'
                    if r['w'] < 44:
                        return 'eng'
                    # 기준선 안의 넓은 글자('W'=61px, 'M'=50px 등)는 kor vs eng 신뢰도 비교로 판별
                    sub = cv2.copyMakeBorder(inv[:, r['x0']:r['x1']], 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)
                    dk = pytesseract.image_to_data(sub, lang='kor', config='--psm 10 --oem 3', output_type=pytesseract.Output.DICT)
                    de = pytesseract.image_to_data(
                        sub, lang='eng',
                        config='--psm 10 --oem 3 -c tessedit_char_whitelist=abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789',
                        output_type=pytesseract.Output.DICT,
                    )
                    k_best = max(((int(dk['conf'][i]), dk['text'][i].strip()) for i in range(len(dk['text'])) if dk['text'][i].strip()), default=(-1, ''))
                    e_best = max(((int(de['conf'][i]), de['text'][i].strip()) for i in range(len(de['text'])) if de['text'][i].strip()), default=(-1, ''))
                    if k_best[0] < 0 and e_best[0] < 0:
                        return 'ambig'
                    if e_best[1] and re.fullmatch(r'[A-Za-z0-9]', e_best[1]) and e_best[0] > k_best[0]:
                        return 'eng'
                    return 'kor'

                kinds = [_classify_run(r) for r in merged]
                # 'M'(BMW)처럼 kor/eng 단독 판정이 모두 비는 기준선 글자는 인접 글자가 eng면 eng로 합류
                for idx, kind in enumerate(kinds):
                    if kind == 'ambig':
                        left_eng = idx > 0 and kinds[idx - 1] == 'eng'
                        right_eng = (idx + 1) < len(kinds) and kinds[idx + 1] == 'eng'
                        kinds[idx] = 'eng' if (left_eng or right_eng) else 'kor'

                spans = []
                for r, kind in zip(merged, kinds):
                    if spans and spans[-1]['kind'] == kind:
                        spans[-1]['x1'] = r['x1']
                    else:
                        spans.append({'kind': kind, 'x0': r['x0'], 'x1': r['x1']})

                if len(spans) == 1:
                    if spans[0]['kind'] == 'eng':
                        raw_e = pytesseract.image_to_string(padded, lang='eng', config=eng_cfg)
                        result = _clean_nick(raw_e) or ke_clean
                    else:
                        raw_k = pytesseract.image_to_string(padded, lang='kor', config=kor_cfg)
                        rk_clean = _clean_nick(raw_k)
                        if rk_clean and _count_kor(rk_clean) >= ke_kor_cnt:
                            result = rk_clean
                else:
                    parts = []
                    for sp in spans:
                        sub = cv2.copyMakeBorder(
                            inv[:, sp['x0']:sp['x1']], 20, 20, 20, 20,
                            cv2.BORDER_CONSTANT, value=255,
                        )
                        if sp['kind'] == 'kor':
                            t = _clean_nick(pytesseract.image_to_string(sub, lang='kor', config=kor_cfg))
                        else:
                            t = _clean_nick(pytesseract.image_to_string(sub, lang='eng', config=eng_cfg))
                        if not t:
                            t = _clean_nick(pytesseract.image_to_string(sub, lang='kor+eng', config=ke_cfg))
                        parts.append(t)
                    hybrid = _clean_nick(''.join(parts))
                    # 안전장치: 분리 과정에서 한글 음절이 깨져 한글 개수가 줄어들면 원본 kor+eng 결과 유지
                    if hybrid and _count_kor(hybrid) >= ke_kor_cnt:
                        result = hybrid

        if not result or len(result) > 30:
            return None

        return result
    except Exception as e:
        if config.DEBUG_MODE:
            print(f"닉네임 OCR 오류: {e}")
        return None


def read_opp_match_nickname(region=None):
    """매칭 '팀 정보' 화면 우측 상대 닉네임(1차 인식)을 읽습니다.

    실패 시 None을 반환해 기존 인게임 상단 스코어보드 OCR이 폴백으로 동작하도록 합니다.
    """
    try:
        pytesseract.pytesseract.tesseract_cmd = config.TESSERACT_PATH
        target_region = region or config.OPP_MATCH_NICK_AREA
        arr = np.array(pyautogui.screenshot(region=target_region).convert('L'))
        up = cv2.resize(arr, None, fx=3.0, fy=3.0, interpolation=cv2.INTER_CUBIC)
        _, bw = cv2.threshold(up, 160, 255, cv2.THRESH_BINARY)
        inv = 255 - bw
        padded = cv2.copyMakeBorder(inv, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)

        def _clean(s):
            s = re.sub(r'\s+', '', (s or '').strip())
            return re.sub(r'[^가-힣ㄱ-ㅎㅏ-ㅣa-zA-Z0-9]', '', s)

        raw_ke = pytesseract.image_to_string(padded, lang='kor+eng', config='--psm 7 --oem 3 -c preserve_interword_spaces=0').strip()
        cleaned = _clean(raw_ke)
        # 한글이 전혀 없으면 순수 영문/숫자 전용으로 1회 재판독 ('CitvOfMatch' 등 오인식 방지)
        if cleaned and not re.search(r'[가-힣ㄱ-ㅎㅏ-ㅣ]', cleaned):
            eng_cfg = (
                '--psm 7 --oem 3 -c preserve_interword_spaces=0 '
                '-c tessedit_char_whitelist=abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
            )
            raw_e = pytesseract.image_to_string(padded, lang='eng', config=eng_cfg).strip()
            cleaned = _clean(raw_e) or cleaned

        if not cleaned or len(cleaned) > 30:
            return None
        return cleaned
    except Exception:
        return None


def read_opp_match_point(region=None, min_blue_px=150):
    """매칭 '팀 정보' 화면 우측 상대 점수(예: '1189점')를 파란색 픽셀 확인 후 OCR로 읽습니다.

    반환: int(유효 점수) 또는 None (아직 상대 점수 미노출 / 인식 실패).
    """
    try:
        pytesseract.pytesseract.tesseract_cmd = config.TESSERACT_PATH
        target_region = region or config.OPP_MATCH_POINT_AREA
        img_rgb = np.array(pyautogui.screenshot(region=target_region))
        r = img_rgb[:, :, 0].astype(np.int16)
        g = img_rgb[:, :, 1].astype(np.int16)
        b = img_rgb[:, :, 2].astype(np.int16)
        mask = ((b - r) > 60) & (b > 130) & (g > 70)
        if int(mask.sum()) < min_blue_px:
            return False  # 아직 상대 점수 미노출 (재시도 횟수 미차감)

        bw = np.where(mask, 0, 255).astype(np.uint8)
        up = cv2.resize(bw, None, fx=3.0, fy=3.0, interpolation=cv2.INTER_CUBIC)
        up = cv2.copyMakeBorder(up, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)
        raw = pytesseract.image_to_string(up, lang='kor', config='--psm 7 --oem 3').strip()
        compact = re.sub(r'\s+', '', raw)
        m = re.search(r'(\d{1,5})점', compact)
        if not m:
            return None
        val = int(m.group(1))
        if 1 <= val <= 10000:
            return val
        return None
    except Exception:
        return None


def read_match_time(region=None):
    """인게임 경기 시간 영역을 OCR로 읽어 '45:12' 같은 문자열을 반환합니다."""
    try:
        target_region = region or config.IN_GAME_TIME_AREA
        img = pyautogui.screenshot(region=target_region)
        gray = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2GRAY)
        gray = cv2.resize(gray, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC)
        _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

        raw = pytesseract.image_to_string(
            binary,
            config="--psm 7 --oem 3 -c tessedit_char_whitelist=0123456789:+'",
        ).strip()
        if not raw:
            return None

        m = re.search(r"(\d{1,3}):(\d{2})(\+\d{1,2})?", raw)
        if m:
            minute = int(m.group(1))
            sec = int(m.group(2))
            if 0 <= minute <= 120 and 0 <= sec <= 59:
                return m.group(0)
            return None
        m_min = re.search(r"(\d{1,3})'", raw)
        if m_min:
            minute = int(m_min.group(1))
            if 0 <= minute <= 120:
                return f"{minute}'"
        return None
    except Exception:
        return None


def is_check_score():
    """인게임 실시간 스코어를 이미지 매칭으로 판독하여 점수 차이를 반환합니다."""
    scores = get_live_score()
    if scores is None:
        return None
    my_score, opp_score = scores
    return my_score - opp_score

def read_pk_score(region):
    img = pyautogui.screenshot(region=region)

    # OpenCV 전처리
    img = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2GRAY)

    # 4배 확대
    img = cv2.resize(
        img,
        None,
        fx=4,
        fy=4,
        interpolation=cv2.INTER_CUBIC
    )

    # 이진화
    _, img = cv2.threshold(
        img,
        180,
        255,
        cv2.THRESH_BINARY
    )

    # OCR
    return pytesseract.image_to_string(
        img,
        config='--oem 3 --psm 7 -c tessedit_char_whitelist=0123456789'
    ).strip()


def recognize_score(region, start_num=0, end_num=6, mode='score'):
    if getattr(sys, 'frozen', False):
        base_dir = os.path.dirname(sys.executable)
    else:
        base_dir = os.path.dirname(os.path.abspath(__file__))

    # mode 변수로 폴더 경로 자동 지정 ('score' 또는 'pk')
    template_dir = os.path.join(base_dir, 'images', mode)

    # 전달받은 시작/종료 숫자로 탐색 범위 동적 생성
    search_range = range(start_num, end_num + 1) 

    for i in search_range:
        filename = f"{i}.png"
        template_path = os.path.join(template_dir, filename)

        if not os.path.exists(template_path):
            continue

        try:
            match = pyautogui.locateOnScreen(template_path, region=region, confidence=0.85, grayscale=True)
            if match is not None:
                return str(i)
        except pyautogui.ImageNotFoundException:
            continue
        except Exception:
            continue

    return ""

def capture_unrecognized_images(mode, my_region, opp_region):
    """
    이미지 인식 실패 시 미인식 이미지를 저장하는 공통 함수
    - mode: 저장할 폴더 및 파일명 구분 ('score' 또는 'pk')
    - my_region: 내 점수 캡처 영역 (예: config.MY_SCORE_AREA)
    - opp_region: 상대 점수 캡처 영역 (예: config.OPP_SCORE_AREA)
    """
    # exe/py 환경에 맞춘 경로 탐색
    if getattr(sys, 'frozen', False):
        base_dir = os.path.dirname(sys.executable)
    else:
        base_dir = os.path.dirname(os.path.abspath(__file__))

    # 전달받은 mode('score' 또는 'pk')로 저장 폴더 동적 생성
    save_dir = os.path.join(base_dir, 'images', mode)
    os.makedirs(save_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # 내 점수 저장
    my_save_path = os.path.join(save_dir, f"{timestamp}_{mode}_my_s.png")
    pyautogui.screenshot(my_save_path, region=my_region)
    
    # 상대 점수 저장
    opp_save_path = os.path.join(save_dir, f"{timestamp}_{mode}_opp_s.png")
    pyautogui.screenshot(opp_save_path, region=opp_region)