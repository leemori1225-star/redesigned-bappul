import base64
import io
import threading
import time
from datetime import datetime
from queue import Empty, Queue

import requests

import fco_mcr_config as config

_send_queue = Queue()
_worker_started = False
_poller_started = False
_worker_lock = threading.Lock()
_last_heartbeat_ts = 0.0
_status_var_ref = None
_BACKOFF_STEPS = (5.0, 15.0, 30.0)


def _is_enabled():
    return bool(config.API_ENABLED and config.API_BASE_URL and config.API_KEY)


def _is_remote_enabled():
    return bool(_is_enabled() and config.REMOTE_ENABLED)


def _headers():
    return {
        "Content-Type": "application/json",
        "X-API-Key": config.API_KEY,
    }


def _start_worker():
    global _worker_started
    with _worker_lock:
        if _worker_started:
            return
        _worker_started = True
        threading.Thread(target=_worker_loop, daemon=True).start()


def _start_poller():
    global _poller_started
    with _worker_lock:
        if _poller_started:
            return
        _poller_started = True
        threading.Thread(target=_poll_worker_loop, daemon=True).start()


def _worker_loop():
    session = requests.Session()
    fail_count = 0
    next_retry_at = 0.0
    last_error_logged = None

    while True:
        try:
            method, path, payload = _send_queue.get(timeout=1.0)
        except Empty:
            continue

        now = time.time()
        if now < next_retry_at:
            # Drop stale heartbeat while backing off; keep finished match records
            if path == "/api/matches" and _send_queue.qsize() < 100:
                _send_queue.put((method, path, payload))
                time.sleep(1.0)
            continue

        try:
            url = f"{config.API_BASE_URL.rstrip('/')}{path}"
            if method == "POST":
                res = session.post(url, json=payload, headers=_headers(), timeout=5)
                if res.status_code >= 400:
                    msg = f"{path} failed ({res.status_code}): {res.text[:160]}"
                    if msg != last_error_logged:
                        print(f"[{datetime.now().strftime('%H:%M:%S')}] [API] {msg}")
                        last_error_logged = msg
                else:
                    fail_count = 0
                    next_retry_at = 0.0
                    last_error_logged = None
        except Exception as e:
            backoff = _BACKOFF_STEPS[min(fail_count, len(_BACKOFF_STEPS) - 1)]
            fail_count += 1
            next_retry_at = time.time() + backoff
            err_key = type(e).__name__
            if err_key != last_error_logged:
                print(f"[{datetime.now().strftime('%H:%M:%S')}] [API] 서버 연결 대기 ({int(backoff)}초 후 재시도): {e}")
                last_error_logged = err_key
            if path == "/api/matches" and _send_queue.qsize() < 100:
                _send_queue.put((method, path, payload))


def _enqueue_post(path, payload):
    if not _is_enabled():
        return
    _start_worker()
    if _send_queue.qsize() < 100:
        _send_queue.put(("POST", path, payload))


def report_match_result(
    result_char,
    my_score,
    opp_score,
    tier=None,
    point_after=None,
    rank_after=None,
    promotion_points_left=None,
    earned_fc=0,
    is_pk=False,
    pk_my_score=None,
    pk_opp_score=None,
    opponent_nickname=None,
    my_scorers=None,
    opp_scorers=None,
):
    """Queue a finished match result to POST /api/matches."""
    result_map = {"W": "W", "D": "D", "L": "L"}
    res_code = result_map.get(str(result_char).strip().upper()[:1], "D")
    payload = {
        "nickname": config.NICKNAME,
        "opponentNickname": opponent_nickname,
        "result": res_code,
        "myScore": int(my_score),
        "oppScore": int(opp_score),
        "pk": bool(is_pk),
        "pkMyScore": int(pk_my_score) if pk_my_score is not None else None,
        "pkOppScore": int(pk_opp_score) if pk_opp_score is not None else None,
        "tier": tier,
        "pointAfter": point_after,
        "rankAfter": rank_after,
        "promotionPointsLeft": int(promotion_points_left) if promotion_points_left is not None else None,
        "earnedFc": int(earned_fc),
        "playedAt": datetime.now().isoformat(timespec="seconds"),
        "myScorers": my_scorers or [],
        "oppScorers": opp_scorers or [],
    }
    _enqueue_post("/api/matches", payload)


