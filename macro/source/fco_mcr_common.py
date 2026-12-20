import cv2
import numpy as np
import pyautogui
import fco_mcr_config as config
import pytesseract
import re
from collections import Counter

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