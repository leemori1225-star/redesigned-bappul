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

        # 2. 내 점수와 상대 점수를 이미지 매칭으로 판독
        my_score_str = recognize_score(config.IN_MY_SCORE_AREA, start_num=0, end_num=4, mode='livescore')
        opp_score_str = recognize_score(config.IN_OPP_SCORE_AREA, start_num=0, end_num=4, mode='livescore')

        # 둘 중 하나라도 인식을 못했다면 None 반환
        if not my_score_str or not opp_score_str:
            return None

        return int(my_score_str), int(opp_score_str)
    except Exception:
        return None


def read_opp_nickname(region=None):
    """상단 스코어보드 상대 닉네임(참고용)을 경기당 1회 OCR로 읽어 정리 후 반환합니다."""
    try:
        pytesseract.pytesseract.tesseract_cmd = config.TESSERACT_PATH
        target_region = region or config.IN_OPP_NICK_AREA

        # 1. 이미지 캡처
        img = pyautogui.screenshot(region=target_region).convert('L')
        arr = np.array(img)

        # 2. 이미지 확대 (4배)
        arr = cv2.resize(
            arr,
            None,
            fx=4.0,
            fy=4.0,
            interpolation=cv2.INTER_CUBIC,
        )

        # 3. 노이즈 제거
        arr = cv2.GaussianBlur(arr, (3, 3), 0)

        # 4. Otsu 이진화
        _, bw = cv2.threshold(
            arr,
            0,
            255,
            cv2.THRESH_BINARY + cv2.THRESH_OTSU,
        )

        # 5. 글자 반전 및 테두리 추가
        bw = 255 - bw
        bw = cv2.copyMakeBorder(
            bw,
            25, 25, 25, 25,
            cv2.BORDER_CONSTANT,
            value=255,
        )

        # 6. OCR
        raw = pytesseract.image_to_string(
            bw,
            lang='kor+eng',
            config='--psm 7 --oem 3 -c preserve_interword_spaces=0',
        )

        # 7. 문자열 정리
        cleaned = raw.strip()
        cleaned = re.sub(r'\s+', '', cleaned)
        cleaned = re.sub(r'[^가-힣ㄱ-ㅎㅏ-ㅣa-zA-Z0-9]', '', cleaned)

        if not cleaned or len(cleaned) > 30:
            return None

        return cleaned
    except Exception as e:
        if config.DEBUG_MODE:
            print(f"닉네임 OCR 오류: {e}")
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