def report_live_status(
    running=None,
    status_text=None,
    current_tier=None,
    current_point=None,
    current_rank=None,
    promotion_points_left=None,
    clear_rank_and_point=False,
    clear_rank=False,
    opp_nickname=None,
    opp_point=None,
    live_my_score=None,
    live_opp_score=None,
    match_time_text=None,
    live_my_scorers=None,
    clear_live_match=False,
    force=False,
):
    """Send live dashboard snapshot/heartbeat to POST /api/live/status."""
    global _last_heartbeat_ts
    if not _is_enabled():
        return
    now = time.time()
    if not force and (now - _last_heartbeat_ts) < 10.0:
        return
    _last_heartbeat_ts = now

    payload = {"nickname": config.NICKNAME}
    if running is not None:
        payload["running"] = bool(running)
    if status_text is not None:
        payload["statusText"] = str(status_text)
    if current_tier:
        payload["currentTier"] = str(current_tier)
    if current_point is not None:
        payload["currentPoint"] = int(current_point)
    if current_rank is not None:
        payload["currentRank"] = int(current_rank)
    if promotion_points_left is not None:
        payload["promotionPointsLeft"] = int(promotion_points_left)
    if clear_rank_and_point:
        payload["clearRankAndPoint"] = True
    if clear_rank:
        payload["clearRank"] = True
    if clear_live_match:
        payload["clearLiveMatch"] = True
    if opp_nickname is not None:
        payload["oppNickname"] = opp_nickname
    if opp_point is not None:
        payload["oppPoint"] = int(opp_point)
    if live_my_score is not None:
        payload["liveMyScore"] = int(live_my_score)
    if live_opp_score is not None:
        payload["liveOppScore"] = int(live_opp_score)
    if match_time_text is not None:
        payload["matchTimeText"] = match_time_text
    if live_my_scorers is not None:
        payload["liveMyScorers"] = list(live_my_scorers)

    _enqueue_post("/api/live/status", payload)


def capture_screenshot_base64():
    """Capture current screen resized for lightweight upload."""
    import pyautogui

    img = pyautogui.screenshot()
    img.thumbnail((1280, 720))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=68)
    b64 = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{b64}"


def _set_status(text):
    try:
        if _status_var_ref is not None:
            _status_var_ref.set(text)
    except Exception:
        pass


def _poll_worker_loop():
    session = requests.Session()
    fail_count = 0

    while True:
        if not _is_remote_enabled():
            time.sleep(5.0)
            continue

        wait_sec = _BACKOFF_STEPS[0]
        try:
            base = config.API_BASE_URL.rstrip("/")
            res = session.get(
                f"{base}/api/commands/pending",
                params={"nickname": config.NICKNAME},
                headers=_headers(),
                timeout=4,
            )
            if res.status_code == 200:
                fail_count = 0
                commands = res.json() or []
                for cmd in commands:
                    cmd_id = cmd.get("id")
                    cmd_type = (cmd.get("commandType") or "").upper()
                    ack_payload = {"status": "ACKED", "resultMessage": f"{cmd_type} 처리 완료"}

                    if cmd_type == "START":
                        config.state.is_active = True
                        config.state.stop_after_match = False
                        config.state.last_update_time = time.time()
                        config.state.stuck_alert_sent = False
                        _set_status("● 원격 시작")
                    elif cmd_type == "STOP":
                        config.state.is_active = False
                        config.state.stop_after_match = False
                        _set_status("○ 원격 정지")
                    elif cmd_type == "STOP_AFTER_MATCH":
                        config.state.stop_after_match = True
                        _set_status("● 경기 후 종료 예약")
                    elif cmd_type == "SCREENSHOT":
                        try:
                            ack_payload["screenshotBase64"] = capture_screenshot_base64()
                        except Exception as shot_err:
                            ack_payload["status"] = "FAILED"
                            ack_payload["resultMessage"] = str(shot_err)
                    else:
                        ack_payload["status"] = "FAILED"
                        ack_payload["resultMessage"] = f"지원하지 않는 명령: {cmd_type}"

                    session.post(
                        f"{base}/api/commands/{cmd_id}/ack",
                        json=ack_payload,
                        headers=_headers(),
                        timeout=8,
                    )
            else:
                wait_sec = _BACKOFF_STEPS[min(fail_count, len(_BACKOFF_STEPS) - 1)]
                fail_count += 1
        except Exception:
            wait_sec = _BACKOFF_STEPS[min(fail_count, len(_BACKOFF_STEPS) - 1)]
            fail_count += 1

        time.sleep(wait_sec)


def poll_remote_commands(status_var):
    """Ensure non-blocking background remote command poller thread is running."""
    global _status_var_ref
    _status_var_ref = status_var
    if not _is_remote_enabled():
        return
    _start_poller()
