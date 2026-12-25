import cv2
import numpy as np
import pyautogui
import fco_mcr_config as config
import pytesseract
import re
from collections import Counter, namedtuple

Box = namedtuple('Box', ['left', 'top', 'width', 'height'])
_template_cache = {}

def _load_gray_template(image_path):
    """템플릿 PNG를 최초 1회만 흑백으로 읽어 메모리에 캐싱합니다 (한글 경로 대응)."""
    if image_path in _template_cache:
        return _template_cache[image_path]
    try:
        data = np.fromfile(image_path, dtype=np.uint8)
        tmpl = cv2.imdecode(data, cv2.IMREAD_GRAYSCALE)
    except Exception:
        tmpl = None
    _template_cache[image_path] = tmpl
    return tmpl

def capture_gray_frame():
    """루프당 1회 전체 화면을 흑백 NumPy 배열로 캡처합니다."""
    try:
        return np.array(pyautogui.screenshot().convert('L'))
    except Exception:
        return None

def find_image_in_frame(frame, image, confidence=0.7, region=None):
    """미리 캡처된 흑백 프레임에서 region 슬라이싱 + 캐싱 템플릿으로 빠르게 탐색합니다."""
    if frame is None:
        return find_image(image, confidence=confidence, region=region)
    tmpl = _load_gray_template(image)
    if tmpl is None:
        return None
    fh, fw = frame.shape[:2]
    th, tw = tmpl.shape[:2]
    if region:
        rx, ry, rw, rh = region
        x1 = max(0, int(rx))
        y1 = max(0, int(ry))
        x2 = min(fw, int(rx + rw))
        y2 = min(fh, int(ry + rh))
    else:
        x1, y1, x2, y2 = 0, 0, fw, fh
    if (x2 - x1) < tw or (y2 - y1) < th:
        return None
    crop = frame[y1:y2, x1:x2]
    res = cv2.matchTemplate(crop, tmpl, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, max_loc = cv2.minMaxLoc(res)
    if max_val >= confidence:
        return Box(x1 + int(max_loc[0]), y1 + int(max_loc[1]), int(tw), int(th))
    return None

def find_image(image, confidence=0.7, region=None):
    try :
        return pyautogui.locateOnScreen(image,  confidence=confidence, grayscale=True, region=region) 
    except Exception :
        return None  


def read_pk_score(region):
    original = np.array(
        pyautogui.screenshot(region=region).convert('L')
    )
    # 1차: cubic 확대
    img = cv2.resize(
        original,
        None,
        fx=5,
        fy=5,
        interpolation=cv2.INTER_CUBIC
    )
    img = cv2.equalizeHist(img)
    _, binary = cv2.threshold(
        img,
        0,
        255,
        cv2.THRESH_BINARY + cv2.THRESH_OTSU
    )

    cv2.imwrite("binary.png",binary)
    cv2.imwrite("img.png",img)

    # text = pytesseract.image_to_string(
    #     binary,
    #     config='--psm 10 --oem 3 -c tessedit_char_whitelist=0123456789'
    # ).strip()
    text = pytesseract.image_to_string(
            img,
            config='--psm 10 --oem 3 -c tessedit_char_whitelist=0123456789'
        ).strip()
    if text.isdigit():
        return text
    # 2차: nearest 확대
    # 뭉개진 게임 폰트에서는 오히려 이게 더 잘 먹힐 때 있음
    img = cv2.resize(
        original,
        None,
        fx=6,
        fy=6,
        interpolation=cv2.INTER_NEAREST
    )
    _, binary = cv2.threshold(
        img,
        0,
        255,
        cv2.THRESH_BINARY + cv2.THRESH_OTSU
    )
    text = pytesseract.image_to_string(
        binary,
        config='--psm 10 --oem 3 -c tessedit_char_whitelist=0123456789'
    ).strip()
    return text