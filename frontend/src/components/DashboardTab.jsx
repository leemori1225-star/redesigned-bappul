import { useState } from 'react';
import { formatDateDot, formatNumber, formatShortTime } from '../api';
import RemoteControlBar from './RemoteControlBar';

const RESULT_LABEL = { W: '승', D: '무', L: '패' };

function formatDeltaPill(val, { kind = 'point', suffix = '' } = {}) {
  if (val === null || val === undefined) {
    return <span className="delta-pill zero">-</span>;
  }
  if (val > 0) {
    const label = kind === 'rank' ? `↑${val}${suffix}` : `+${val}${suffix}`;
    return <span className="delta-pill pos">{label}</span>;
  }
  if (val < 0) {
    const label = kind === 'rank' ? `↓${Math.abs(val)}${suffix}` : `${val}${suffix}`;
    return <span className="delta-pill neg">{label}</span>;
  }
  return <span className="delta-pill zero">{`0${suffix}`}</span>;
}

function getMedalClass(rank) {
  if (rank === 1) return 'm1';
  if (rank === 2) return 'm2';
  if (rank === 3) return 'm3';
  return 'mn';
}

function TopScorersCard({ title, subtitle, scorers = [] }) {
  const maxRatio = scorers.reduce((max, s) => Math.max(max, s.ratio || 0), 0) || 1;
  return (
    <section className="card highlight-green" style={{ flex: 1 }}>
      <div>
        <div className="card-title">{title}</div>
        <div className="card-subtitle">{subtitle}</div>
      </div>
      <div className="table-wrap">
        <table className="scorer-rank-table">
          <thead>
            <tr>
              <th>순위</th>
              <th className="left">선수명</th>
              <th>득점</th>
              <th className="left">득점 비율</th>
            </tr>
          </thead>
          <tbody>
            {scorers.length > 0 ? (
              scorers.map((s) => {
                const widthPct = Math.max(6, Math.min(100, ((s.ratio || 0) / maxRatio) * 100));
                return (
                  <tr key={s.playerName}>
                    <td>
                      <span className={`medal sm ${getMedalClass(s.rank)}`}>{s.rank}</span>
                    </td>
                    <td className="left player-name-cell">{s.playerName}</td>
                    <td className="goals-cell">{s.goals}</td>
                    <td className="bar-cell">
                      <div className="scorer-bar-wrap">
                        <div className="scorer-bar-track">
                          <div className="scorer-bar-fill" style={{ width: `${widthPct}%` }} />
                        </div>
                        <span className="scorer-bar-pct">{(s.ratio ?? 0).toFixed(1)}%</span>
                      </div>
                    </td>
                  </tr>
                );
              })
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
  );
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

  const latestMatch = recent10Matches[0] || null;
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
                  <div className="card-subtitle">측정안함</div>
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
              {isNonChampTier ? (
                <div className="sub">비챔피언스 기준</div>
              ) : (
                <div className="mini-delta-wrap">
                  {formatDeltaPill(latestMatch?.pointDelta, { kind: 'point', suffix: '점' })}
                </div>
              )}
            </div>
            <div className="mini-card">
              <div className="label">현재 등수</div>
              <div className="value">{isNonChampTier ? '-' : (today?.currentRank ?? '-')}</div>
              {isNonChampTier ? (
                <div className="sub">비챔피언스 기준</div>
              ) : (
                <div className="mini-delta-wrap">
                  {formatDeltaPill(latestMatch?.rankDelta, { kind: 'rank', suffix: '등' })}
                </div>
              )}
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

      {/* Bottom Section: Top Scorers + Recent 10 Matches (Card List) */}
      <div className="grid-bottom">
        <div className="stack-col">
          <TopScorersCard
            title="최근 5경기 팀 득점 TOP 5"
            subtitle="최근 5경기 · 인식된 내 팀 득점 기준"
            scorers={recent5TopScorers}
          />
          <TopScorersCard
            title="오늘 하루 팀 득점 TOP 5"
            subtitle={`${formatDateDot(data.lastUpdated)} · 인식된 내 팀 득점`}
            scorers={todayTopScorers}
          />
        </div>

        <section className="card highlight-green">
          <div className="card-title">
            <span className="accent-bar" />
            최근 10경기 상세
          </div>
          <div className="match-card-list">
            {recent10Matches.length > 0 ? (
              recent10Matches.map((m) => (
                <article key={m.id} className="match-card">
                  <div className="match-card-top">
                    <div className="match-card-meta">
                      <span className="match-time">{formatShortTime(m.playedAt)}</span>
                      <span className="match-opp">{m.opponentNickname || '-'}</span>
                    </div>
                    <div className="match-card-badges">
                      <span className={`res-chip ${m.result}`}>{RESULT_LABEL[m.result]}</span>
                      {formatDeltaPill(m.pointDelta, { kind: 'point' })}
                      {formatDeltaPill(m.rankDelta, { kind: 'rank', suffix: '등' })}
                    </div>
                  </div>
                  <div className="match-card-bottom">
                    <div className="match-scorers-area">
                      <span className="match-scorers-label">득점</span>
                      <div className="match-scorer-chips">
                        {m.myScorers?.length > 0 ? (
                          m.myScorers.map((s, idx) => (
                            <span key={`${m.id}-g-${idx}`} className="scorer-chip">
                              <span className="scorer-chip-name">{s.playerName}</span>
                              {s.minute && <span className="scorer-chip-min">{s.minute}</span>}
                            </span>
                          ))
                        ) : (
                          <span className="scorer-chip empty">득점 없음</span>
                        )}
                      </div>
                    </div>
                    <div className="match-score-box">
                      <div className="match-score-main">
                        {m.myScore} : {m.oppScore}
                      </div>
                      {m.pk && m.pkMyScore !== null && (
                        <div className="match-score-pk">PK {m.pkMyScore}:{m.pkOppScore}</div>
                      )}
                    </div>
                  </div>
                </article>
              ))
            ) : (
              <div className="empty-state">최근 경기 상세 기록이 없습니다.</div>
            )}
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
