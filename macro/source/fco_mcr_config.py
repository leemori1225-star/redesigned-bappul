import time
import json
import os
import sys
from datetime import datetime

# --- [1. 매직 넘버 및 문자열 중앙화 (Constants)] ---
DEBUG_MODE = True
TESSERACT_PATH = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
BASE_DIR = os.path.dirname(os.path.abspath(sys.executable)) if getattr(sys, "frozen", False) else os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE_DIR, "fco_settings.json")

# 타이머 및 딜레이 설정
DELAY_SHORT = (0.1, 0.3)
DELAY_LONG = (1.0, 1.3)
DELAY_MIDDLE = (0.5, 0.7)
INACTIVITY_LIMIT_MIN = 40
ELEC_UNIT_PRICE = 200

# 이미지 경로 모음
IMG_LOBBY = "images/match_home.png"
IMG_FINISH = "images/match_highlight.png"
IMG_TACTICS = "images/click0.png"
IMG_POPUP_1 = "images/click1.png"
IMG_POPUP_2 = "images/fhd3.png"
IMG_PK = "images/pk_label.png"
IMG_INGAME = "images/ingameCheck.png"
IMG_GK_FORMATION = "images/gk_formation.png"
IMG_GK_SWAP = "images/gk_swap.png"
IMG_GK_OK = "images/gk_ok.png"
IMG_SCORER_ANCHOR = "images/scorer_anchor.png"
IMG_UNRANKED = "images/unranked.png"
IMG_TEAM_INFO = "images/match_team_info.png"

# [내 팀 득점자 백그라운드 OCR 설정 - 무거울 경우 False로 끄기만 하면 완전 비활성화]
SCORER_OCR_ENABLED = True
REGION_SCORER_ANCHOR = (1430, 790, 250, 88)   # 우하단 전술바 아이콘(≡ 👁 📉 —, 매크로 창과 안 겹침)
SCORER_LEFT_STRIP = (508, 370, 372, 250)     # 왼쪽 득점자 최대 6줄 영역
SCORER_ROW_HEIGHT = 37
SCORER_BASE_Y_BOTTOM = 614
SCORER_NAME_X_REL = (4, 227)
SCORER_MIN_X_REL = (232, 367)
SCORER_MAX_ROWS = 6

# --- [2. 이미지 인식 좌표 (원본 복구 됨!)] ---

TIER_AREA = (329, 263, 331, 63)
REMAIN_POINT_AREA = (1047, 320, 105, 33)
MY_SCORE_AREA = (790, 105, 138, 144)
OPP_SCORE_AREA = (970, 110, 141, 130)

RANK_AREA = (765, 370, 213, 91)
REGION_RANK_UNRANKED = (765, 370, 225, 91) # '순위권 이탈' 템플릿/OCR 영역 (20261231/순위권이탈.png 실측)
REGION_TEAM_INFO = (700, 205, 275, 70)      # 매칭 '팀 정보' 탭 앵커 (20261231/점수.png 실측)
OPP_MATCH_NICK_AREA = (960, 515, 280, 55)    # 매칭 화면 우측 상대 닉네임 (대전꽃미남 y=530~556 실측, 영문 descender 여유 포함)
OPP_MATCH_POINT_AREA = (1026, 608, 155, 42)  # 매칭 화면 우측 상대 점수 (1189점 y=615~640 실측, 티어 아이콘 y=656 분리)
PK_MY_SCORE_AREA = (830, 230, 65, 40)
PK_OPP_SCORE_AREA = (1020, 230, 65, 40)

POINT_AREA = (360, 380, 186, 86)
IN_MY_SCORE_AREA = (320, 93, 40, 40)
IN_OPP_SCORE_AREA = (356, 96, 40, 40)
IN_OPP_NICK_AREA = (412, 104, 178, 22) # 상단 스코어보드 상대 닉네임 (참고용 1회 OCR)
IN_GAME_TIME_AREA = (609, 96, 107, 39)

