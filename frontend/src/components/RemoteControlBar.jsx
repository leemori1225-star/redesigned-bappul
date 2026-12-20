import { useState } from 'react';
import { api, formatKoreanDateTime } from '../api';

export default function RemoteControlBar({ nickname, hasScreenshot, liveScreenshotAt }) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState(null);
  const [showShot, setShowShot] = useState(false);
  const [shotLoading, setShotLoading] = useState(false);
  const [shotData, setShotData] = useState(null);
  const [shotAt, setShotAt] = useState(null);

  async function openScreenshot() {
    setShowShot(true);
    setShotLoading(true);
    setMessage(null);
    try {
      const res = await api.getScreenshot(nickname);
      setShotData(res?.imageData || null);
      setShotAt(res?.capturedAt || liveScreenshotAt || null);
    } catch (e) {
      setMessage({ type: 'error', text: e.message });
      setShowShot(false);
    } finally {
      setShotLoading(false);
    }
  }

  async function trigger(commandType, label) {
    setBusy(true);
    setMessage(null);
    try {
      await api.sendCommand(nickname, commandType);
      setMessage({ type: 'ok', text: `'${label}' 명령을 전송했습니다. 매크로가 수신하면 실행됩니다.` });
    } catch (e) {
      setMessage({ type: 'error', text: e.message });
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <section className="card highlight-green">
        <div className="card-header">
          <div className="card-title">
            <span className="accent-bar blue" />
            웹 원격
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            {hasScreenshot && (
              <button type="button" className="btn-tiny" onClick={openScreenshot}>
                최근 스크린샷 보기
              </button>
            )}
            <span className="card-subtitle">{nickname}</span>
          </div>
        </div>
        <div className="remote-grid">
          <button
            type="button"
            className="remote-btn"
            disabled={busy}
            onClick={() => trigger('START', '시작')}
          >
            시작
          </button>
          <button
            type="button"
            className="remote-btn"
            disabled={busy}
            onClick={() => trigger('STOP', '정지')}
          >
            정지
          </button>
          <button
            type="button"
            className="remote-btn"
            disabled={busy}
            onClick={() => trigger('STOP_AFTER_MATCH', '경기 후 종료')}
          >
            경기 후 종료
          </button>
          <button
            type="button"
            className="remote-btn"
            disabled={busy}
            onClick={() => trigger('SCREENSHOT', '스크린샷')}
          >
            스크린샷
          </button>
        </div>
        {message && (
          <div className={`toast ${message.type === 'error' ? 'error' : ''}`}>
            {message.text}
          </div>
        )}
      </section>

      {showShot && (
        <div className="modal-backdrop" onClick={() => setShowShot(false)}>
          <div className="modal wide" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <strong>{nickname} 최근 스크린샷</strong>
              <button type="button" className="modal-close" onClick={() => setShowShot(false)}>
                닫기
              </button>
            </div>
            {shotLoading ? (
              <div className="empty-state">스크린샷을 불러오는 중입니다...</div>
            ) : shotData ? (
              <>
                <img
                  className="screenshot-img"
                  src={
                    shotData.startsWith('data:')
                      ? shotData
                      : `data:image/png;base64,${shotData}`
                  }
                  alt="매크로 스크린샷"
                />
                <span className="card-subtitle">촬영 시각: {formatKoreanDateTime(shotAt)}</span>
              </>
            ) : (
              <div className="empty-state">저장된 스크린샷이 없습니다.</div>
            )}
          </div>
        </div>
      )}
    </>
  );
}
