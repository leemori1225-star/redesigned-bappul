import pyautogui, pydirectinput, time, random, requests, subprocess, cv2, psutil, pytesseract, traceback
from datetime import datetime
from fco_mcr_score import get_live_score, is_check_score, read_match_time, read_opp_match_nickname, read_opp_match_point, read_opp_nickname, recognize_score, capture_unrecognized_images
from fco_mcr_common import find_image, capture_gray_frame, find_image_in_frame
import fco_mcr_config as config
import fco_mcr_api as api
import fco_mcr_scorers as scorers
import sys
import numpy as np
import os
import difflib
import re

pytesseract.pytesseract.tesseract_cmd = config.TESSERACT_PATH

# --- [0. 로깅 및 유틸리티 함수] ---

def log_debug(msg):
    """디버그 모드일 때만 일반 로그를 출력합니다."""
    if config.DEBUG_MODE:
        print(f"[{datetime.now().strftime('%H:%M:%S')}] ℹ️ {msg}")

def log_error(context, e):
    """에러를 출력하되 프로그램이 멈추지 않도록 합니다."""
    if config.DEBUG_MODE:
        print(f"[{datetime.now().strftime('%H:%M:%S')}] ⚠️ [{context} 오류]: {e}")

def get_total_power():
    try:
        cpu_p = psutil.cpu_percent()
        cpu_w = 10.0 + (60.0 * (cpu_p / 100.0))
        gpu_w = 45.0  # 고정값 또는 환경에 맞게 조절
    except Exception as e:
        log_error("전력 측정", e)
        cpu_w, gpu_w = 25.0, 45.0
    return round(gpu_w, 1), round(cpu_w, 1)

def send_push(message):
    config.reload()
    if not config.TELEGRAM_TOKEN or "입력하세요" in config.TELEGRAM_TOKEN:
        return
    if not config.CHAT_ID or "입력하세요" in config.CHAT_ID:
        return
    
    try:
        url = f"https://api.telegram.org/bot{config.TELEGRAM_TOKEN}/sendMessage"
        payload = {"chat_id": config.CHAT_ID, "text": message}
        response = requests.post(url, json=payload, timeout=5)
        if response.status_code != 200:
            log_error("텔레그램 전송", f"상태 코드 {response.status_code}")
    except Exception as e:
        log_error("텔레그램 전송", e)

# --- [1. 대시보드 상태 업데이트] ---