# [연장 키퍼 교체 좌표/영역 - 1920x1080 창모드 최대화 & 교체 4명 기준]
REGION_GK_FORMATION = (800, 225, 310, 90)
REGION_GK_SWAP = (1525, 920, 125, 85)
REGION_GK_OK = (1440, 985, 250, 90)
GK_START_CLICK = (1350, 757)   # 선발 GK 줄 클릭
GK_SUB_HOVER = (1350, 962)     # 교체 아래 4번째 줄(GK) 마우스 호버
GK_OK_FALLBACK = (1564, 1030)  # 확인 버튼 중심
GK_SUB_WAIT_TIMEOUT_SEC = 60   # 일시정지 예약 후 포메이션 화면 대기 최대 초

# [전술 변경 타이밍/키 씹힘 보완 상수]
TACTIC_KEY_HOLD_SEC = 0.20       # keyDown~keyUp 유지 시간
TACTIC_RETRY_INTERVAL_SEC = 0.90 # 멱등 전술 키 2회 전송 간격
TACTIC_ANCHOR_SETTLE_SEC = 0.50  # scorer_anchor False->True 전환 직후 대기
TACTIC_SKIP_COOLDOWN_SEC = 0.30  # 스킵 키(Space/S/ESC) 직후 전술 입력 보호 간격

# [자동진행을 위한 인식 좌표]
REGION_LOBBY = (220, 120, 245, 95) # 공식경기 감독모드 홈 (요구사항3/공식경기 실측 기반)
REGION_INGAME = (675, 795, 132, 80) # 경기 분석 탭 (인게임.png 실측 기반)
REGION_TACTICS = (675, 795, 132, 80) # click0.png (인게임.png 실측 기반)
REGION_FINISH = (690, 290, 290, 105) # 경기 보상 내역 탭 (경기종료.png 실측 기반)
REGION_PK = (890, 215, 135, 86)      # 승부차기 라벨 (20261228/pklabel.png 실측 기반)
SEARCH_FHD2 = () # 확인 ------------- 일단 제외
SEARCH_FHD3 = (1416, 914, 269, 91) # 공식경기 (요구사항3/공식경기 실측 기반)
SEARCH_FHD4 = (1440, 979, 265, 98) # 진행 (요구사항4 실측 기반 하단 마진 확대)
SEARCH_FHD5 = (642, 626, 290, 126) # 선택완료
SEARCH_FHD6 = (1422, 972, 243, 84) # 다음
SEARCH_FHD7 = () # 확인 ------------- 일단 제외
SEARCH_FHD8 = (1268, 987, 234, 87) # 준비완료 (20261231/준비완료.png 실측 기반)
SEARCH_FHD9 = (1440, 979, 265, 98) # 확인 → (확인1.png 실측 기반, fhd7 중복 제거)
SEARCH_FHDESC = (1516, 970, 112, 94)   # 여유 마진 확대 (±37 / ±28px)
SEARCH_FHDESC2 = (1516, 970, 112, 94)  # 여유 마진 확대 (±39 / ±35px)
SEARCH_FHS = (1727, 988, 106, 88)      # 여유 마진 확대 (±39 / ±31px)
SEARCH_FHSKIP = (1396, 995, 112, 85)   # 여유 마진 확대 (±35 / ±30px)

# [process_simple_actions 전용 region 매핑 - 로비 확인(click1)만 전체 화면 탐색 유지]
SIMPLE_ACTION_REGIONS = {
    'fhd4': SEARCH_FHD4,
    'fhd5': SEARCH_FHD5,
    'fhd8': SEARCH_FHD8,
    'fhd9': SEARCH_FHD9,
    'fhds': SEARCH_FHS,
    'fhdskip': SEARCH_FHSKIP,
    'fhdesc': SEARCH_FHDESC,
    'fhdesc2': SEARCH_FHDESC2,
}
SIMPLE_ACTION_FALLBACK_SEC = 15.0  # 연속 미인식 시 1회 전체 화면 안전망 탐색 주기

