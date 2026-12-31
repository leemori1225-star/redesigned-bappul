import tkinter as tk
import os, json, fco_mcr_config as config, fco_mcr_logic as logic
from threading import Thread
from datetime import datetime, timedelta
import ctypes  # 윈도우 API 호출
import fco_mcr_f2 as f2

# --- [1. 유틸리티 및 설정 함수 영역] ---
def toggle_macro(btn_ctrl, status_var):
    config.state.is_active = not config.state.is_active
    if config.state.is_active:
        config.state.last_update_time = logic.time.time() 
        config.state.stuck_alert_sent = False

def save_config(push_settings, push_active):
    config_data = {}
    if os.path.exists(config.CONFIG_FILE):
        try:
            with open(config.CONFIG_FILE, "r", encoding="utf-8") as f:
                config_data = json.load(f)
        except: pass 

    for k, v in push_settings.items(): config_data[k] = v.get()
    for k, v in push_active.items(): config_data[k] = v.get()    

    with open(config.CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config_data, f, ensure_ascii=False, indent=4)
    config.reload()  

def load_config(push_settings, push_active):
    config.reload()
    if not os.path.exists(config.CONFIG_FILE):
        default_data = {
            "target_point": "", "target_rank": "", "goal_rank": "", "goal_point": "",
            "streak_threshold": "", "tactics": "7", "score_diff": "2",
            "TELEGRAM_TOKEN": "여기에_토큰을_입력하세요", "CHAT_ID": "여기에_채팅ID를_입력하세요",
            "API_ENABLED": True, "REMOTE_ENABLED": True, "API_BASE_URL": "http://localhost:8080",
            "API_KEY": "waggu-local-api-key-change-me", "NICKNAME": "",
            "use_point": True, "use_rank": False, "use_goal": False, 
            "use_pgoal": False, "use_streak": True, "use_tactics": True, "use_f2": True,
            "use_tactics_b": False, "tactics_b_minute": "60", "tactics_b_diff": "1", "tactics_b_key": "8",
            "use_tactics_revert": False, "tactics_revert_key": "6",
            "use_gk_sub": False, "use_gk_sub_draw": True, "gk_sub_minute": "110"
        }
        with open(config.CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(default_data, f, ensure_ascii=False, indent=4)
        
    try:
        with open(config.CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            for k, v in push_settings.items():
                if k in data: v.set(data[k])
            for k, v in push_active.items():
                if k in data: v.set(data[k])
            config.TELEGRAM_TOKEN = data.get("TELEGRAM_TOKEN", "")
            config.CHAT_ID = data.get("CHAT_ID", "")
    except: pass

def update_geometry(root):
    root.update_idletasks()
    win_w = 460  # 3열 카드가 예쁘게 들어가는 너비 확보
    win_h = root.winfo_reqheight()
    scr_h = root.winfo_screenheight()
    pos_y = scr_h - win_h - 80 
    if pos_y < 0: pos_y = 0
    root.geometry(f"{win_w}x{win_h}+0+{pos_y}")

def toggle_frame(frame, button, open_text, close_text, root, before_widget=None):
    if frame.winfo_viewable():
        frame.pack_forget()
        button.configure(text=open_text)
    else:
        if before_widget: frame.pack(fill="x", padx=15, pady=5, before=before_widget)
        else: frame.pack(fill="x", padx=15, pady=5)
        button.configure(text=close_text)
    update_geometry(root)

def toggle_auto_off(auto_exit_vars, btn_switch, theme):
    try:
        if auto_exit_vars['use_off'].get():
            auto_exit_vars['use_off'].set(False)
            btn_switch.configure(text="SYSTEM SHUTDOWN: OFF", bg=theme["bg_main"], fg=theme["text_title"])
            config.state.target_dt = None 
        else:
            target_h = int(auto_exit_vars['hour'].get())
            target_m = int(auto_exit_vars['min'].get())
            now = datetime.now()
            dt = now.replace(hour=target_h, minute=target_m, second=0, microsecond=0)
            if dt <= now: dt += timedelta(days=1)
            config.state.target_dt = dt
            auto_exit_vars['use_off'].set(True)
            btn_switch.configure(text="SYSTEM SHUTDOWN: ON", bg=theme["green"], fg="#11111b")
    except: pass

def validate_numbers(P):
    return P == "" or P.isdigit()

# --- [2. 메인 UI (모던 다크 카드 테마)] ---
def start_ui():
    try:
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000002 | 0x00000001)
    except Exception: pass

    config.reload()
    display_nick = config.NICKNAME or "FC Online"
    root = tk.Tk()
    root.title(f"{display_nick} Dashboard")
    
    # 🎨 모던 카드 테마 색상표 (요청하신 스크린샷 톤)
    THEME = {
        "bg_main": "#12141c",    # 전체 딥 네이비 배경
        "bg_card": "#1e2230",    # 카드 배경
        "bg_check": "#f3f4f6",   # 체크박스
        "border": "#2c3145",     # 1px 카드 테두리 선
        "text_title": "#6b7280", # 회색 라벨 텍스트
        "text_main": "#f3f4f6",  # 기본 화이트 텍스트
        "blue": "#3b82f6",       # 승리
        "red": "#ef4444",        # 패배/종료
        "green": "#10b981",      # 진행/채굴/시작
        "yellow": "#f59e0b",     # 무승부
        "gray": "#6b7280",       # 무승부
        "accent": "#89b4fa",     # 텍스트 강조
        "btn_bg": "#252a3a"      # 하단 버튼 배경
    }

    root.configure(bg=THEME["bg_main"])
    root.attributes("-topmost", True)
    vcmd = (root.register(validate_numbers), '%P')

    status_var = tk.StringVar(value="대기 중")
    auto_exit_vars = {'use_off': tk.BooleanVar(value=False), 'hour': tk.StringVar(value="02"), 'min': tk.StringVar(value="00")}
    
    push_settings = {
        'target_point': tk.StringVar(), 'target_rank': tk.StringVar(), 'goal_rank': tk.StringVar(), 'goal_point': tk.StringVar(),
        'streak_threshold': tk.StringVar(), 'tactics': tk.StringVar(value="7"), 'score_diff': tk.StringVar(value="2"),
        'tactics_b_minute': tk.StringVar(value="60"), 'tactics_b_diff': tk.StringVar(value="1"), 'tactics_b_key': tk.StringVar(value="8"),
        'tactics_revert_key': tk.StringVar(value="6"),
        'gk_sub_minute': tk.StringVar(value="110")
    }
    
    # logic.py와 연동되는 원본 데이터
    labels = {
        'timer': tk.StringVar(value="가동 시간: 00:00:00"), 'power': tk.StringVar(value="전력 측정 대기중"),
        'cost': tk.StringVar(value="누적 전기료: 0원"), 'record': tk.StringVar(value="전적: 0승 0무 0패"),
        'fc': tk.StringVar(value="0 FC"), 'point': tk.StringVar(value="측정 중"),
        'rank': tk.StringVar(value="측정 중"), 'recent': tk.StringVar(value=""),
        'tier': tk.StringVar(value="측정 중") # 신규 티어 연동 변수
    }
    
    # UI에 렌더링 될 가공 데이터
    display_vars = {
        'tier': tk.StringVar(value="측정중"), 'point': tk.StringVar(value="0"), 'rank': tk.StringVar(value="0"),
        'fc': tk.StringVar(value="0"), 'win': tk.StringVar(value="0"), 'draw': tk.StringVar(value="0"), 'loss': tk.StringVar(value="0"),
        'total': tk.StringVar(value="0판"), 'win_rate': tk.StringVar(value="승률 0%")
    }

    push_active = {k: tk.BooleanVar(value=v) for k, v in [
        ('use_point',True), ('use_rank',False), ('use_goal',False), ('use_pgoal',False),
        ('use_streak',True), ('use_tactics',True), ('use_tactics_b',False),
        ('use_tactics_revert',False), ('use_f2',True),
        ('use_gk_sub',False), ('use_gk_sub_draw',True),
    ]}

    # 1. 헤더 영역
    header_frame = tk.Frame(root, bg=THEME["bg_main"])
    header_frame.pack(fill="x", padx=15, pady=(15, 10))
    tk.Label(header_frame, text=display_nick, fg=THEME["text_main"], bg=THEME["bg_main"], font=("맑은 고딕", 12, "bold")).pack(side="left")
    
    status_label = tk.Label(header_frame, textvariable=status_var, fg=THEME["green"], bg=THEME["bg_main"], font=("맑은 고딕", 11, "bold"))
    status_label.pack(side="right")
    tk.Label(header_frame, textvariable=labels['timer'], font=("맑은 고딕", 9), fg=THEME["text_title"], bg=THEME["bg_main"]).pack(side="right", padx=15)

    # 2. 2x3 카드 그리드 영역
    grid_frame = tk.Frame(root, bg=THEME["bg_main"])
    grid_frame.pack(fill="x", padx=12, pady=5)
    for i in range(3): grid_frame.columnconfigure(i, weight=1)

    def create_card(row, col, title, value_var, color=THEME["text_main"]):
        outer = tk.Frame(grid_frame, bg=THEME["border"]) # 1px 테두리 기법
        outer.grid(row=row, column=col, sticky="nsew", padx=3, pady=3)
        inner = tk.Frame(outer, bg=THEME["bg_card"])
        inner.pack(fill="both", expand=True, padx=1, pady=1)
        tk.Label(inner, text=title, fg=THEME["text_title"], bg=THEME["bg_card"], font=("맑은 고딕", 9)).pack(pady=(12, 2))
        tk.Label(inner, textvariable=value_var, fg=color, bg=THEME["bg_card"], font=("맑은 고딕", 13, "bold")).pack(pady=(0, 12))
        return inner

    # [1행] 티어, 점수, 등수
    create_card(0, 0, "티어", display_vars['tier'])
    create_card(0, 1, "점수", display_vars['point'])
    create_card(0, 2, "등수", display_vars['rank'])

    # [2행] 승/무/패 (통합 렌더링), 채굴 FC, 진행
    outer_wdl = tk.Frame(grid_frame, bg=THEME["border"])
    outer_wdl.grid(row=1, column=0, sticky="nsew", padx=3, pady=3)
    inner_wdl = tk.Frame(outer_wdl, bg=THEME["bg_card"])
    inner_wdl.pack(fill="both", expand=True, padx=1, pady=1)
    
    tk.Label(inner_wdl, text="승 / 무 / 패", fg=THEME["text_title"], bg=THEME["bg_card"], font=("맑은 고딕", 9)).pack(pady=(12, 2))
    f_wdl = tk.Frame(inner_wdl, bg=THEME["bg_card"])
    f_wdl.pack(pady=(0, 12))
    tk.Label(f_wdl, textvariable=display_vars['win'], fg=THEME["blue"], bg=THEME["bg_card"], font=("맑은 고딕", 13, "bold")).pack(side="left")
    tk.Label(f_wdl, text=" / ", fg=THEME["text_title"], bg=THEME["bg_card"], font=("맑은 고딕", 13, "bold")).pack(side="left")
    tk.Label(f_wdl, textvariable=display_vars['draw'], fg=THEME["gray"], bg=THEME["bg_card"], font=("맑은 고딕", 13, "bold")).pack(side="left")
    tk.Label(f_wdl, text=" / ", fg=THEME["text_title"], bg=THEME["bg_card"], font=("맑은 고딕", 13, "bold")).pack(side="left")
    tk.Label(f_wdl, textvariable=display_vars['loss'], fg=THEME["red"], bg=THEME["bg_card"], font=("맑은 고딕", 13, "bold")).pack(side="left")

    create_card(1, 1, "채굴 FC", display_vars['fc'], THEME["green"])
    create_card(1, 2, "진행", display_vars['total'], THEME["accent"])

    # 3. 최근 15경기 & 승률 영역
    recent_frame = tk.Frame(root, bg=THEME["bg_main"])
    recent_frame.pack(fill="x", padx=15, pady=(5, 10))
    
    tk.Label(recent_frame, textvariable=display_vars['win_rate'], fg=THEME["accent"], bg=THEME["bg_main"], font=("맑은 고딕", 10, "bold")).pack(side="right")
    tk.Label(recent_frame, text="최근경기", fg=THEME["text_title"], bg=THEME["bg_main"], font=("맑은 고딕", 9)).pack(side="left")
    recent_dots_frame = tk.Frame(recent_frame, bg=THEME["bg_main"])
    recent_dots_frame.pack(side="left", padx=10)

    # 📌 문자열 파싱 로직 (UI 매핑)
    def clean_text_filter(*args):
        try:
            display_vars['tier'].set(labels['tier'].get().replace("티어:", "").strip())
            display_vars['point'].set(labels['point'].get().replace("현재 점수:", "").replace("현재 포인트:", "").strip())
            display_vars['rank'].set(labels['rank'].get().replace("현재 순위:", "").replace("현재 등수:", "").strip())
            display_vars['fc'].set(labels['fc'].get().replace("획득 FC:", "").strip())
            
            record_str = labels['record'].get().replace("전적:", "").strip()
            if record_str and "승" in record_str:
                parts = record_str.split()
                w = int(parts[0].replace("승", ""))
                d = int(parts[1].replace("무", ""))
                l = int(parts[2].replace("패", ""))
                display_vars['win'].set(str(w)); display_vars['draw'].set(str(d)); display_vars['loss'].set(str(l))
                
                total = w + d + l
                display_vars['total'].set(f"{total}판")
                if total > 0: display_vars['win_rate'].set(f"승률 {int((w/total)*100)}%")
                else: display_vars['win_rate'].set("승률 0%")
            
            raw_recent = labels['recent'].get().replace("최근15경기:", "").strip()
            for widget in recent_dots_frame.winfo_children(): widget.destroy()
            for char in raw_recent.replace(" ", "").upper():
                if char == 'W': c = THEME["blue"]
                elif char == 'D': c = THEME["gray"]
                elif char == 'L': c = THEME["red"]
                else: continue
                tk.Label(recent_dots_frame, text="■", fg=c, bg=THEME["bg_main"], font=("Consolas", 10)).pack(side="left", padx=1)
        except: pass

    # tier 변경도 감지하도록 추가
    for key in ['tier', 'point', 'rank', 'recent', 'fc', 'record']: 
        labels[key].trace_add('write', clean_text_filter)

    # 4. 버튼 컨트롤 영역
    btn_frame = tk.Frame(root, bg=THEME["bg_main"])
    btn_frame.pack(fill="x", padx=15, pady=(5, 10))
    for i in range(3): btn_frame.columnconfigure(i, weight=1)
    
    def start_action():
        if not config.state.is_active: toggle_macro(None, status_var) 
        status_var.set("게임 중"); status_label.config(fg=THEME["green"])
        
    def stop_action():
        if config.state.is_active: toggle_macro(None, status_var) 
        status_var.set("대기 중"); status_label.config(fg=THEME["text_title"])

    tk.Button(btn_frame, text="일시정지", bg=THEME["btn_bg"], fg=THEME["text_main"], font=("맑은 고딕", 10, "bold"), bd=0, cursor="hand2", command=stop_action).grid(row=0, column=0, sticky="nsew", padx=3, ipady=6)
    tk.Button(btn_frame, text="종료", bg=THEME["btn_bg"], fg=THEME["red"], font=("맑은 고딕", 10, "bold"), bd=0, cursor="hand2", command=lambda: [save_config(push_settings, push_active), root.destroy()]).grid(row=0, column=1, sticky="nsew", padx=3, ipady=6)
    tk.Button(btn_frame, text="▶ 시작", bg=THEME["btn_bg"], fg=THEME["green"], font=("맑은 고딕", 10, "bold"), bd=0, cursor="hand2", command=start_action).grid(row=0, column=2, sticky="nsew", padx=3, ipady=6)

    # 5. 기존 설정 영역들 (이하 완전 동일 유지)
    noti_frame = tk.LabelFrame(root, text=" NOTIFICATION ", font=("Consolas", 9, "bold"), fg=THEME["accent"], bg=THEME["bg_main"], bd=1, relief="ridge", padx=10, pady=10)
    for i in range(2): noti_frame.columnconfigure(i, weight=1)

    noti_settings = [
        (0, 0, push_active['use_point'], "점수 알림:", push_settings['target_point']),
        (0, 1, push_active['use_rank'], "순위 알림:", push_settings['target_rank']),
        (1, 0, push_active['use_pgoal'], "목표 점수:", push_settings['goal_point']),
        (1, 1, push_active['use_goal'], "목표 순위:", push_settings['goal_rank']),
        (2, 0, push_active['use_streak'], "연승/연패:", push_settings['streak_threshold'])
    ]

    for row, col, var, label, entry_var in noti_settings:
        f = tk.Frame(noti_frame, bg=THEME["bg_main"])
        f.grid(row=row, column=col, sticky="w", pady=4, padx=2)
        tk.Checkbutton(f, variable=var, bg=THEME["bg_main"], selectcolor=THEME["bg_check"], activebackground=THEME["bg_main"], bd=0).pack(side="left")
        tk.Label(f, text=label, fg=THEME["text_main"], bg=THEME["bg_main"], font=("맑은 고딕", 8)).pack(side="left")
        if entry_var: tk.Entry(f, textvariable=entry_var, width=5, justify='center', bg=THEME["bg_card"], fg=THEME["text_main"], bd=0, validate="key", validatecommand=vcmd).pack(side="left", padx=5)

    tactics_frame = tk.LabelFrame(root, text=" TACTICS ", font=("Consolas", 9, "bold"), fg=THEME["accent"], bg=THEME["bg_main"], bd=1, relief="ridge", padx=10, pady=8)

    # 1줄: 압박
    f_press = tk.Frame(tactics_frame, bg=THEME["bg_main"])
    f_press.pack(fill="x", pady=(0, 4))
    tk.Checkbutton(f_press, variable=push_active['use_f2'], bg=THEME["bg_main"], selectcolor=THEME["bg_check"], activebackground=THEME["bg_main"], bd=0).pack(side="left")
    tk.Label(f_press, text="압박", fg=THEME["text_main"], bg=THEME["bg_main"], font=("맑은 고딕", 9)).pack(side="left")

    tk.Frame(tactics_frame, height=1, bg=THEME["border"]).pack(fill="x", pady=4)

    # 2줄: 조건 A (점수차 열세)
    f_tac_a = tk.Frame(tactics_frame, bg=THEME["bg_main"])
    f_tac_a.pack(fill="x", pady=2)
    tk.Checkbutton(f_tac_a, variable=push_active['use_tactics'], bg=THEME["bg_main"], selectcolor=THEME["bg_check"], activebackground=THEME["bg_main"], bd=0).pack(side="left")
    tk.Label(f_tac_a, text="A)", fg=THEME["accent"], bg=THEME["bg_main"], font=("Consolas", 8, "bold")).pack(side="left", padx=(0, 3))
    tk.Entry(f_tac_a, textvariable=push_settings['score_diff'], width=3, justify='center', bg=THEME["bg_card"], fg=THEME["text_main"], bd=0, validate="key", validatecommand=vcmd).pack(side="left")
    tk.Label(f_tac_a, text="점↓ 열세", fg=THEME["text_main"], bg=THEME["bg_main"], font=("맑은 고딕", 8)).pack(side="left", padx=(3, 0))
    tk.Entry(f_tac_a, textvariable=push_settings['tactics'], width=4, justify='center', bg=THEME["bg_card"], fg=THEME["text_main"], bd=0).pack(side="right")
    tk.Label(f_tac_a, text="→ 전술", fg=THEME["text_main"], bg=THEME["bg_main"], font=("맑은 고딕", 8)).pack(side="right", padx=(0, 4))

    # 3줄: 조건 B (시간 경과 AND 점수차 열세)
    f_tac_b = tk.Frame(tactics_frame, bg=THEME["bg_main"])
    f_tac_b.pack(fill="x", pady=2)
    tk.Checkbutton(f_tac_b, variable=push_active['use_tactics_b'], bg=THEME["bg_main"], selectcolor=THEME["bg_check"], activebackground=THEME["bg_main"], bd=0).pack(side="left")
    tk.Label(f_tac_b, text="B)", fg=THEME["accent"], bg=THEME["bg_main"], font=("Consolas", 8, "bold")).pack(side="left", padx=(0, 3))
    tk.Entry(f_tac_b, textvariable=push_settings['tactics_b_minute'], width=4, justify='center', bg=THEME["bg_card"], fg=THEME["text_main"], bd=0, validate="key", validatecommand=vcmd).pack(side="left")
    tk.Label(f_tac_b, text="분+ &", fg=THEME["text_main"], bg=THEME["bg_main"], font=("맑은 고딕", 8)).pack(side="left", padx=(2, 4))
    tk.Entry(f_tac_b, textvariable=push_settings['tactics_b_diff'], width=3, justify='center', bg=THEME["bg_card"], fg=THEME["text_main"], bd=0, validate="key", validatecommand=vcmd).pack(side="left")
    tk.Label(f_tac_b, text="점↓", fg=THEME["text_main"], bg=THEME["bg_main"], font=("맑은 고딕", 8)).pack(side="left", padx=(2, 0))
    tk.Entry(f_tac_b, textvariable=push_settings['tactics_b_key'], width=4, justify='center', bg=THEME["bg_card"], fg=THEME["text_main"], bd=0).pack(side="right")
    tk.Label(f_tac_b, text="→ 전술", fg=THEME["text_main"], bg=THEME["bg_main"], font=("맑은 고딕", 8)).pack(side="right", padx=(0, 4))

    # 4줄: 조건 C (동점 시 원복, A/B 이후 1회)
    f_tac_c = tk.Frame(tactics_frame, bg=THEME["bg_main"])
    f_tac_c.pack(fill="x", pady=2)
    tk.Checkbutton(f_tac_c, variable=push_active['use_tactics_revert'], bg=THEME["bg_main"], selectcolor=THEME["bg_check"], activebackground=THEME["bg_main"], bd=0).pack(side="left")
    tk.Label(f_tac_c, text="C)", fg=THEME["accent"], bg=THEME["bg_main"], font=("Consolas", 8, "bold")).pack(side="left", padx=(0, 3))
    tk.Label(f_tac_c, text="동점 시 원복", fg=THEME["text_main"], bg=THEME["bg_main"], font=("맑은 고딕", 8)).pack(side="left")
    tk.Entry(f_tac_c, textvariable=push_settings['tactics_revert_key'], width=4, justify='center', bg=THEME["bg_card"], fg=THEME["text_main"], bd=0).pack(side="right")
    tk.Label(f_tac_c, text="→ 전술", fg=THEME["text_main"], bg=THEME["bg_main"], font=("맑은 고딕", 8)).pack(side="right", padx=(0, 4))

    tk.Label(tactics_frame, text="    (A/B 후 1회 · 우선순위: B > A · 동일 키 중복 방지)", fg=THEME["text_title"], bg=THEME["bg_main"], font=("맑은 고딕", 7), anchor="w").pack(fill="x", pady=(1, 2))

    tk.Frame(tactics_frame, height=1, bg=THEME["border"]).pack(fill="x", pady=4)

    # 5줄: 연장 키퍼 교체 + 무승부 체크박스
    f_gk = tk.Frame(tactics_frame, bg=THEME["bg_main"])
    f_gk.pack(fill="x", pady=(2, 0))
    tk.Checkbutton(f_gk, variable=push_active['use_gk_sub'], bg=THEME["bg_main"], selectcolor=THEME["bg_check"], activebackground=THEME["bg_main"], bd=0).pack(side="left")
    tk.Label(f_gk, text="연장 키퍼 교체", fg=THEME["text_main"], bg=THEME["bg_main"], font=("맑은 고딕", 9)).pack(side="left", padx=(0, 10))
    tk.Entry(f_gk, textvariable=push_settings['gk_sub_minute'], width=4, justify='center', bg=THEME["bg_card"], fg=THEME["text_main"], bd=0, validate="key", validatecommand=vcmd).pack(side="left")
    tk.Label(f_gk, text="분", fg=THEME["text_main"], bg=THEME["bg_main"], font=("맑은 고딕", 8)).pack(side="left", padx=(2, 12))
    chk_gk_draw = tk.Checkbutton(f_gk, variable=push_active['use_gk_sub_draw'], bg=THEME["bg_main"], selectcolor=THEME["bg_check"], activebackground=THEME["bg_main"], disabledforeground=THEME["gray"], bd=0)
    chk_gk_draw.pack(side="left")
    lbl_gk_draw = tk.Label(f_gk, text="무승부", fg=THEME["text_main"], bg=THEME["bg_main"], font=("맑은 고딕", 8))
    lbl_gk_draw.pack(side="left")

    def sync_gk_draw_state(*_args):
        enabled = bool(push_active['use_gk_sub'].get())
        chk_gk_draw.configure(state="normal" if enabled else "disabled")
        lbl_gk_draw.configure(fg=THEME["text_main"] if enabled else THEME["gray"])

    push_active['use_gk_sub'].trace_add('write', sync_gk_draw_state)

    off_frame = tk.LabelFrame(root, text=" AUTO SHUTDOWN ", font=("Consolas", 9, "bold"), fg=THEME["accent"], bg=THEME["bg_main"], bd=1, relief="ridge", padx=10, pady=10)
    btn_switch = tk.Button(off_frame, text="SYSTEM SHUTDOWN: OFF", font=("Consolas", 9, "bold"), bg=THEME["bg_main"], fg=THEME["text_title"], bd=0, cursor="hand2", command=lambda: toggle_auto_off(auto_exit_vars, btn_switch, THEME))
    btn_switch.pack(fill="x", pady=(0, 10), ipady=3)
    time_sel_frame = tk.Frame(off_frame, bg=THEME["bg_main"])
    time_sel_frame.pack(pady=3)
    tk.Spinbox(time_sel_frame, textvariable=auto_exit_vars['hour'], from_=0, to=23, format="%02.0f", wrap=True, width=3, buttonbackground=THEME["bg_main"], bg=THEME["bg_card"], fg=THEME["green"], bd=0, font=("Consolas", 12, "bold"), justify="center").pack(side="left", padx=2)
    tk.Label(time_sel_frame, text=":", fg=THEME["green"], bg=THEME["bg_main"], font=("Consolas", 12, "bold")).pack(side="left", padx=2)
    tk.Spinbox(time_sel_frame, textvariable=auto_exit_vars['min'], values=[f"{i:02d}" for i in range(0, 60, 5)], wrap=True, width=3, buttonbackground=THEME["bg_main"], bg=THEME["bg_card"], fg=THEME["green"], bd=0, font=("Consolas", 12, "bold"), justify="center").pack(side="left", padx=2)

    btn_toggle_push = tk.Button(root, text="▼ 알림 설정 열기", font=("맑은 고딕", 8), bg=THEME["bg_main"], fg=THEME["text_title"], bd=0)
    btn_toggle_tac = tk.Button(root, text="▼ 전술 설정 열기", font=("맑은 고딕", 8), bg=THEME["bg_main"], fg=THEME["text_title"], bd=0)
    btn_toggle_exit = tk.Button(root, text="▼ 자동 종료 설정 열기", font=("맑은 고딕", 8), bg=THEME["bg_main"], fg=THEME["text_title"], bd=0)
    
    btn_toggle_exit.configure(command=lambda: toggle_frame(off_frame, btn_toggle_exit, "▼ 자동 종료 설정 열기", "▲ 자동 종료 설정 닫기", root))
    btn_toggle_tac.configure(command=lambda: toggle_frame(tactics_frame, btn_toggle_tac, "▼ 전술 설정 열기", "▲ 전술 설정 닫기", root, before_widget=btn_toggle_exit))
    btn_toggle_push.configure(command=lambda: toggle_frame(noti_frame, btn_toggle_push, "▼ 알림 설정 열기", "▲ 알림 설정 닫기", root, before_widget=btn_toggle_tac))

    btn_toggle_push.pack(fill="x", padx=15, pady=2)
    btn_toggle_tac.pack(fill="x", padx=15, pady=2)
    btn_toggle_exit.pack(fill="x", padx=15, pady=(2, 10))

    load_config(push_settings, push_active)
    sync_gk_draw_state()
    update_geometry(root)
    root.resizable(False, False)
    root.protocol("WM_DELETE_WINDOW", lambda: [save_config(push_settings, push_active), root.destroy()])

    Thread(target=logic.macro_logic, args=(labels, status_var, auto_exit_vars, push_settings, push_active), daemon=True).start()
    Thread(target=f2.f2_timer, args=(push_active,), daemon=True).start()

    root.mainloop()

if __name__ == "__main__":
    start_ui()