def update_dashboard(labels, last_check_time):
    """실시간 가동 시간, 전력, 예상 전기료를 계산하고 UI를 업데이트합니다."""
    try:
        ELECTRICITY_UNIT_PRICE = 200
        now = time.time()
        elapsed = now - config.state.start_timestamp
        gpu_w, cpu_w = get_total_power()
        total_w = gpu_w + cpu_w
        
        delta_time_h = (now - last_check_time) / 3600.0
        config.state.total_energy_wh += total_w * delta_time_h
        current_cost = (config.state.total_energy_wh / 1000.0) * ELECTRICITY_UNIT_PRICE

        h, m, s = int(elapsed // 3600), int((elapsed % 3600) // 60), int(elapsed % 60)
        labels['timer'].set(f"가동 시간: {h:02d}:{m:02d}:{s:02d}")
        labels['power'].set(f"실시간:{total_w:.1f}W(G:{gpu_w},C:{cpu_w:.1f}) | 누적:{config.state.total_energy_wh:.2f}Wh")
        labels['cost'].set(f"예상 누적 전기료: {current_cost:.1f} 원")
        
        return now
    except Exception as e:
        log_error("대시보드 업데이트", e)
        return last_check_time

def check_inactivity(now):
    """무반응 상태를 감지하고 알림을 보냅니다."""
    try:
        inactive_min = (now - config.state.last_update_time) / 60
        if inactive_min >= 23 and not config.state.stuck_alert_sent:
            pydirectinput.press('esc')
            time.sleep(random.uniform(*config.DELAY_SHORT))
            send_push(f"[알림] {int(inactive_min)}분간 전적 갱신이 없습니다. 확인 바랍니다.")
            config.state.stuck_alert_sent = True
    except Exception as e:
        log_error("무반응 감지", e)

# --- [2. 게임 로직 처리 분리] ---

_VALID_TACTIC_KEYS = set("0123456789abcdefghijklmnopqrstuvwxyz") | {f"f{i}" for i in range(1, 13)}

def _normalize_tactic_key(raw):
    key = str(raw or "").strip().lower()
    return key if key in _VALID_TACTIC_KEYS else None

def _is_unranked_rank(rank_crop_gray):
    """로비 순위 영역이 '순위권 이탈'(또는 유사 문구)인지 템플릿 우선(+모호 구간 OCR 보조)으로 판별합니다."""
    if rank_crop_gray is None or rank_crop_gray.size == 0:
        return False
    score_val = None
    if os.path.exists(config.IMG_UNRANKED):
        from fco_mcr_common import _load_gray_template
        tmpl = _load_gray_template(config.IMG_UNRANKED)
        if tmpl is not None:
            ch, cw = rank_crop_gray.shape[:2]
            th, tw = tmpl.shape[:2]
            if ch >= th and cw >= tw:
                res = cv2.matchTemplate(rank_crop_gray, tmpl, cv2.TM_CCOEFF_NORMED)
                _, max_val, _, _ = cv2.minMaxLoc(res)
                score_val = float(max_val)
                if score_val >= 0.78:
                    return True
    # 템플릿이 없거나 매칭 점수가 애매한 구간(0.45~0.78)에서만 한글 OCR 보조 확인
    if score_val is None or score_val >= 0.45:
        try:
            up = cv2.resize(rank_crop_gray, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC)
            _, bw = cv2.threshold(up, 150, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
            txt = pytesseract.image_to_string(bw, lang='kor', config='--psm 7').strip()
            compact = re.sub(r"\s+", "", txt)
            if any(kw in compact for kw in ("순위권", "이탈", "없음", "권밖")):
                return True
            if difflib.get_close_matches(compact, ["순위권이탈", "순위권없음", "순위권밖"], n=1, cutoff=0.55):
                return True
        except Exception:
            pass
    return False

def _parse_promotion_points(remain_text):
    """'5승격까지4점', '승격까지16점' 등 OCR 문자열에서 승격까지 남은 점수를 추출합니다."""
    if not remain_text:
        return None
    compact = str(remain_text).replace(" ", "").replace("5승격", "승격").replace("5잔류", "잔류")
    m = re.search(r"승격(?:까지)?(\d{1,3})점?", compact)
    if m:
        return int(m.group(1))
    m = re.search(r"(\d{1,3})점", compact)
    if m:
        return int(m.group(1))
    return None

def process_lobby(labels, status_var, push_settings, push_active):
    """로비 상태일 때의 점수, 랭크 판독 및 목표 달성 여부를 체크합니다."""
    status_var.set("● Lobby - 경기 시작 시도")
    try:
        # 티어 OCR 판독 (작성하실 부분)
        # 1. 화면 캡처
        tier_img = pyautogui.screenshot(region=config.TIER_AREA)
        
        # 2. OpenCV를 활용한 이미지 전처리 (정확도 대폭 향상)
        tier_cv = np.array(tier_img)
        tier_cv = cv2.cvtColor(tier_cv, cv2.COLOR_RGB2GRAY)
        # 이미지를 2배로 뻥튀기해서 글자를 선명하게 만듦
        tier_cv = cv2.resize(tier_cv, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC)
        # 흑/백으로 완전히 분리 (배경은 까맣게, 글자는 하얗게)
        _, tier_cv = cv2.threshold(tier_cv, 150, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)

        # 3. OCR 판독 (--psm 7: 이미지를 '단일 줄'로 취급하여 인식률 높임)
        tier_str = pytesseract.image_to_string(tier_cv, lang='kor', config='--psm 7').strip()
        # 4. 문자열 후처리 (띄어쓰기 제거)
        tier_str = tier_str.replace(" ", "")
        tier_str = tier_str.replace("l", "1").replace("I", "1").replace("|", "1")
        # 자주 발생하는 Tesseract 오타 사전
        corrections = {
            # 1. 챌린져 오타 방어
            "글던시": "챌린져", "글딘서": "챌린져", "글던세": "챌린져",
            "글린서": "챌린져", "굴린서": "챌린져", "글린시": "챌린져",
            
            # 2. 1부/2부/3부 + 감독 뭉침 현상 방어
            "두급득": "1부감독", "두급둑": "1부감독", "두급죽": "1부감독",  # 👈 '1부'가 '두'로 합체된 것을 강제 분리!
            "3우": "3부", "2우": "2부", "1우": "1부",
            "우급득": "부감독", "우급둑": "부감독", "우굽득": "부감독",
            
            # 3. 감독 단순 오타
            "감족": "감독", "심족": "감독", "갑녹": "감독",
            "급득": "감독", "급둑": "감독", "굽득": "감독",
            
            # 4. 점수/알파벳 오타
            "5잔류": "잔류", "5승격": "승격"            

            # "감족": "감독", "심족": "감독", "갑녹" : "감독",
            # "글던시": "챌린져", "글딘서": "챌린져", "우급둑": "부감독",
            # "두급둑": "부감독", "5잔류": "잔류", "5승격": "승격",
            # "l": "1", "I": "1"
        }
    
        for wrong, right in corrections.items():
            tier_str = tier_str.replace(wrong, right)
        
        # 5. 문자열 후처리 (감독 꼬리표 1차 제거)
        tier_str = tier_str.replace("부감독", "").replace("감독", "")
        
        # 📌 FC 온라인 정식 티어 리스트 (정답지)
        valid_tiers = [
            "세미프로3", "세미프로2", "세미프로1",
            "프로3", "프로2", "프로1",
            "월드클래스3", "월드클래스2", "월드클래스1",
            "마스터3", "마스터2", "마스터1",
            "챌린져3", "챌린져2", "챌린져1",
            "슈퍼챌린져", "챔피언스", "슈퍼챔피언스"
        ]
        
        # 🚀 유사도 매칭 (Fuzzy Matching)
        # n=1: 가장 비슷한 것 1개만 추출, cutoff=0.5: 유사도가 50% 이상일 때만 인정
        matches = difflib.get_close_matches(tier_str, valid_tiers, n=1, cutoff=0.5)
        
        if matches:
            # 정답지와 비슷한 단어를 찾았다면 그 단어로 덮어씌움
            tier_str = matches[0]
            
        # 5. UI 매핑
        if tier_str:
            labels['tier'].set(f"{tier_str}")
            config.state.current_tier = tier_str

        # 🚀 2. 티어에 따른 점수/남은승점 분기 처리
        is_confirmed_non_champ = False
        if "챔피언스" in tier_str:
            config.state.non_champ_streak = 0
            config.state.promotion_points_left = None
            try:
                # 점수 판독
                point_img = pyautogui.screenshot(region=config.POINT_AREA).convert('L')
                point_str = pytesseract.image_to_string(point_img, config='--psm 10 -c tessedit_char_whitelist=0123456789').strip()
                if point_str.isdigit():
                    curr_p = int(point_str)
                    config.state.current_point = curr_p
                    labels['point'].set(f"현재 점수: {curr_p}점")
                    
                    if push_active['use_point'].get():
                        target_p = int(push_settings['target_point'].get() or 0)
                        if curr_p >= target_p and config.state.last_pushed_score != curr_p:
                            send_push(f"[점수 알림] 현재 {curr_p}점입니다! (설정: {target_p}점 이상)")
                            config.state.last_pushed_score = curr_p
        
                    if push_active['use_pgoal'].get():
                        goal_p = int(push_settings['goal_point'].get() or 0)
                        if curr_p >= goal_p:
                            status_var.set("목표 점수 달성!")
                            send_push(f"[완료] 목표 점수({curr_p}점) 달성으로 종료합니다.")
                            return False # 매크로 종료 신호
            except Exception as e:
                log_error("로비 점수 판독", e)
        
            try:
                # 랭크 판독 ('순위권 이탈' 먼저 판별 -> 숫자 오인식/목표 순위 오종료 방지)
                rank_wide = np.array(pyautogui.screenshot(region=config.REGION_RANK_UNRANKED).convert('L'))
                if _is_unranked_rank(rank_wide):
                    config.state.unranked_streak += 1
                    if config.state.unranked_streak >= 2 or config.state.current_rank is None:
                        config.state.is_unranked = True
                        config.state.current_rank = None
                        labels['rank'].set("현재 등수: 순위권 밖")
                    else:
                        log_debug("로비 순위 '순위권 이탈' 감지 (확인 1/2)")
                else:
                    config.state.unranked_streak = 0
                    config.state.is_unranked = False
                    # 기존 RANK_AREA 폭만 슬라이싱해 숫자 판독 (--psm 7로 다자리 순위 인식률 개선)
                    rw = config.RANK_AREA[2]
                    rank_crop = rank_wide[:, :rw]
                    rank_str = pytesseract.image_to_string(
                        rank_crop,
                        config='--psm 7 -c tessedit_char_whitelist=0123456789',
                    ).strip()
                    if rank_str.isdigit() and int(rank_str) > 0:
                        curr_r = int(rank_str)
                        config.state.current_rank = curr_r
                        labels['rank'].set(f"현재 등수: {curr_r}등")
            
                        if push_active['use_rank'].get():
                            target_r = int(push_settings['target_rank'].get() or 0)
                            if curr_r <= target_r and config.state.last_pushed_rank != curr_r:
                                send_push(f"[순위 알림] 현재 {curr_r}위입니다! (설정: {target_r}위 이내)")
                                config.state.last_pushed_rank = curr_r
            
                        if push_active['use_goal'].get():
                            goal_r = int(push_settings['goal_rank'].get() or 0)
                            if curr_r <= goal_r:
                                status_var.set("목표 순위 달성!")
                                send_push(f"[완료] 목표 순위({curr_r}위) 달성으로 종료합니다.")
                                return False # 매크로 종료 신호
            except Exception as e:
                log_error("로비 랭크 판독", e)
            
        else:
            # [그 외 하위 티어] -> '승격 남은 승점' 영역 판독
            if matches:
                config.state.non_champ_streak += 1
                is_confirmed_non_champ = config.state.non_champ_streak >= 2 or config.state.current_point is None
                if is_confirmed_non_champ:
                    config.state.current_point = None
                    config.state.current_rank = None
            try:
                # --- [그 외 하위 티어] : 승점 영역 한글 포함 판독 ---
                log_debug(f"승점 인식 성공:")
                remain_img = pyautogui.screenshot(region=config.REMAIN_POINT_AREA)
                
                # 한글 인식을 위한 OpenCV 전처리 (티어 판독과 동일하게 2배 확대 및 흑백 대비)
                remain_cv = np.array(remain_img)
                remain_cv = cv2.cvtColor(remain_cv, cv2.COLOR_RGB2GRAY)
                remain_cv = cv2.resize(remain_cv, None, fx=2.0, fy=2.0, interpolation=cv2.INTER_CUBIC)
                _, remain_cv = cv2.threshold(remain_cv, 150, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)

                # 숫자 화이트리스트 제한을 없애고, 한국어(kor) 모드로 판독
                remain_str = pytesseract.image_to_string(remain_cv, lang='kor', config='--psm 7').strip()
                log_debug(f"승점 인식 성공: {remain_str}")
                
                # Tesseract 특유의 불필요한 띄어쓰기 제거 (예: "승 격" -> "승격")
                remain_str = remain_str.replace(" ", "").replace("5승격", "승격").replace("5잔류", "잔류")
                promo_pts = _parse_promotion_points(remain_str)
                if promo_pts is not None:
                    config.state.promotion_points_left = promo_pts
                
                if remain_str:
                    labels['point'].set(f"현재 점수: {remain_str}")
                
                labels['rank'].set("현재 등수: -") # 하위 티어는 등수 표기 생략  
            except Exception as e:
                log_error("승격 남은 승점 판독", e)

    except Exception as e:
        log_error("티어 판독", e)
        is_confirmed_non_champ = False
    
    # 팝업 닫기 처리 (로비 확인/경기시작 버튼은 누락 방지를 위해 전체 화면 탐색 유지, 중복 호출 제거)
    try:
        popup1_box = find_image(config.IMG_POPUP_1, 0.85)
        if popup1_box:
            x, y = pyautogui.center(popup1_box)
            pyautogui.click(x, y)
        else:
            popup2_box = find_image(config.IMG_POPUP_2, 0.85, region=config.SEARCH_FHD3)
            if popup2_box:
                x, y = pyautogui.center(popup2_box)
                pyautogui.click(x, y)
                time.sleep(random.uniform(*config.DELAY_LONG))
    except Exception as e:
        log_error("로비 팝업 닫기", e)

    api.report_live_status(
        running=config.state.is_active,
        status_text="로비 대기",
        current_tier=config.state.current_tier,
        current_point=config.state.current_point,
        current_rank=config.state.current_rank,
        promotion_points_left=config.state.promotion_points_left,
        clear_rank_and_point=is_confirmed_non_champ,
        clear_rank=config.state.is_unranked and not is_confirmed_non_champ,
        force=False,
    )

    return True # 계속 실행

def process_match_finish(labels, status_var, auto_exit_vars, push_settings, push_active):
    """경기 종료 후 전적 판독 및 예약 종료 처리를 담당합니다."""
    status_var.set("● 경기 종료 - 결과 기록 중")
    record_done = False
    try:
        time.sleep(random.uniform(*config.DELAY_LONG))
        my_s = recognize_score(config.MY_SCORE_AREA, start_num=0, end_num=6, mode='score')
        opp_s = recognize_score(config.OPP_SCORE_AREA, start_num=0, end_num=6, mode='score')
        
        if my_s and opp_s:
            m, o = int(my_s), int(opp_s)
            #log_debug(f"[RESULT BEFORE PK] my={m}, opp={o}")

            is_pk = False
            pk_my_val = None
            pk_opp_val = None
            if m == o:
                try:
                    is_pk = bool(find_image(config.IMG_PK, 0.75, region=config.REGION_PK))
                except Exception as e:
                    log_error("PK 이미지 찾기", e)

            if is_pk:
                pk_my_s = recognize_score(config.PK_MY_SCORE_AREA, start_num=0, end_num=11, mode='pk')
                pk_opp_s = recognize_score(config.PK_OPP_SCORE_AREA, start_num=0, end_num=11, mode='pk')
                if pk_my_s.isdigit() and pk_opp_s.isdigit():
                    pm, po = int(pk_my_s), int(pk_opp_s)
                    pk_my_val, pk_opp_val = pm, po
                    if pm > po: m += 1
                    elif pm < po: o += 1
                else:
                    log_error("PK 판독", "승부차기 점수 인식 실패")
                    capture_unrecognized_images(mode='pk_', my_region=config.PK_MY_SCORE_AREA, opp_region=config.PK_OPP_SCORE_AREA)

            res_char = "W " if m > o else "D " if m == o else "L "
            current_tier = labels['tier'].get()
            match_fc = 0
            if res_char == "W ": 
                config.state.wins += 1; 
                # "챔피언스"라는 단어가 포함되어 있을 때만(챔피언스, 슈퍼챔피언스) FC를 증가시킵니다.                           
                if "챔피언스" in current_tier:
                    match_fc = 15
                    config.state.earned_fc += match_fc
            elif res_char == "D ": config.state.draws += 1
            else: config.state.losses += 1

            # 서버 DB 저장 (비동기 큐 전송) - 백그라운드 OCR 처리 중이면 최대 4초만 대기
            scorers.wait_until_idle(timeout=4.0)
            final_my_scorers = scorers.get_my_scorers(max_count=int(my_s))
            scorers.log_match_summary(int(my_s), int(opp_s), len(final_my_scorers))
            is_champ_tier = "챔피언스" in (current_tier or "")
            api.report_match_result(
                result_char=res_char,
                my_score=int(my_s),
                opp_score=int(opp_s),
                tier=current_tier,
                point_after=config.state.current_point if is_champ_tier else None,
                rank_after=config.state.current_rank if (is_champ_tier and not config.state.is_unranked) else None,
                promotion_points_left=None if is_champ_tier else config.state.promotion_points_left,
                opponent_nickname=config.state.opp_nickname,
                my_scorers=final_my_scorers,
                earned_fc=match_fc,
                is_pk=is_pk,
                pk_my_score=pk_my_val,
                pk_opp_score=pk_opp_val,
            )

            config.state.recent_results.append(res_char)
            if len(config.state.recent_results) > 15: config.state.recent_results.pop(0)

            # 자정 갱신 체크
            now_date = datetime.now().date()
            if now_date != config.state.last_date:
                send_push(f"[오늘의 전적 알림] 현재 {config.state.wins}승, {config.state.draws}무, {config.state.losses}패!")
                config.state.reset_daily_stats()

            labels['record'].set(f"전적: {config.state.wins}승 {config.state.draws}무 {config.state.losses}패")
            labels['fc'].set(f"획득 FC: {config.state.earned_fc} FC")
            labels['recent'].set(f"최근15경기: {' '.join(config.state.recent_results)}")
            record_done = True
            
            # --- [연승/연패 체크 및 알림 로직 추가] ---
            if len(config.state.recent_results) >= 1:
                clean_results = [r.strip() for r in config.state.recent_results]
                last_res = clean_results[-1]
                
                streak_count = 0
                for r in reversed(clean_results):
                    if r == last_res:
                        streak_count += 1
                    else:
                        break

                try:
                    is_streak_active = push_active['use_streak'].get()
                    threshold_str = push_settings['streak_threshold'].get()
                    
                    #log_debug(f"연속 상태: {streak_count}{last_res} / 알림 ON: {is_streak_active} / 기준값: '{threshold_str}'")

                    if is_streak_active and threshold_str and str(threshold_str).isdigit():
                        threshold = int(threshold_str)
                        if streak_count >= threshold:
                            if last_res == "W":
                                send_push(f"[연승 알림] 현재 {streak_count}연승 달성 중!")
                            elif last_res == "L":
                                send_push(f"[연패 알림] 현재 {streak_count}연패 중입니다.")
                except Exception as push_e:
                    log_error("연승 알림 설정", push_e)

        if not record_done:
            log_error("SCORE 판독", "SCORE 점수 인식 실패")
            capture_unrecognized_images(mode='score_', my_region=config.MY_SCORE_AREA, opp_region=config.OPP_SCORE_AREA)
        else:
            config.state.last_update_time = time.time()
            config.state.stuck_alert_sent = False

        # 웹 원격 '경기 후 종료' 예약 체크
        if getattr(config.state, 'stop_after_match', False):
            config.state.is_active = False
            config.state.stop_after_match = False
            status_var.set("○ 경기 후 원격 정지")
            api.report_live_status(running=False, status_text="경기 후 원격 정지", force=True)

        # 자동 종료 체크
        if auto_exit_vars['use_off'].get() and config.state.target_dt:
            if datetime.now() >= config.state.target_dt:
                send_push(f"[예약 종료] 설정 시간({config.state.target_dt.strftime('%m/%d %H:%M')}) 경과. PC를 종료합니다.")
                time.sleep(random.uniform(*config.DELAY_LONG))
                subprocess.run(["shutdown", "-s", "-f", "-t", "60"], check=True)
                return False

    except Exception as e:
        log_error("경기 종료 결과 처리", e)
        
    pydirectinput.press('space')
    time.sleep(random.uniform(*config.DELAY_LONG))
    return True

def _press_key_hold(key, hold_sec=0.15):
    """DirectX 게임이 짧은 키 입력을 씹지 않도록 일정 시간 누른 뒤 뗍니다."""
    pydirectinput.keyDown(key)
    time.sleep(hold_sec)
    pydirectinput.keyUp(key)

def _parse_match_minute(time_text):
    """'110:23', \"112'\", '120:00+1' 같은 문자열에서 유효 분(0~120)을 추출합니다."""
    if not time_text:
        return None
    m = re.match(r"^\s*(\d{1,3})(?::\d{2}|')", str(time_text))
    if not m:
        return None
    minute = int(m.group(1))
    if minute > 120:
        return None
    return minute

def process_gk_substitution(status_var):
    """연장 무승부 시 포메이션 화면 진입을 대기한 뒤 선발 GK <-> 교체 4번째 GK를 교체합니다."""
    try:
        # 1. 포메이션 화면 진입 여부 확인
        is_formation = find_image(config.IMG_GK_FORMATION, 0.75, region=config.REGION_GK_FORMATION)
        if not is_formation:
            if not os.path.exists(config.IMG_GK_FORMATION):
                log_error("키퍼 교체", f"템플릿 이미지 없음: {config.IMG_GK_FORMATION}")
                config.state.gk_sub_pending = False
                config.state.gk_sub_done = True
                return
            elapsed = time.time() - config.state.gk_sub_requested_at
            if elapsed >= config.GK_SUB_WAIT_TIMEOUT_SEC:
                log_debug("연장 키퍼 교체 대기 타임아웃 - 교체 종료")
                config.state.gk_sub_pending = False
                config.state.gk_sub_done = True
            else:
                status_var.set(f"● 키퍼 교체 화면 대기 ({int(elapsed)}s)")
            return

        status_var.set("● 키퍼 교체 진행 중...")
        log_debug("포메이션 화면 감지 - 키퍼 교체 동작 시작")
        time.sleep(0.35)

        # 2. 선발 GK 줄 클릭
        pyautogui.click(*config.GK_START_CLICK)
        time.sleep(0.35)

        # 3. 교체 아래 4번째 줄(GK) 호버 후 초록 ⇄ 버튼 탐색/클릭
        pyautogui.moveTo(*config.GK_SUB_HOVER, duration=0.15)
        time.sleep(0.45)

        swap_box = None
        try:
            swap_box = pyautogui.locateOnScreen(
                config.IMG_GK_SWAP,
                region=config.REGION_GK_SWAP,
                confidence=0.75,
            )
        except Exception:
            swap_box = None

        if swap_box is not None:
            sx, sy = pyautogui.center(swap_box)
            pyautogui.click(sx, sy)
            log_debug("연장 키퍼 교체 완료 (⇄ 클릭)")
            time.sleep(0.45)
        else:
            log_error("키퍼 교체", "초록 교체 화살표(⇄) 인식 실패")

        # 4. 확인 버튼 클릭 후 경기 복귀
        ok_box = find_image(config.IMG_GK_OK, 0.75, region=config.REGION_GK_OK)
        if ok_box is not None:
            ox, oy = pyautogui.center(ok_box)
            pyautogui.click(ox, oy)
        else:
            pyautogui.click(*config.GK_OK_FALLBACK)
        time.sleep(0.5)

        config.state.gk_sub_pending = False
        config.state.gk_sub_done = True
        status_var.set("● 키퍼 교체 완료")
    except Exception as e:
        log_error("연장 키퍼 교체", e)
        config.state.gk_sub_pending = False
        config.state.gk_sub_done = True

def _match_simple_group(frame, names, confidence, use_fallback=False):
    """루프당 1회 캡처된 흑백 프레임에서 region 우선으로 탐색하고, 필요 시 안전망 전체 탐색을 수행합니다."""
    for img in names:
        path = f"images/{img}.png"
        region = config.SIMPLE_ACTION_REGIONS.get(img)
        box = find_image_in_frame(frame, path, confidence=confidence, region=region)
        if box:
            return img, box
    if use_fallback:
        for img in names:
            region = config.SIMPLE_ACTION_REGIONS.get(img)
            if not region:
                continue
            path = f"images/{img}.png"
            box = find_image_in_frame(frame, path, confidence=confidence, region=None)
            if box:
                log_debug(f"[REGION MISS] {img} -> {box} (전체 화면 안전망 감지)")
                return img, box
    return None, None

def _queue_tactic_change(key, reason, label_desc):
    """전술 변경 요청을 대기열에 등록합니다 (동일 전술 키 중복 입력 방지 + 멱등 2회 전송)."""
    if not key:
        return
    if key == config.state.active_tactic_key:
        log_debug(f"전술 변경 생략({reason}): 이미 활성 전술 키 '{key}' ({label_desc})")
        if reason in ("A", "B"):
            config.state.tactics_ab_fired = True
            config.state.tactics_changed = True
        return
    config.state.pending_tactic = {
        "key": key,
        "reason": reason,
        "desc": label_desc,
        "sends_left": 2,
        "next_send_at": 0.0,
    }
    log_debug(f"전술 변경 예약({reason}): '{key}' ({label_desc})")


def _evaluate_tactics_trigger(my_live, opp_live, cur_min, push_settings, push_active):
    """A/B OR(우선순위 B > A) 및 C(동점 원복 1회) 전술 변경 조건을 평가합니다."""
    diff = my_live - opp_live
    try:
        # B 조건: M분 이상 경과 AND K점 차 이상 열세 -> 전술 Y (우선순위 B > A)
        b_triggered = False
        if push_active['use_tactics_b'].get() and not config.state.tactics_b_fired:
            b_min_raw = str(push_settings['tactics_b_minute'].get()).strip()
            b_diff_raw = str(push_settings['tactics_b_diff'].get()).strip()
            b_min = int(b_min_raw) if b_min_raw.isdigit() else 60
            b_diff = int(b_diff_raw) if b_diff_raw.isdigit() else 1
            b_key = _normalize_tactic_key(push_settings['tactics_b_key'].get())
            if b_key and cur_min is not None and cur_min >= b_min and -10 <= diff <= -abs(b_diff):
                config.state.tactics_b_fired = True
                config.state.tactics_a_fired = True  # B 우선: 이후 A가 덮어쓰지 못하도록 잠금
                b_triggered = True
                _queue_tactic_change(b_key, "B", f"{cur_min}분+ & {diff}점")

        # A 조건: N점 차 이상 열세 -> 전술 X (B가 이미 실행됐으면 덮어쓰지 않음)
        if (
            not b_triggered
            and push_active['use_tactics'].get()
            and not config.state.tactics_a_fired
            and not config.state.tactics_b_fired
        ):
            diff_val = str(push_settings['score_diff'].get()).strip()
            diff_int = int(diff_val) if diff_val.isdigit() else 2
            a_key = _normalize_tactic_key(push_settings['tactics'].get())
            if a_key and -10 <= diff <= -abs(diff_int):
                config.state.tactics_a_fired = True
                _queue_tactic_change(a_key, "A", f"{diff}점 열세")

        # C 조건: A/B 실행 이후 동점 시 원복 -> 전술 Z (연속 2틱 동점 확인, 경기당 1회)
        if (
            push_active['use_tactics_revert'].get()
            and config.state.tactics_ab_fired
            and not config.state.tactics_revert_done
        ):
            if my_live == opp_live:
                config.state.tactics_tie_confirm_count += 1
                if config.state.tactics_tie_confirm_count >= 2:
                    config.state.tactics_tie_confirm_count = 0
                    z_key = _normalize_tactic_key(push_settings['tactics_revert_key'].get())
                    config.state.tactics_revert_done = True
                    if z_key:
                        _queue_tactic_change(z_key, "C", f"동점 원복 {my_live}:{opp_live}")
            else:
                config.state.tactics_tie_confirm_count = 0
        else:
            config.state.tactics_tie_confirm_count = 0
    except Exception as e:
        log_error("전술 조건 체크", e)


def _process_pending_tactic(status_var):
    """scorer_anchor 노출 상태에 맞춰 대기 중인 전술 키를 유지 입력(0.20s) + 0.90s 간격 2회 전송합니다."""
    pending = config.state.pending_tactic
    if not pending:
        return
    now_ts = time.time()
    anchor_visible, last_edge_ts = scorers.get_anchor_state()
    if not anchor_visible:
        return
    # 리플레이/세레머니 종료 직후 앵커 전환 시 0.50초 안정화 대기 (득점자 기록 타이밍과 동기화)
    if last_edge_ts > 0.0 and (now_ts - last_edge_ts) < config.TACTIC_ANCHOR_SETTLE_SEC:
        return
    # 스킵 키(Space/S/ESC) 입력 직후 0.30초 이내 겹침 방지
    if (now_ts - config.state.last_skip_key_ts) < config.TACTIC_SKIP_COOLDOWN_SEC:
        return
    if now_ts < pending["next_send_at"]:
        return

    key = pending["key"]
    reason = pending["reason"]
    attempt = 3 - pending["sends_left"]
    status_var.set(f"● 전술변경({reason}:{key})")
    _press_key_hold(key, config.TACTIC_KEY_HOLD_SEC)
    config.state.last_simple_action_hit = now_ts
    config.state.active_tactic_key = key
    if reason in ("A", "B"):
        config.state.tactics_ab_fired = True
        config.state.tactics_changed = True
    log_debug(f"전술 변경 실행({reason}) {attempt}/2: '{key}' (hold={config.TACTIC_KEY_HOLD_SEC:.2f}s, {pending['desc']})")

    pending["sends_left"] -= 1
    if pending["sends_left"] > 0:
        pending["next_send_at"] = now_ts + config.TACTIC_RETRY_INTERVAL_SEC
    else:
        config.state.pending_tactic = None


def process_simple_actions(status_var):
    """단순 이미지 인식(Space, S, ESC), 득점자 앵커 체크, 동기화된 전술 변경을 처리합니다."""
    try:
        frame = capture_gray_frame()
        now_ts = time.time()
        use_fallback = (
            (now_ts - config.state.last_simple_action_hit) >= config.SIMPLE_ACTION_FALLBACK_SEC
            and (now_ts - config.state.last_simple_fallback_ts) >= config.SIMPLE_ACTION_FALLBACK_SEC
        )
        if use_fallback:
            config.state.last_simple_fallback_ts = now_ts

        # 매칭 '팀 정보' 화면에서 상대 점수 1회 OCR (파란 픽셀이 실제로 뜬 뒤에만 OCR 실행)
        if (
            not config.state.opp_point_checked
            and config.state.opp_point_attempts < 5
            and (now_ts - config.state.last_opp_point_try_ts) >= 0.5
            and find_image_in_frame(frame, config.IMG_TEAM_INFO, 0.80, region=config.REGION_TEAM_INFO)
        ):
            opp_pt = read_opp_match_point()
            config.state.last_opp_point_try_ts = now_ts
            if opp_pt is False:
                # 아직 상대 점수 파란 글씨가 안 뜬 대기 상태 -> 시도 횟수 차감 없이 대기
                pass
            elif opp_pt is not None:
                config.state.opp_point = opp_pt
                config.state.opp_point_checked = True
                log_debug(f"상대 점수 인식: {opp_pt}점")
                if not config.state.opp_nickname_checked:
                    opp_nick = read_opp_match_nickname()
                    if opp_nick:
                        config.state.opp_nickname = opp_nick
                        config.state.opp_nickname_checked = True
                        log_debug(f"상대 닉네임 인식(팀 정보): {opp_nick}")
                api.report_live_status(
                    running=config.state.is_active,
                    status_text="● 매칭 완료 - 경기 준비 중",
                    opp_nickname=config.state.opp_nickname,
                    opp_point=opp_pt,
                    force=True,
                )
            else:
                # 파란 글씨는 보였으나 OCR 실패 -> 최대 5회 재시도
                config.state.opp_point_attempts += 1

        # 내 팀 득점자 앵커 체크 (백그라운드 OCR + 전술 변경 타이밍 동기화 소스)
        scorers.check_and_queue_scorers(frame, my_score=config.state.live_my_score)
        
        # 키/클릭 체크 (진행/선택완료/준비완료/확인 -> 버튼 중심 마우스 클릭, S/SKIP/ESC -> 키 입력)
        click_name, click_box = _match_simple_group(frame, ('fhd4', 'fhd5', 'fhd8', 'fhd9'), 0.7, use_fallback)
        s_name, _ = (None, None) if click_box else _match_simple_group(frame, ('fhds', 'fhdskip'), 0.7, use_fallback)
        esc_name, _ = (None, None) if (click_box or s_name) else _match_simple_group(frame, ('fhdesc', 'fhdesc2'), 0.85, use_fallback)

        if click_box:
            config.state.last_simple_action_hit = now_ts
            config.state.last_skip_key_ts = now_ts
            cx, cy = pyautogui.center(click_box)
            status_var.set(f"● 버튼 클릭 ({click_name})")
            pyautogui.click(cx, cy)
            time.sleep(0.08 if scorers.is_in_early_burst() else random.uniform(*config.DELAY_SHORT))
        elif s_name:
            config.state.last_simple_action_hit = now_ts
            config.state.last_skip_key_ts = now_ts
            status_var.set("● S 이미지 인식")
            pydirectinput.press('s')
            time.sleep(random.uniform(*config.DELAY_MIDDLE))
        elif esc_name:
            config.state.last_simple_action_hit = now_ts
            config.state.last_skip_key_ts = now_ts
            status_var.set("● ESC 이미지 인식")
            pydirectinput.press('esc')
            time.sleep(0.08 if scorers.is_in_early_burst() else random.uniform(*config.DELAY_SHORT))

        # 스킵 키 elif 체인과 분리해 전술 변경 우선순위 기아 방지
        _process_pending_tactic(status_var)
    except Exception as e:
        log_error("단순 액션 처리", e)

# --- [3. 메인 루프 (최적화 됨)] ---

def macro_logic(labels, status_var, auto_exit_vars, push_settings, push_active):
    last_check_time = time.time()
    config.state.start_timestamp = time.time()
    config.state.last_update_time = time.time()
    
    last_live_score_check = 0.0
    last_time_ocr_check = 0.0

    while config.state.is_running:
        try:
            # 0. 웹 원격 명령 폴링 및 상태 하트비트
            api.poll_remote_commands(status_var)
            raw_tier = config.state.current_tier or labels['tier'].get()
            valid_tier = raw_tier if raw_tier and raw_tier.replace(" ", "") not in ("측정중", "미확인") else None
            is_non_champ_hb = bool(valid_tier) and "챔피언스" not in valid_tier and config.state.non_champ_streak >= 2
            api.report_live_status(
                running=config.state.is_active,
                status_text=status_var.get(),
                current_tier=valid_tier,
                current_point=config.state.current_point,
                current_rank=config.state.current_rank,
                promotion_points_left=config.state.promotion_points_left,
                clear_rank_and_point=is_non_champ_hb,
                clear_rank=config.state.is_unranked and not is_non_champ_hb,
                live_my_score=config.state.live_my_score,
                live_opp_score=config.state.live_opp_score,
                match_time_text=config.state.live_match_time,
                opp_nickname=config.state.opp_nickname,
                opp_point=config.state.opp_point,
                live_my_scorers=scorers.get_my_scorers(max_count=config.state.live_my_score) if config.state.live_my_score else None,
                force=False,
            )

            # 1. UI 대시보드 및 무반응 체크
            last_check_time = update_dashboard(labels, last_check_time)
            
            if not config.state.is_active:
                status_var.set("○ 정지 상태")
                time.sleep(random.uniform(*config.DELAY_LONG))
                continue

            check_inactivity(time.time())
            status_var.set("● 매크로 가동 중...")

            # 2. 로비 상태 인식 및 처리
            is_lobby = find_image(config.IMG_LOBBY, 0.7, region=config.REGION_LOBBY)
            if is_lobby:
                #log_debug("로비 인식 성공")
                config.state.last_simple_action_hit = time.time()
                scorers.reset_scorers()
                config.state.reset_match_runtime_state()
                if config.state.live_my_score is not None or config.state.live_opp_score is not None or config.state.live_match_time is not None or config.state.opp_nickname is not None or config.state.opp_point is not None:
                    config.state.live_my_score = None
                    config.state.live_opp_score = None
                    config.state.live_match_time = None
                    config.state.opp_nickname = None
                    config.state.opp_nickname_checked = False
                    config.state.opp_point = None
                    config.state.opp_point_checked = False
                    config.state.opp_point_attempts = 0
                    config.state.last_opp_point_try_ts = 0.0
                    api.report_live_status(
                        running=config.state.is_active,
                        status_text="● 로비 대기",
                        current_tier=valid_tier,
                        current_point=config.state.current_point,
                        current_rank=config.state.current_rank,
                        clear_rank=config.state.is_unranked and not is_non_champ_hb,
                        clear_live_match=True,
                        force=True,
                    )
                if not process_lobby(labels, status_var, push_settings, push_active):
                    config.state.is_active = config.state.is_running = False
                    break # 목표 달성 시 루프 탈출
                time.sleep(random.uniform(*config.DELAY_SHORT))
                continue # 로비 작업 후 루프 처음으로

            # 2.5. 연장 키퍼 교체 대기/진행 중일 때는 단순 액션(Space/ESC) 건너뛰기
            if config.state.gk_sub_pending:
                if find_image(config.IMG_FINISH, 0.7, region=config.REGION_FINISH):
                    config.state.gk_sub_pending = False
                    config.state.gk_sub_done = False
                else:
                    process_gk_substitution(status_var)
                    time.sleep(0.3)
                    continue

            # 3. 인게임 실시간 스코어 및 경기 시간 판독 (리플레이 직후 초반 2.8s 집중 감시 중에는 유예해 1.2s 보드 창 확보)
            now_ts = time.time()
            early_burst = scorers.is_in_early_burst()
            if (not early_burst) and (now_ts - last_live_score_check) >= 2.0:
                last_live_score_check = now_ts
                live_scores = get_live_score()
                if live_scores is not None:
                    my_live, opp_live = live_scores
                    if config.state.match_started_at == 0.0:
                        config.state.match_started_at = now_ts
                    time_changed = False
                    if (now_ts - last_time_ocr_check) >= 5.0:
                        last_time_ocr_check = now_ts
                        match_time = read_match_time()
                        if match_time:
                            new_min = _parse_match_minute(match_time)
                            prev_min = _parse_match_minute(config.state.live_match_time)
                            accept_time = True
                            # 직전 유효 시간 대비 +20분 이상 급점프(예: 14'->114')는 연속 2회 비슷하게 읽힐 때만 수용
                            if prev_min is not None and new_min is not None and (new_min - prev_min) >= 20:
                                if (
                                    config.state.time_jump_candidate is not None
                                    and abs(new_min - config.state.time_jump_candidate) <= 5
                                ):
                                    config.state.time_jump_count += 1
                                else:
                                    config.state.time_jump_candidate = new_min
                                    config.state.time_jump_count = 1
                                if config.state.time_jump_count < 2:
                                    accept_time = False
                                    log_debug(f"경기 시간 급점프 무시(확인 1/2): {config.state.live_match_time} -> {match_time}")
                            else:
                                config.state.time_jump_candidate = None
                                config.state.time_jump_count = 0
                            if accept_time and match_time != config.state.live_match_time:
                                config.state.time_jump_candidate = None
                                config.state.time_jump_count = 0
                                config.state.live_match_time = match_time
                                time_changed = True
                    opp_changed = False
                    if not config.state.opp_nickname_checked:
                        config.state.opp_nickname_checked = True
                        opp_nick = read_opp_nickname()
                        if opp_nick:
                            config.state.opp_nickname = opp_nick
                            opp_changed = True
                            log_debug(f"상대 닉네임 인식(참고용): {opp_nick}")
                    prev_pair = (config.state.live_my_score, config.state.live_opp_score)
                    if my_live > (0 if prev_pair[0] is None else prev_pair[0]):
                        scorers.notify_goal_scored()
                    if prev_pair != (my_live, opp_live) or time_changed or opp_changed:
                        config.state.live_my_score = my_live
                        config.state.live_opp_score = opp_live
                        api.report_live_status(
                            running=config.state.is_active,
                            status_text="● 경기 진행 중",
                            current_tier=valid_tier,
                            current_point=config.state.current_point,
                            current_rank=config.state.current_rank,
                            opp_nickname=config.state.opp_nickname,
                            opp_point=config.state.opp_point,
                            live_my_score=my_live,
                            live_opp_score=opp_live,
                            match_time_text=config.state.live_match_time,
                            live_my_scorers=scorers.get_my_scorers(max_count=my_live),
                            force=True,
                        )
                    cur_min = _parse_match_minute(config.state.live_match_time)
                    _evaluate_tactics_trigger(my_live, opp_live, cur_min, push_settings, push_active)

                    # 3.5. 연장 키퍼 교체 트리거 (설정 시간 ~ 120분, 1경기 1회, '무승부' 옵션 분기, 오인식 방어: 4분 경과 하한 + 연속 2회 확인)
                    if push_active['use_gk_sub'].get() and not config.state.gk_sub_done and not config.state.gk_sub_pending:
                        try:
                            gk_min_raw = str(push_settings['gk_sub_minute'].get()).strip()
                            target_gk_min = int(gk_min_raw) if gk_min_raw.isdigit() else 110
                            real_elapsed = now_ts - config.state.match_started_at if config.state.match_started_at > 0 else 0.0
                            elapsed_ok = (target_gk_min < 90) or (real_elapsed >= 240.0)
                            need_draw = bool(push_active['use_gk_sub_draw'].get())
                            score_ok = (my_live == opp_live) if need_draw else True
                            if score_ok and elapsed_ok and cur_min is not None and target_gk_min <= cur_min <= 120:
                                config.state.gk_sub_confirm_count += 1
                                if config.state.gk_sub_confirm_count >= 2:
                                    config.state.gk_sub_confirm_count = 0
                                    _press_key_hold('esc', 0.30)
                                    config.state.gk_sub_pending = True
                                    config.state.gk_sub_requested_at = time.time()
                                    status_var.set(f"● 연장 키퍼 교체 예약 ({cur_min}분, ESC)")
                                    log_debug(f"연장 키퍼 교체 트리거: {my_live}:{opp_live}, {config.state.live_match_time} (기준 {target_gk_min}분, 무승부조건={need_draw}, 경과 {int(real_elapsed)}s, hold=0.30s)")
                                    continue
                                else:
                                    log_debug(f"연장 키퍼 교체 조건 확인(1/2): {my_live}:{opp_live}, {config.state.live_match_time} (경과 {int(real_elapsed)}s)")
                            else:
                                config.state.gk_sub_confirm_count = 0
                        except Exception as e:
                            config.state.gk_sub_confirm_count = 0
                            log_error("키퍼 교체 트리거 체크", e)

            # 4. 경기 종료 상태 인식 및 처리
            is_finish = find_image(config.IMG_FINISH, 0.7, region=config.REGION_FINISH)
            if is_finish:
                #log_debug("경기 종료 인식 성공")
                config.state.last_simple_action_hit = time.time()
                config.state.live_my_score = None
                config.state.live_opp_score = None
                config.state.live_match_time = None
                config.state.reset_match_runtime_state()
                api.report_live_status(
                    running=config.state.is_active,
                    status_text="● 경기 종료 - 결과 기록 중",
                    clear_live_match=True,
                    force=True,
                )
                if not process_match_finish(labels, status_var, auto_exit_vars, push_settings, push_active):
                    config.state.is_active = config.state.is_running = False
                    break # 예약 종료 시 루프 탈출
                scorers.reset_scorers()
                config.state.opp_nickname = None
                config.state.opp_nickname_checked = False
                config.state.opp_point = None
                config.state.opp_point_checked = False
                config.state.opp_point_attempts = 0
                config.state.last_opp_point_try_ts = 0.0
                continue # 결과 기록 후 루프 처음으로

            # 5. 기타 단순 액션 처리 (버튼 클릭 + 동기화된 전술 변경)
            process_simple_actions(status_var)

        except Exception as e:
            # 예상치 못한 심각한 에러가 나더라도 루프가 죽지 않도록 최상단에서 방어
            log_error("Main Loop Exception", e)
            print(traceback.format_exc())

        time.sleep(0.08 if scorers.is_in_early_burst() else random.uniform(*config.DELAY_SHORT))