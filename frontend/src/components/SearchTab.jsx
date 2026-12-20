import { useState } from 'react';
import { api, formatKoreanDateTime, formatNumber, todayIsoDate } from '../api';
import RemoteControlBar from './RemoteControlBar';

const RESULT_LABEL = { W: '승', D: '무', L: '패' };

export default function SearchTab({ currentNickname, hasScreenshot, liveScreenshotAt }) {
  const [queryNick, setQueryNick] = useState('');
  const [startDate, setStartDate] = useState(todayIsoDate());
  const [endDate, setEndDate] = useState(todayIsoDate());
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function runSearch(mode) {
    setLoading(true);
    setError('');
    try {
      const nick = mode === 'period' ? (queryNick.trim() || '') : queryNick.trim();
      const s = mode === 'nickname' ? '2020-01-01' : startDate;
      const e = mode === 'nickname' ? todayIsoDate() : endDate;
      const data = await api.searchMatches(nick, s, e);
      setResult(data);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <>
      <section className="card">
        <div className="card-title">
          <span className="accent-bar" />
          전적 검색
        </div>

        <form
          className="search-row"
          onSubmit={(e) => {
            e.preventDefault();
            runSearch('nickname');
          }}
        >
          <input
            type="text"
            className="text-input"
            placeholder="닉네임 입력"
            value={queryNick}
            onChange={(e) => setQueryNick(e.target.value)}
          />
          <button type="submit" className="btn-sage" disabled={loading}>
            검색
          </button>
        </form>

        <div className="search-dates-row">
          <div className="field">
            <label htmlFor="start-date">시작일</label>
            <input
              id="start-date"
              type="date"
              className="date-input"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="end-date">종료일</label>
            <input
              id="end-date"
              type="date"
              className="date-input"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
            />
          </div>
          <button
            type="button"
            className="btn-sage"
            disabled={loading}
            onClick={() => runSearch('period')}
          >
            기간 조회
          </button>
        </div>

        {error && <div className="error-box">{error}</div>}
      </section>

      {result && (
        <section className="card">
          <div className="card-header">
            <div className="card-title">
              <span className="accent-bar green" />
              조회 결과 ({result.queryNickname || '전체'} · {result.startDate} ~ {result.endDate})
            </div>
            <span className="card-subtitle">총 {result.summary.total}경기</span>
          </div>

          <div className="grid-5">
            <div className="mini-card">
              <div className="label">총 경기</div>
              <div className="value">{result.summary.total}</div>
              <div className="sub">승률 {result.summary.winRate.toFixed(1)}%</div>
            </div>
            <div className="mini-card">
              <div className="label">승</div>
              <div className="value" style={{ color: 'var(--win-text)' }}>{result.summary.wins}</div>
            </div>
            <div className="mini-card">
              <div className="label">무</div>
              <div className="value">{result.summary.draws}</div>
            </div>
            <div className="mini-card">
              <div className="label">패</div>
              <div className="value" style={{ color: 'var(--loss-text)' }}>{result.summary.losses}</div>
            </div>
            <div className="mini-card">
              <div className="label">획득 FC</div>
              <div className="value" style={{ color: 'var(--gold)' }}>{formatNumber(result.summary.earnedFc)}</div>
            </div>
          </div>

          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>일시</th>
                  <th>유저</th>
                  <th>상대</th>
                  <th>결과</th>
                  <th>스코어</th>
                  <th>티어</th>
                  <th>점수</th>
                  <th>FC</th>
                </tr>
              </thead>
              <tbody>
                {result.matches.length > 0 ? (
                  result.matches.map((m) => (
                    <tr key={m.id}>
                      <td>{formatKoreanDateTime(m.playedAt)}</td>
                      <td>{m.nickname}</td>
                      <td>{m.opponentNickname || '-'}</td>
                      <td>
                        <span className={`res-chip ${m.result}`}>{RESULT_LABEL[m.result]}</span>
                      </td>
                      <td>
                        <strong>{m.myScore} : {m.oppScore}</strong>
                      </td>
                      <td>{m.tier || '-'}</td>
                      <td>{m.pointAfter !== null && m.pointAfter !== undefined ? formatNumber(m.pointAfter) : '-'}</td>
                      <td>{m.earnedFc}</td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan={8} className="empty-state">조건에 맞는 전적이 없습니다.</td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <RemoteControlBar
        nickname={currentNickname}
        hasScreenshot={hasScreenshot}
        liveScreenshotAt={liveScreenshotAt}
      />
    </>
  );
}
