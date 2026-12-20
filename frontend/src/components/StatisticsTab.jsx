import { formatNumber } from '../api';

function MedalBadge({ rank }) {
  if (rank === 1) return <span className="medal m1">1</span>;
  if (rank === 2) return <span className="medal m2">2</span>;
  if (rank === 3) return <span className="medal m3">3</span>;
  return <span className="medal mn">{rank}</span>;
}

export default function StatisticsTab({ data, onInspectNickname }) {
  if (!data) {
    return <div className="card empty-state">통계 데이터를 불러오는 중입니다...</div>;
  }

  const {
    weeklySummary,
    todayRankings = [],
    weeklyTop10 = [],
    last14Days,
    last7Days,
    dailyRows = [],
  } = data;

  return (
    <>
      {/* Weekly Record Summary (5 cards) */}
      <section className="card">
        <div className="card-title">
          <span className="accent-bar" />
          주간 전적
        </div>
        <div className="grid-5">
          <div className="mini-card">
            <div className="label">주간 경기 총수</div>
            <div className="value">{weeklySummary?.total ?? 0}</div>
            <div className="sub">승률 {(weeklySummary?.winRate ?? 0).toFixed(1)}%</div>
          </div>
          <div className="mini-card">
            <div className="label">승</div>
            <div className="value">{weeklySummary?.wins ?? 0}</div>
            <div className="sub">주간 승리</div>
          </div>
          <div className="mini-card">
            <div className="label">무</div>
            <div className="value">{weeklySummary?.draws ?? 0}</div>
            <div className="sub">주간 무승부</div>
          </div>
          <div className="mini-card">
            <div className="label">패</div>
            <div className="value">{weeklySummary?.losses ?? 0}</div>
            <div className="sub">주간 패배</div>
          </div>
          <div className="mini-card">
            <div className="label">FC 채굴량</div>
            <div className="value">{formatNumber(weeklySummary?.earnedFc ?? 0)}</div>
            <div className="sub">{weeklySummary?.startDate || '-'} 시작</div>
          </div>
        </div>
      </section>

      {/* Today Win Rate Ranking */}
      <section className="card">
        <div className="card-header" style={{ justifyContent: 'flex-start' }}>
          <div className="card-title">
            <span className="accent-bar blue" />
            오늘 승률 랭킹
          </div>
          <span className="pill-tag">오늘 승리 랭킹</span>
        </div>

        <div className="rank-cards">
          <table className="rank-table">
            <thead>
              <tr>
                <th>순위</th>
                <th style={{ textAlign: 'left' }}>닉네임</th>
                <th>티어</th>
                <th>승</th>
                <th>무</th>
                <th>패</th>
                <th>총 경기</th>
                <th>승률</th>
                <th>점수</th>
                <th>실시간 순위</th>
                <th>FC</th>
                <th>오늘 최고티어</th>
              </tr>
            </thead>
            <tbody>
              {todayRankings.length > 0 ? (
                todayRankings.map((r) => (
                  <tr key={r.nickname} className={r.rank === 1 ? 'top-1' : ''}>
                    <td><MedalBadge rank={r.rank} /></td>
                    <td>
                      <div className="nick-cell">
                        <span className={r.online ? 'dot-online' : 'dot-offline'} />
                        <span>{r.nickname}</span>
                        <button
                          type="button"
                          className="btn-tiny"
                          onClick={() => onInspectNickname(r.nickname)}
                        >
                          전적
                        </button>
                        {r.streakLabel && r.streakLabel !== '-' && (
                          <span className={`streak-chip ${r.streakType}`}>
                            {r.streakType === 'W' ? '🔥' : r.streakType === 'L' ? '💀' : '·'} {r.streakLabel}
                          </span>
                        )}
                      </div>
                    </td>
                    <td>{r.tier}</td>
                    <td>{r.wins}</td>
                    <td>{r.draws}</td>
                    <td>{r.losses}</td>
                    <td>{r.total}</td>
                    <td>{r.winRate.toFixed(1)}%</td>
                    <td>{r.point ?? '-'}</td>
                    <td>{r.currentRank ?? '-'}</td>
                    <td>{formatNumber(r.earnedFc)}</td>
                    <td style={{ color: 'var(--gold)' }}>{r.todayBestTier || '-'}</td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan={12} className="empty-state">오늘 경기 기록이 없습니다.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      {/* Weekly Top 10 */}
      <section className="card">
        <div className="card-title">
          <span className="accent-bar" />
          주간 승률 랭킹 TOP 10
        </div>
        <div className="rank-cards">
          <table className="rank-table">
            <thead>
              <tr>
                <th>순위</th>
                <th style={{ textAlign: 'left' }}>닉네임</th>
                <th>티어</th>
                <th>승</th>
                <th>무</th>
                <th>패</th>
                <th>총 경기</th>
                <th>승률</th>
                <th>점수</th>
                <th>실시간 순위</th>
                <th>FC</th>
              </tr>
            </thead>
            <tbody>
              {weeklyTop10.length > 0 ? (
                weeklyTop10.map((r) => (
                  <tr key={r.nickname} className={r.rank === 1 ? 'top-1' : ''}>
                    <td><MedalBadge rank={r.rank} /></td>
                    <td>
                      <div className="nick-cell">
                        <span>{r.nickname}</span>
                        <button
                          type="button"
                          className="btn-tiny"
                          onClick={() => onInspectNickname(r.nickname)}
                        >
                          전적
                        </button>
                      </div>
                    </td>
                    <td>{r.tier}</td>
                    <td>{r.wins}</td>
                    <td>{r.draws}</td>
                    <td>{r.losses}</td>
                    <td>{r.total}</td>
                    <td>{r.winRate.toFixed(1)}%</td>
                    <td>{r.point ?? '-'}</td>
                    <td>{r.currentRank ?? '-'}</td>
                    <td>{formatNumber(r.earnedFc)}</td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan={11} className="empty-state">주간 기록이 없습니다.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      {/* Recent 14 Days Summary */}
      <section className="card">
        <div className="card-title">
          <span className="accent-bar" />
          최근 14일 경기
        </div>
        <div className="grid-3">
          <div className="mini-card">
            <div className="label">평균 승률</div>
            <div className="value" style={{ color: 'var(--win-text)' }}>
              {(last14Days?.avgWinRate ?? 0).toFixed(1)}%
            </div>
            <div className="sub">전체 경기 기준</div>
          </div>
          <div className="mini-card">
            <div className="label">하루 평균 승리</div>
            <div className="value" style={{ color: 'var(--blue)' }}>
              {(last14Days?.avgDailyWins ?? 0).toFixed(1)}승
            </div>
            <div className="sub">14일 합계 기준</div>
          </div>
          <div className="mini-card">
            <div className="label">14일 채굴 FC</div>
            <div className="value" style={{ color: 'var(--win-text)' }}>
              {formatNumber(last14Days?.totalFc ?? 0)} FC
            </div>
            <div className="sub">하루 평균 {(last14Days?.avgDailyFc ?? 0).toFixed(0)} FC</div>
          </div>
        </div>
      </section>

      {/* Recent 7 Days Summary + Daily Breakdown Table */}
      <section className="card">
        <div className="card-title">
          <span className="accent-bar blue" />
          최근 7일 요약
        </div>
        <div className="grid-3">
          <div className="mini-card">
            <div className="label">평균 승률</div>
            <div className="value" style={{ color: 'var(--win-text)' }}>
              {(last7Days?.avgWinRate ?? 0).toFixed(1)}%
            </div>
            <div className="sub">전체 경기 기준</div>
          </div>
          <div className="mini-card">
            <div className="label">하루 평균 승리</div>
            <div className="value" style={{ color: 'var(--blue)' }}>
              {(last7Days?.avgDailyWins ?? 0).toFixed(1)}승
            </div>
            <div className="sub">7일 합계 기준</div>
          </div>
          <div className="mini-card">
            <div className="label">7일 채굴 FC</div>
            <div className="value" style={{ color: 'var(--win-text)' }}>
              {formatNumber(last7Days?.totalFc ?? 0)} FC
            </div>
            <div className="sub">하루 평균 {(last7Days?.avgDailyFc ?? 0).toFixed(0)} FC</div>
          </div>
        </div>

        <div className="table-wrap" style={{ marginTop: 4 }}>
          <table className="data-table">
            <thead>
              <tr>
                <th>날짜</th>
                <th>전적</th>
                <th>경기수</th>
                <th>승률</th>
                <th>FC</th>
                <th>최고 점수</th>
                <th>최고 등수</th>
              </tr>
            </thead>
            <tbody>
              {dailyRows.map((d) => (
                <tr key={d.date}>
                  <td><strong>{d.date}</strong></td>
                  <td>{d.wins}승 {d.draws}무 {d.losses}패</td>
                  <td>{d.total}</td>
                  <td>{d.winRate.toFixed(1)}%</td>
                  <td>{formatNumber(d.earnedFc)}</td>
                  <td>{d.bestPoint !== null && d.bestPoint !== undefined ? formatNumber(d.bestPoint) : '-'}</td>
                  <td>{d.bestRank ? formatNumber(d.bestRank) : '-'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