# --- [3. 상태 관리(State Management) 객체화] ---
class MacroState:
    def __init__(self):
        # 전적 및 보상
        self.wins = 0
        self.draws = 0
        self.losses = 0
        self.earned_fc = 0
        self.recent_results = []
        
        # 시스템 구동 상태
        self.is_running = True
        self.is_active = False
        self.start_timestamp = time.time()
        self.last_update_time = time.time()
        self.total_energy_wh = 0.0
        
        # 알림 및 제어 기준점
        self.last_date = datetime.now().date()
        self.last_pushed_score = 0
        self.last_pushed_rank = 0
        self.stuck_alert_sent = False
        self.target_dt = None
        self.tactics_changed = False
        self.stop_after_match = False
        self.current_tier = ""
        self.current_point = None
        self.current_rank = None
        self.promotion_points_left = None
        self.non_champ_streak = 0
        self.unranked_streak = 0
        self.is_unranked = False
        self.last_simple_action_hit = time.time()
        self.last_simple_fallback_ts = 0.0
        self.last_skip_key_ts = 0.0
        self.live_my_score = None
        self.live_opp_score = None
        self.live_match_time = None
        self.opp_nickname = None
        self.opp_nickname_checked = False
        self.opp_point = None
        self.opp_point_checked = False
        self.opp_point_attempts = 0
        self.last_opp_point_try_ts = 0.0
        self.active_tactic_key = None
        self.pending_tactic = None
        self.tactics_a_fired = False
        self.tactics_b_fired = False
        self.tactics_ab_fired = False
        self.tactics_revert_done = False
        self.tactics_tie_confirm_count = 0
        self.gk_sub_pending = False
        self.gk_sub_done = False
        self.gk_sub_requested_at = 0.0
        self.gk_sub_confirm_count = 0
        self.match_started_at = 0.0
        self.time_jump_candidate = None
        self.time_jump_count = 0

    def reset_match_runtime_state(self):
        """로비 복귀 및 경기 종료 시 경기 단위 런타임 상태를 일괄 초기화합니다."""
        self.tactics_changed = False
        self.active_tactic_key = None
        self.pending_tactic = None
        self.tactics_a_fired = False
        self.tactics_b_fired = False
        self.tactics_ab_fired = False
        self.tactics_revert_done = False
        self.tactics_tie_confirm_count = 0
        self.gk_sub_pending = False
        self.gk_sub_done = False
        self.gk_sub_requested_at = 0.0
        self.gk_sub_confirm_count = 0
        self.match_started_at = 0.0
        self.time_jump_candidate = None
        self.time_jump_count = 0

    def reset_daily_stats(self):
        """자정 갱신 시 전적 초기화"""
        self.wins = self.draws = self.losses = self.earned_fc = 0
        self.recent_results = []
        self.last_date = datetime.now().date()

# 전역 상태 인스턴스 생성
state = MacroState()

# 외부 설정(json) 관리
TELEGRAM_TOKEN = ""
CHAT_ID = ""
API_ENABLED = True
REMOTE_ENABLED = True
API_BASE_URL = "http://localhost:8080"
API_KEY = "waggu-local-api-key-change-me"
NICKNAME = ""

def load_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def reload():
    global TELEGRAM_TOKEN, CHAT_ID, API_ENABLED, REMOTE_ENABLED, API_BASE_URL, API_KEY, NICKNAME
    cfg = load_config()
    TELEGRAM_TOKEN = cfg.get("TELEGRAM_TOKEN", "")
    CHAT_ID = cfg.get("CHAT_ID", "")
    API_ENABLED = cfg.get("API_ENABLED", True)
    REMOTE_ENABLED = cfg.get("REMOTE_ENABLED", True)
    API_BASE_URL = cfg.get("API_BASE_URL", "http://localhost:8080")
    API_KEY = cfg.get("API_KEY", "waggu-local-api-key-change-me")
    NICKNAME = cfg.get("NICKNAME", "")