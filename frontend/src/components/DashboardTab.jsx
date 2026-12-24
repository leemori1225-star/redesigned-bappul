import { useState } from 'react';
import { formatDateDot, formatNumber, formatShortTime } from '../api';
import RemoteControlBar from './RemoteControlBar';

const RESULT_LABEL = { W: '승', D: '무', L: '패' };

function formatDelta(val, unit = '') {
  if (val === null || val === undefined) return <span className="delta-zero">-</span>;
  if (val > 0) return <span className="delta-pos">+{val}{unit}</span>;
  if (val < 0) return <span className="delta-neg">{val}{unit}</span>;
  return <span className="delta-zero">0{unit}</span>;
}

export default function DashboardTab({ data }) {
  const [showAwards, setShowAwards] = useState(false);

  if (!data) {
    return <div className="card empty-state">대시보드 데이터를 불러오는 중입니다...</div>;
  }

  const {
    nickname,
    awardWinners = [],
    live,
    today,
    todayHigh,
    todayLow,
    recent20,
    recent5TopScorers = [],
    todayTopScorers = [],
    recent10Matches = [],
  } = data;

  const r20Slots = Array.from({ length: 20 }, (_, i) => recent20?.results?.[i] || null);
  const isNonChampTier = Boolean(today?.currentTier) && !today.currentTier.includes('챔피언스');
  const hasPromoPoints =
    isNonChampTier &&
    today?.promotionPointsLeft !== null &&
    today?.promotionPointsLeft !== undefined;

  return (
    <>
      <div className="award-banner">
        <button
          type="button"
          className="award-toggle"
          onClick={() => setShowAwards((v) => !v)}
        >
          <span>{showAwards ? '▾' : '▸'}</span>
          <span>오늘의 수상자</span>
        </button>
        <span className="card-subtitle">오늘 50경기 이상</span>
        {awardWinners.length > 0 &&
          awardWinners.slice(0, 3).map((w) => (
            <span key={w.nickname} className="award-chip">
              {w.nickname} ({w.matchCount}판)
            </span>
          ))}
        {showAwards && awardWinners.length === 0 && (
          <span className="card-subtitle">· 아직 50경기 이상 달성한 유저가 없습니다.</span>
        )}
      </div>

      {/* Top Row: Live Match + Today Record */}
      <div className="grid-2">
        <section className="card">
          <div className="card-header">
            <div className="card-title">
              <span className="accent-bar" />
              실시간 경기
            </div>
            <span className="card-subtitle">{live?.statusText || '대기 중'}</span>
          </div>

          <div className="live-box">
            <div className="live-badge">
              <span className={live?.online ? 'dot-online' : 'dot-offline'} />
              <span>LIVE</span>
            </div>

            <div className="live-scoreboard">
              <div className="team-name">{nickname}</div>
              <div className="score-pill my">
                {live?.liveMyScore !== null && live?.liveMyScore !== undefined ? live.liveMyScore : '-'}
              </div>
              <div className="score-pill opp">
                {live?.liveOppScore !== null && live?.liveOppScore !== undefined ? live.liveOppScore : '-'}
              </div>
              <div className="team-name opp">{live?.oppNickname || '상대 대기'}</div>
              <div className="match-clock">{live?.matchTimeText || '시간 OCR 대기'}</div>
            </div>

            <div className="scorers-grid">
              <div>
                <div className="scorer-col-title my">내 팀 득점</div>
                {live?.myScorers?.length > 0 ? (
                  live.myScorers.map((s, idx) => (
                    <div className="scorer-row" key={`my-${idx}`}>
                      <span>⚽</span>
                      <span className="scorer-min">{s.minute || '-'}</span>
                      <span>{s.playerName}</span>
                    </div>
                  ))
                ) : (
                  <div className="card-subtitle">기록 없음</div>
                )}
              </div>
              <div>
                <div className="scorer-col-title opp">상대 팀 득점</div>
                {live?.oppScorers?.length > 0 ? (
                  live.oppScorers.map((s, idx) => (
                    <div className="scorer-row" key={`opp-${idx}`}>
                      <span>⚽</span>
                      <span className="scorer-min">{s.minute || '-'}</span>
                      <span>{s.playerName}</span>
                    </div>
                  ))
                ) : (
                  <div className="card-subtitle">기록 없음</div>
                )}
              </div>
            </div>
          </div>
        </section>

        <section className="card">
          <div className="card-header">
            <div className="card-title">
              <span className="accent-bar" />
              오늘 전적
            </div>
          </div>

          <div className="card" style={{ background: 'var(--bg-card-inner)', padding: 14 }}>
            <div className="card-subtitle">오늘 경기 총 수</div>
            <div className="today-total-row">
              <span className="big-num">{today?.total ?? 0}</span>
              <span className="winrate-label">승률 {(today?.winRate ?? 0).toFixed(1)}%</span>
            </div>
            <div className="wdl-pills">
              <div className="wdl-pill win">승 <span>{today?.wins ?? 0}</span></div>
              <div className="wdl-pill draw">무 <span>{today?.draws ?? 0}</span></div>
              <div className="wdl-pill loss">패 <span>{today?.losses ?? 0}</span></div>
            </div>
          </div>

          <div className="mini-stats-3">
            <div className="mini-card">
              <div className="label">현재 티어</div>
              <div className="value tier">{today?.currentTier || '-'}</div>
              <div className="sub gold">FC {formatNumber(today?.earnedFc ?? 0)}</div>
            </div>
            <div className="mini-card">
              <div className="label">{hasPromoPoints ? '승격까지' : '현재 점수'}</div>
              <div className="value">
                {isNonChampTier
                  ? (hasPromoPoints ? `${formatNumber(today.promotionPointsLeft)}점` : '-')
                  : (today?.currentPoint ?? '-')}
              </div>
              <div className="sub">{isNonChampTier ? '비챔피언스 기준' : '실시간 기준'}</div>
            </div>
            <div className="mini-card">
              <div className="label">현재 등수</div>
              <div className="value">{isNonChampTier ? '-' : (today?.currentRank ?? '-')}</div>
              <div className="sub">{isNonChampTier ? '비챔피언스 기준' : '실시간 기준'}</div>
            </div>
          </div>
        </section>
      </div>

      {/* Middle Row: Today High & Low */}
      <div className="grid-2-equal">
        <section className="card highlight-green">
          <div className="card-title">
            <span className="accent-bar green" />
            오늘 최고
          </div>
          <div className="extremes-grid">
            <div className="ext-item">
              <div className="label">최고 티어</div>
              <div className="val green">{todayHigh?.tier || '-'}</div>
            </div>
            <div className="ext-item">
              <div className="label">최고 점수</div>
              <div className="val green">
                {todayHigh?.point !== null && todayHigh?.point !== undefined
                  ? `${formatNumber(todayHigh.point)}점`
                  : '-'}
              </div>
            </div>
            <div className="ext-item">
              <div className="label">최고 등수</div>
              <div className="val green">
                {todayHigh?.rank ? `${formatNumber(todayHigh.rank)}등` : '-'}
              </div>
            </div>
            <div className="ext-item">
              <div className="label">최대 연승</div>
              <div className="val green">
                {todayHigh?.maxStreak > 0 ? `${todayHigh.maxStreak}연승` : '-'}
              </div>
            </div>
          </div>
        </section>

        <section className="card highlight-green">
          <div className="card-title">
            <span className="accent-bar blue" />
            오늘 최저
          </div>
          <div className="extremes-grid">
            <div className="ext-item">
              <div className="label">최저 등급</div>
              <div className="val blue">{todayLow?.tier || '-'}</div>
            </div>
            <div className="ext-item">
              <div className="label">최저 점수</div>
              <div className="val blue">
                {todayLow?.point !== null && todayLow?.point !== undefined
                  ? `${formatNumber(todayLow.point)}점`
                  : '-'}
              </div>
            </div>
            <div className="ext-item">
              <div className="label">최저 등수</div>
              <div className="val blue">
                {todayLow?.rank ? `${formatNumber(todayLow.rank)}등` : '-'}
              </div>
            </div>
            <div className="ext-item">
              <div className="label">최대 연패</div>
              <div className="val red">
                {todayLow?.maxStreak > 0 ? `${todayLow.maxStreak}연패` : '-'}
              </div>
            </div>
          </div>
        </section>
      </div>

      {/* Recent 20 Strip */}
      <section className="card">
        <div className="card-header">
          <div className="card-title">최근 20판 흐름</div>
          <div className="r20-summary">
            {recent20?.streakLabel || '-'} · 최근20판 {recent20?.wins ?? 0}승 {recent20?.draws ?? 0}무 {recent20?.losses ?? 0}패 · 전체 최근 경기 순서
          </div>
        </div>
        <div className="r20-strip">
          {r20Slots.map((res, idx) => (
            <div key={idx} className={`r20-badge ${res || 'empty'}`}>
              {res ? RESULT_LABEL[res] : '-'}
            </div>
          ))}
        </div>
      </section>

      {/* Bottom Section: Top Scorers + Recent 10 Matches */}
      <div className="grid-bottom">
        <div className="stack-col">
          <section className="card highlight-green" style={{ flex: 1 }}>
            <div>
              <div className="card-title">최근 5경기 팀 득점 TOP 5</div>
              <div className="card-subtitle">최근 5경기 · 인식된 내 팀 득점 기준</div>
            </div>
            <div className="table-wrap">
              <table className="data-table compact">
                <thead>
                  <tr>
                    <th>순위</th>
                    <th className="left">선수명</th>
                    <th>득점</th>
                    <th>득점 비율</th>
                  </tr>
                </thead>
                <tbody>
                  {recent5TopScorers.length > 0 ? (
                    recent5TopScorers.map((s) => (
                      <tr key={s.playerName}>
                        <td>{s.rank}</td>
                        <td className="left">{s.playerName}</td>
                        <td>{s.goals}</td>
                        <td>{s.ratio.toFixed(1)}%</td>
                      </tr>
                    ))
                  ) : (
                    <tr>
                      <td colSpan={4} className="empty-state">
                        인식된 내 팀 득점 기록이 없습니다.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>

          <section className="card highlight-green" style={{ flex: 1 }}>
            <div>
              <div className="card-title">오늘 하루 팀 득점 TOP 5</div>
              <div className="card-subtitle">{formatDateDot(data.lastUpdated)} · 인식된 내 팀 득점</div>
            </div>
            <div className="table-wrap">
              <table className="data-table compact">
                <thead>
                  <tr>
                    <th>순위</th>
                    <th className="left">선수명</th>
                    <th>득점</th>
                    <th>득점 비율</th>
                  </tr>
                </thead>
                <tbody>
                  {todayTopScorers.length > 0 ? (
                    todayTopScorers.map((s) => (
                      <tr key={s.playerName}>
                        <td>{s.rank}</td>
                        <td className="left">{s.playerName}</td>
                        <td>{s.goals}</td>
                        <td>{s.ratio.toFixed(1)}%</td>
                      </tr>
                    ))
                  ) : (
                    <tr>
                      <td colSpan={4} className="empty-state">
                        인식된 내 팀 득점 기록이 없습니다.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>
        </div>

        <section className="card highlight-green">
          <div className="card-title">
            <span className="accent-bar" />
            최근 10경기 상세
          </div>
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>시간</th>
                  <th>상대</th>
                  <th>결과</th>
                  <th>점수변동</th>
                  <th>순위변동</th>
                  <th>스코어 (나 : 상대)</th>
                  <th className="left">우리 팀 득점</th>
                </tr>
              </thead>
              <tbody>
                {recent10Matches.length > 0 ? (
                  recent10Matches.map((m) => (
                    <tr key={m.id}>
                      <td>{formatShortTime(m.playedAt)}</td>
                      <td>{m.opponentNickname || '-'}</td>
                      <td>
                        <span className={`res-chip ${m.result}`}>{RESULT_LABEL[m.result]}</span>
                      </td>
                      <td>{formatDelta(m.pointDelta)}</td>
                      <td>{formatDelta(m.rankDelta)}</td>
                      <td>
                        <strong>{m.myScore} : {m.oppScore}</strong>
                        {m.pk && m.pkMyScore !== null && (
                          <span className="card-subtitle"> (PK {m.pkMyScore}:{m.pkOppScore})</span>
                        )}
                      </td>
                      <td className="left">
                        {m.myScorers?.length > 0
                          ? m.myScorers.map((s) => `${s.minute ? `${s.minute} ` : ''}${s.playerName}`).join(', ')
                          : '-'}
                      </td>
                    </tr>
                  ))
                ) : (
                  <tr>
                    <td colSpan={7} className="empty-state">
                      최근 경기 상세 기록이 없습니다.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>
      </div>

      {/* Web Remote Control */}
      <RemoteControlBar
        nickname={nickname}
        hasScreenshot={live?.hasScreenshot}
        liveScreenshotAt={live?.lastScreenshotAt}
      />
    </>
  );
}
