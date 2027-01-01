package com.waggu.service;

import com.waggu.dto.ApiDtos;
import com.waggu.entity.MatchGoal;
import com.waggu.entity.MatchRecord;
import com.waggu.entity.PlayerLiveStatus;
import com.waggu.entity.PlayerScreenshot;
import com.waggu.repository.MatchGoalRepository;
import com.waggu.repository.MatchRecordRepository;
import com.waggu.repository.PlayerLiveStatusRepository;
import com.waggu.repository.PlayerScreenshotRepository;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.core.type.TypeReference;
import tools.jackson.databind.ObjectMapper;

import java.time.Duration;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.*;
import java.util.stream.Collectors;

@Service
public class StatsService {

    private final MatchRecordRepository matchRepo;
    private final MatchGoalRepository matchGoalRepo;
    private final PlayerLiveStatusRepository liveRepo;
    private final PlayerScreenshotRepository screenshotRepo;
    private final ObjectMapper objectMapper;

    public StatsService(MatchRecordRepository matchRepo,
                        MatchGoalRepository matchGoalRepo,
                        PlayerLiveStatusRepository liveRepo,
                        PlayerScreenshotRepository screenshotRepo,
                        ObjectMapper objectMapper) {
        this.matchRepo = matchRepo;
        this.matchGoalRepo = matchGoalRepo;
        this.liveRepo = liveRepo;
        this.screenshotRepo = screenshotRepo;
        this.objectMapper = objectMapper;
    }

    @Transactional
    public ApiDtos.MatchRowDto recordMatch(ApiDtos.MatchCreateRequest req) {
        String nickname = requireText(req.nickname(), "UNKNOWN");
        String result = normalizeResult(req.result(), req.myScore(), req.oppScore(), req.pkMyScore(), req.pkOppScore());
        LocalDateTime playedAt = req.playedAt() != null ? req.playedAt() : LocalDateTime.now();

        MatchRecord prev = matchRepo.findTopByNicknameOrderByPlayedAtDesc(nickname).orElse(null);

        MatchRecord record = new MatchRecord();
        record.setNickname(nickname);
        record.setOpponentNickname(trimOrNull(req.opponentNickname()));
        record.setResult(result);
        record.setMyScore(req.myScore() != null ? req.myScore() : 0);
        record.setOppScore(req.oppScore() != null ? req.oppScore() : 0);
        record.setPk(Boolean.TRUE.equals(req.pk()));
        record.setPkMyScore(req.pkMyScore());
        record.setPkOppScore(req.pkOppScore());
        record.setTier(TierRankUtil.normalizeTier(req.tier()));
        boolean isNonChamp = isNonChampionTier(record.getTier());
        record.setPointAfter(isNonChamp ? null : req.pointAfter());
        record.setRankAfter(isNonChamp ? null : req.rankAfter());
        record.setPromotionPointsLeft(isNonChamp ? req.promotionPointsLeft() : null);

        if (!isNonChamp) {
            if (req.pointDelta() != null) {
                record.setPointDelta(req.pointDelta());
            } else if (req.pointAfter() != null && prev != null && prev.getPointAfter() != null) {
                record.setPointDelta(req.pointAfter() - prev.getPointAfter());
            }

            if (req.rankDelta() != null) {
                record.setRankDelta(req.rankDelta());
            } else if (req.rankAfter() != null && prev != null && prev.getRankAfter() != null) {
                record.setRankDelta(prev.getRankAfter() - req.rankAfter()); // positive = rank improved
            }
        }

        int earnedFc = req.earnedFc() != null ? req.earnedFc() :
                ("W".equals(result) && record.getTier() != null && record.getTier().contains("챔피언스") ? 15 : 0);
        record.setEarnedFc(earnedFc);
        record.setPlayedAt(playedAt);
        record.setMatchDate(playedAt.toLocalDate());

        if (req.myScorers() != null) {
            for (ApiDtos.ScorerItem s : req.myScorers()) {
                if (s != null && s.playerName() != null && !s.playerName().isBlank()) {
                    record.getGoals().add(new MatchGoal(record, "MY", trimOrNull(s.minute()), s.playerName().trim()));
                }
            }
        }
        if (req.oppScorers() != null) {
            for (ApiDtos.ScorerItem s : req.oppScorers()) {
                if (s != null && s.playerName() != null && !s.playerName().isBlank()) {
                    record.getGoals().add(new MatchGoal(record, "OPP", trimOrNull(s.minute()), s.playerName().trim()));
                }
            }
        }

        record = matchRepo.save(record);

        // Also update live status snapshot
        PlayerLiveStatus live = liveRepo.findById(nickname).orElseGet(() -> new PlayerLiveStatus(nickname));
        if (record.getTier() != null && !isPlaceholderTier(record.getTier())) {
            live.setCurrentTier(record.getTier());
        }
        if (isNonChamp) {
            live.setCurrentPoint(null);
            live.setCurrentRank(null);
            if (record.getPromotionPointsLeft() != null) {
                live.setPromotionPointsLeft(record.getPromotionPointsLeft());
            }
        } else {
            if (record.getPointAfter() != null) {
                live.setCurrentPoint(record.getPointAfter());
            }
            if (record.getRankAfter() != null) {
                live.setCurrentRank(record.getRankAfter());
            }
            if (record.getTier() != null && record.getTier().contains("챔피언스")) {
                live.setPromotionPointsLeft(null);
            }
        }
        live.setLastUpdatedAt(LocalDateTime.now());
        live.setLastHeartbeatAt(LocalDateTime.now());
        liveRepo.save(live);

        return toMatchRow(record);
    }

    @Transactional
    public ApiDtos.LiveStatusDto updateLiveStatus(ApiDtos.LiveStatusUpdateRequest req) {
        String nickname = requireText(req.nickname(), "UNKNOWN");
        PlayerLiveStatus live = liveRepo.findById(nickname).orElseGet(() -> new PlayerLiveStatus(nickname));

        if (req.running() != null) live.setRunning(req.running());
        if (req.statusText() != null) live.setStatusText(req.statusText().trim());
        if (req.currentTier() != null && !isPlaceholderTier(req.currentTier())) {
            live.setCurrentTier(TierRankUtil.normalizeTier(req.currentTier()));
        }
        Integer prevLivePoint = live.getCurrentPoint();
        Integer prevLiveRank = live.getCurrentRank();
        boolean isLiveNonChamp = isNonChampionTier(live.getCurrentTier());
        if (Boolean.TRUE.equals(req.clearRankAndPoint()) || isLiveNonChamp) {
            live.setCurrentPoint(null);
            live.setCurrentRank(null);
            if (req.promotionPointsLeft() != null) {
                live.setPromotionPointsLeft(req.promotionPointsLeft());
            }
        } else {
            if (req.currentPoint() != null) live.setCurrentPoint(req.currentPoint());
            if (Boolean.TRUE.equals(req.clearRank())) {
                live.setCurrentRank(null);
            } else if (req.currentRank() != null) {
                live.setCurrentRank(req.currentRank());
            }
            if (live.getCurrentTier() != null && live.getCurrentTier().contains("챔피언스")) {
                live.setPromotionPointsLeft(null);
            } else if (req.promotionPointsLeft() != null) {
                live.setPromotionPointsLeft(req.promotionPointsLeft());
            }
        }
        if (Boolean.TRUE.equals(req.clearLiveMatch())) {
            live.setOppNickname(null);
            live.setOppPoint(null);
            live.setLiveMyScore(null);
            live.setLiveOppScore(null);
            live.setMatchTimeText("시간 OCR 대기");
            live.setLiveMyScorersJson("[]");
            live.setLiveOppScorersJson("[]");
        }
        if (req.oppNickname() != null) live.setOppNickname(trimOrNull(req.oppNickname()));
        if (req.oppPoint() != null) live.setOppPoint(req.oppPoint());
        if (req.liveMyScore() != null) live.setLiveMyScore(req.liveMyScore());
        if (req.liveOppScore() != null) live.setLiveOppScore(req.liveOppScore());
        if (req.matchTimeText() != null) live.setMatchTimeText(req.matchTimeText().trim());
        if (req.liveMyScorers() != null) live.setLiveMyScorersJson(writeScorers(req.liveMyScorers()));
        if (req.liveOppScorers() != null) live.setLiveOppScorersJson(writeScorers(req.liveOppScorers()));
        LocalDateTime now = LocalDateTime.now();
        if (req.screenshotBase64() != null && !req.screenshotBase64().isBlank()) {
            screenshotRepo.save(new PlayerScreenshot(nickname, req.screenshotBase64(), now));
            live.setLastScreenshotAt(now);
        }
        live.setLastUpdatedAt(now);
        live.setLastHeartbeatAt(now);

        // When returning to lobby with a freshly OCR'd point/rank, sync the just-finished match
        // so its pointAfter/rankAfter and deltas reflect post-match values instead of lagging by 1 game.
        boolean pointChanged = !isLiveNonChamp && !Boolean.TRUE.equals(req.clearRankAndPoint())
                && req.currentPoint() != null && !Objects.equals(prevLivePoint, req.currentPoint());
        boolean rankChanged = !isLiveNonChamp && !Boolean.TRUE.equals(req.clearRankAndPoint())
                && !Boolean.TRUE.equals(req.clearRank())
                && req.currentRank() != null && !Objects.equals(prevLiveRank, req.currentRank());
        if (pointChanged || rankChanged) {
            syncLatestMatchWithLobbySnapshot(nickname, req.currentPoint(), req.currentRank(), now);
        }

        return toLiveDto(liveRepo.save(live));
    }

    private void syncLatestMatchWithLobbySnapshot(String nickname, Integer newPoint, Integer newRank, LocalDateTime now) {
        List<MatchRecord> top2 = matchRepo.findTop2ByNicknameOrderByPlayedAtDesc(nickname);
        if (top2.isEmpty()) return;

        MatchRecord latest = top2.get(0);
        if (!latest.getMatchDate().equals(now.toLocalDate())) return;
        long minutesSinceMatch = Duration.between(latest.getPlayedAt(), now).toMinutes();
        if (minutesSinceMatch < 0 || minutesSinceMatch > 20) return;

        MatchRecord prev = top2.size() > 1 ? top2.get(1) : null;
        boolean modified = false;

        if (newPoint != null && newPoint > 0 && !Objects.equals(latest.getPointAfter(), newPoint)) {
            Integer refPoint = prev != null ? prev.getPointAfter() : latest.getPointAfter();
            if (refPoint == null || Math.abs(newPoint - refPoint) <= 200) {
                latest.setPointAfter(newPoint);
                if (prev != null && prev.getPointAfter() != null) {
                    latest.setPointDelta(newPoint - prev.getPointAfter());
                }
                modified = true;
            }
        }

        if (newRank != null && newRank > 0 && !Objects.equals(latest.getRankAfter(), newRank)) {
            latest.setRankAfter(newRank);
            if (prev != null && prev.getRankAfter() != null) {
                latest.setRankDelta(prev.getRankAfter() - newRank);
            }
            modified = true;
        }

        if (modified) {
            matchRepo.save(latest);
        }
    }

    @Transactional(readOnly = true)
    public ApiDtos.DashboardResponse getDashboard(String nickname) {
        List<PlayerLiveStatus> allLive = liveRepo.findAll();
        Set<String> nickSet = new TreeSet<>();
        for (PlayerLiveStatus l : allLive) {
            nickSet.add(l.getNickname());
        }
        nickSet.addAll(matchRepo.findDistinctNicknames());
        List<String> nicknames = new ArrayList<>(nickSet);

        String targetNick = (nickname != null && !nickname.isBlank())
                ? nickname.trim()
                : (nicknames.isEmpty() ? "" : nicknames.get(0));
        LocalDate today = LocalDate.now();

        PlayerLiveStatus liveEntity = allLive.stream()
                .filter(l -> targetNick.equals(l.getNickname()))
                .findFirst()
                .orElseGet(() -> new PlayerLiveStatus(targetNick));
        ApiDtos.LiveStatusDto liveDto = toLiveDto(liveEntity);

        List<MatchRecord> todayMatches = matchRepo.findByNicknameAndMatchDateOrderByPlayedAtDesc(targetNick, today);
        List<MatchRecord> recent20Records = matchRepo.findByNicknameOrderByPlayedAtDesc(targetNick, PageRequest.of(0, 20));
        List<MatchRecord> recent10Records = recent20Records.size() > 10 ? recent20Records.subList(0, 10) : recent20Records;
        List<MatchRecord> recent5Records = recent20Records.size() > 5 ? recent20Records.subList(0, 5) : recent20Records;

        // Batch-load MY goals once for todayMatches + recent10Records (eliminates N+1 lazy queries)
        List<MatchRecord> goalTargetMatches = new ArrayList<>(todayMatches.size() + recent10Records.size());
        goalTargetMatches.addAll(todayMatches);
        goalTargetMatches.addAll(recent10Records);
        Map<Long, List<MatchGoal>> myGoalsByMatchId = loadMyGoalsByMatchIds(goalTargetMatches);

        int wins = 0, draws = 0, losses = 0, fc = 0;
        String highTier = null, lowTier = null;
        Integer highPoint = null, lowPoint = null;
        Integer highRank = null, lowRank = null;

        // Calculate today stats
        for (MatchRecord m : todayMatches) {
            if ("W".equals(m.getResult())) wins++;
            else if ("D".equals(m.getResult())) draws++;
            else losses++;
            fc += m.getEarnedFc();

            if (m.getTier() != null && !m.getTier().isBlank() && !m.getTier().equals("미확인")) {
                highTier = TierRankUtil.higherTier(highTier, m.getTier());
                lowTier = TierRankUtil.lowerTier(lowTier, m.getTier());
            }
            if (m.getPointAfter() != null) {
                highPoint = highPoint == null ? m.getPointAfter() : Math.max(highPoint, m.getPointAfter());
                lowPoint = lowPoint == null ? m.getPointAfter() : Math.min(lowPoint, m.getPointAfter());
            }
            if (m.getRankAfter() != null) {
                highRank = highRank == null ? m.getRankAfter() : Math.min(highRank, m.getRankAfter());
                lowRank = lowRank == null ? m.getRankAfter() : Math.max(lowRank, m.getRankAfter());
            }
        }

        // Always include today's live lobby snapshot in high/low calculations
        boolean liveIsToday = liveDto.lastUpdatedAt() != null && liveDto.lastUpdatedAt().toLocalDate().equals(today);
        if (liveIsToday || todayMatches.isEmpty()) {
            if (liveDto.currentTier() != null && !isPlaceholderTier(liveDto.currentTier())) {
                highTier = TierRankUtil.higherTier(highTier, liveDto.currentTier());
                lowTier = TierRankUtil.lowerTier(lowTier, liveDto.currentTier());
            }
            if (liveDto.currentPoint() != null) {
                highPoint = highPoint == null ? liveDto.currentPoint() : Math.max(highPoint, liveDto.currentPoint());
                lowPoint = lowPoint == null ? liveDto.currentPoint() : Math.min(lowPoint, liveDto.currentPoint());
            }
            if (liveDto.currentRank() != null) {
                highRank = highRank == null ? liveDto.currentRank() : Math.min(highRank, liveDto.currentRank());
                lowRank = lowRank == null ? liveDto.currentRank() : Math.max(lowRank, liveDto.currentRank());
            }
        }

        // Compute max win/loss streaks today (chronological order)
        int maxWinStreak = 0, maxLossStreak = 0, curW = 0, curL = 0;
        List<MatchRecord> todayChrono = new ArrayList<>(todayMatches);
        Collections.reverse(todayChrono);
        for (MatchRecord m : todayChrono) {
            if ("W".equals(m.getResult())) {
                curW++; curL = 0;
                maxWinStreak = Math.max(maxWinStreak, curW);
            } else if ("L".equals(m.getResult())) {
                curL++; curW = 0;
                maxLossStreak = Math.max(maxLossStreak, curL);
            } else {
                curW = 0; curL = 0;
            }
        }

        int total = wins + draws + losses;
        ApiDtos.TodayStatsDto todayStats = new ApiDtos.TodayStatsDto(
                total, wins, draws, losses, winRate(wins, total), fc,
                liveDto.currentTier(), liveDto.currentPoint(), liveDto.currentRank(),
                liveDto.promotionPointsLeft()
        );

        // Recent 20 (ordered oldest -> newest left-to-right just like main.png)
        List<MatchRecord> r20Chrono = new ArrayList<>(recent20Records);
        Collections.reverse(r20Chrono);
        List<String> r20Results = new ArrayList<>();
        int r20W = 0, r20D = 0, r20L = 0;
        for (MatchRecord m : r20Chrono) {
            r20Results.add(m.getResult());
            if ("W".equals(m.getResult())) r20W++;
            else if ("D".equals(m.getResult())) r20D++;
            else r20L++;
        }
        String[] streak = computeCurrentStreak(recent20Records);
        ApiDtos.Recent20Dto recent20 = new ApiDtos.Recent20Dto(
                r20Results, streak[0], streak[1], r20W, r20D, r20L
        );

        return new ApiDtos.DashboardResponse(
                targetNick,
                LocalDateTime.now(),
                nicknames,
                List.of(),
                liveDto,
                todayStats,
                new ApiDtos.ExtremesDto(highTier, highPoint, highRank, maxWinStreak),
                new ApiDtos.ExtremesDto(lowTier, lowPoint, lowRank, maxLossStreak),
                recent20,
                computeTopScorers(recent5Records, myGoalsByMatchId),
                computeTopScorers(todayMatches, myGoalsByMatchId),
                recent10Records.stream()
                        .map(m -> toMatchRow(m, myGoalsByMatchId.getOrDefault(m.getId(), List.of())))
                        .toList()
        );
    }

    @Transactional(readOnly = true)
    public ApiDtos.StatisticsResponse getStatistics(String nickname) {
        String targetNick = resolveNickname(nickname);
        LocalDate today = LocalDate.now();
        LocalDate weekStart = today.minusDays(6);
        LocalDate twoWeeksStart = today.minusDays(13);

        // Target player's 7-day summary
        List<MatchRecord> weekMatches = matchRepo.findByNicknameAndMatchDateBetweenOrderByPlayedAtDesc(targetNick, weekStart, today);
        ApiDtos.PeriodSummaryDto weeklySummary = summarize(weekMatches, weekStart);

        // Target player's 14-day & 7-day multi-day cards
        List<MatchRecord> last14Matches = matchRepo.findByNicknameAndMatchDateBetweenOrderByPlayedAtDesc(targetNick, twoWeeksStart, today);
        ApiDtos.MultiDaySummaryDto last14Dto = multiDaySummary(last14Matches, 14);
        ApiDtos.MultiDaySummaryDto last7Dto = multiDaySummary(weekMatches, 7);

        // Today rankings (all players)
        List<MatchRecord> allToday = matchRepo.findByMatchDateOrderByPlayedAtDesc(today);
        Map<String, List<MatchRecord>> todayByNick = allToday.stream().collect(Collectors.groupingBy(MatchRecord::getNickname));
        List<ApiDtos.RankingRowDto> todayRankings = buildRankings(todayByNick, true);

        // Weekly rankings Top 10 (all players)
        List<MatchRecord> allWeek = matchRepo.findByMatchDateBetweenOrderByPlayedAtDesc(weekStart, today);
        Map<String, List<MatchRecord>> weekByNick = allWeek.stream().collect(Collectors.groupingBy(MatchRecord::getNickname));
        List<ApiDtos.RankingRowDto> weeklyTop10 = buildRankings(weekByNick, false).stream().limit(10).toList();

        // Daily breakdown (last 10 days, newest first or chronological like tab2_2.png)
        Map<LocalDate, List<MatchRecord>> byDate = last14Matches.stream()
                .collect(Collectors.groupingBy(MatchRecord::getMatchDate));
        List<ApiDtos.DailyRowDto> dailyRows = new ArrayList<>();
        for (int i = 9; i >= 0; i--) {
            LocalDate d = today.minusDays(i);
            List<MatchRecord> list = byDate.getOrDefault(d, List.of());
            int w = 0, dr = 0, l = 0, fc = 0;
            Integer bestPoint = null, bestRank = null;
            for (MatchRecord m : list) {
                if ("W".equals(m.getResult())) w++;
                else if ("D".equals(m.getResult())) dr++;
                else l++;
                fc += m.getEarnedFc();
                if (m.getPointAfter() != null) {
                    bestPoint = bestPoint == null ? m.getPointAfter() : Math.max(bestPoint, m.getPointAfter());
                }
                if (m.getRankAfter() != null) {
                    bestRank = bestRank == null ? m.getRankAfter() : Math.min(bestRank, m.getRankAfter());
                }
            }
            int t = w + dr + l;
            dailyRows.add(new ApiDtos.DailyRowDto(d, w, dr, l, t, winRate(w, t), fc, bestPoint, bestRank));
        }

        return new ApiDtos.StatisticsResponse(
                targetNick,
                LocalDateTime.now(),
                weeklySummary,
                todayRankings,
                weeklyTop10,
                last14Dto,
                last7Dto,
                dailyRows
        );
    }

    @Transactional(readOnly = true)
    public ApiDtos.SearchResponse search(String nickname, LocalDate startDate, LocalDate endDate) {
        LocalDate start = startDate != null ? startDate : LocalDate.now();
        LocalDate end = endDate != null ? endDate : LocalDate.now();
        if (start.isAfter(end)) {
            LocalDate tmp = start;
            start = end;
            end = tmp;
        }
        String query = (nickname == null || nickname.isBlank()) ? null : nickname.trim();
        List<MatchRecord> matches = matchRepo.searchMatches(query, start, end, PageRequest.of(0, 200));
        Map<Long, List<MatchGoal>> myGoalsByMatchId = loadMyGoalsByMatchIds(matches);
        return new ApiDtos.SearchResponse(
                query,
                start,
                end,
                summarize(matches, start),
                matches.stream()
                        .map(m -> toMatchRow(m, myGoalsByMatchId.getOrDefault(m.getId(), List.of())))
                        .toList()
        );
    }

    @Transactional(readOnly = true)
    public List<String> getAllNicknames() {
        Set<String> set = new TreeSet<>();
        liveRepo.findAll().forEach(l -> set.add(l.getNickname()));
        set.addAll(matchRepo.findDistinctNicknames());
        return new ArrayList<>(set);
    }

    private String resolveNickname(String nickname) {
        if (nickname != null && !nickname.isBlank()) {
            return nickname.trim();
        }
        List<String> all = getAllNicknames();
        return all.isEmpty() ? "" : all.get(0);
    }

    private List<ApiDtos.RankingRowDto> buildRankings(Map<String, List<MatchRecord>> byNick, boolean includeBestTier) {
        Map<String, PlayerLiveStatus> liveMap = liveRepo.findAll().stream()
                .collect(Collectors.toMap(PlayerLiveStatus::getNickname, l -> l));

        List<ApiDtos.RankingRowDto> rows = new ArrayList<>();
        for (Map.Entry<String, List<MatchRecord>> entry : byNick.entrySet()) {
            String nick = entry.getKey();
            List<MatchRecord> list = entry.getValue();
            int w = 0, d = 0, l = 0, fc = 0;
            String bestTier = null;
            MatchRecord latest = list.get(0);
            for (MatchRecord m : list) {
                if ("W".equals(m.getResult())) w++;
                else if ("D".equals(m.getResult())) d++;
                else l++;
                fc += m.getEarnedFc();
                bestTier = TierRankUtil.higherTier(bestTier, m.getTier());
            }
            int total = w + d + l;
            PlayerLiveStatus live = liveMap.get(nick);
            boolean online = live != null && isOnline(live.getLastHeartbeatAt());
            String[] streak = computeCurrentStreak(list);
            String tier = live != null && live.getCurrentTier() != null ? live.getCurrentTier() : latest.getTier();
            String normalizedTier = TierRankUtil.normalizeTier(tier);
            boolean nonChampRow = isNonChampionTier(normalizedTier);
            Integer point = nonChampRow ? null : (live != null && live.getCurrentPoint() != null ? live.getCurrentPoint() : latest.getPointAfter());
            boolean liveRankIsCurrent = live != null
                    && live.getLastUpdatedAt() != null
                    && !live.getLastUpdatedAt().isBefore(latest.getPlayedAt());
            Integer currentRank = nonChampRow ? null
                    : (liveRankIsCurrent ? live.getCurrentRank()
                        : (live != null && live.getCurrentRank() != null ? live.getCurrentRank() : latest.getRankAfter()));

            rows.add(new ApiDtos.RankingRowDto(
                    0,
                    nick,
                    online,
                    streak[0],
                    streak[1],
                    TierRankUtil.normalizeTier(tier),
                    w, d, l, total,
                    winRate(w, total),
                    point,
                    currentRank,
                    fc,
                    includeBestTier ? TierRankUtil.normalizeTier(bestTier) : null
            ));
        }

        rows.sort(Comparator
                .comparingDouble(ApiDtos.RankingRowDto::winRate).reversed()
                .thenComparing(Comparator.comparingInt(ApiDtos.RankingRowDto::wins).reversed())
                .thenComparing(r -> r.point() != null ? r.point() : 0, Comparator.reverseOrder()));

        List<ApiDtos.RankingRowDto> ranked = new ArrayList<>();
        for (int i = 0; i < rows.size(); i++) {
            ApiDtos.RankingRowDto r = rows.get(i);
            ranked.add(new ApiDtos.RankingRowDto(
                    i + 1, r.nickname(), r.online(), r.streakLabel(), r.streakType(),
                    r.tier(), r.wins(), r.draws(), r.losses(), r.total(), r.winRate(),
                    r.point(), r.currentRank(), r.earnedFc(), r.todayBestTier()
            ));
        }
        return ranked;
    }

    private Map<Long, List<MatchGoal>> loadMyGoalsByMatchIds(Collection<MatchRecord> matches) {
        if (matches == null || matches.isEmpty()) return Map.of();
        Set<Long> ids = new HashSet<>(matches.size());
        for (MatchRecord m : matches) {
            if (m != null && m.getId() != null) {
                ids.add(m.getId());
            }
        }
        if (ids.isEmpty()) return Map.of();
        Map<Long, List<MatchGoal>> byMatchId = new HashMap<>();
        for (MatchGoal g : matchGoalRepo.findMyGoalsByMatchIds(ids)) {
            byMatchId.computeIfAbsent(g.getMatch().getId(), k -> new ArrayList<>()).add(g);
        }
        return byMatchId;
    }

    private List<ApiDtos.TopScorerDto> computeTopScorers(List<MatchRecord> matches,
                                                         Map<Long, List<MatchGoal>> myGoalsByMatchId) {
        Map<String, Integer> counts = new HashMap<>();
        int totalGoals = 0;
        for (MatchRecord m : matches) {
            for (MatchGoal g : myGoalsByMatchId.getOrDefault(m.getId(), List.of())) {
                counts.merge(g.getPlayerName(), 1, Integer::sum);
                totalGoals++;
            }
        }
        if (totalGoals == 0) return List.of();
        final int denom = totalGoals;
        List<Map.Entry<String, Integer>> sorted = counts.entrySet().stream()
                .sorted(Map.Entry.<String, Integer>comparingByValue().reversed()
                        .thenComparing(Map.Entry.comparingByKey()))
                .limit(5)
                .toList();

        List<ApiDtos.TopScorerDto> result = new ArrayList<>();
        for (int i = 0; i < sorted.size(); i++) {
            var e = sorted.get(i);
            double ratio = Math.round((e.getValue() * 1000.0) / denom) / 10.0;
            result.add(new ApiDtos.TopScorerDto(i + 1, e.getKey(), e.getValue(), ratio));
        }
        return result;
    }

    private ApiDtos.PeriodSummaryDto summarize(List<MatchRecord> matches, LocalDate startDate) {
        int w = 0, d = 0, l = 0, fc = 0;
        for (MatchRecord m : matches) {
            if ("W".equals(m.getResult())) w++;
            else if ("D".equals(m.getResult())) d++;
            else l++;
            fc += m.getEarnedFc();
        }
        int total = w + d + l;
        return new ApiDtos.PeriodSummaryDto(total, w, d, l, winRate(w, total), fc, startDate);
    }

    private ApiDtos.MultiDaySummaryDto multiDaySummary(List<MatchRecord> matches, int days) {
        int w = 0, fc = 0;
        for (MatchRecord m : matches) {
            if ("W".equals(m.getResult())) w++;
            fc += m.getEarnedFc();
        }
        int total = matches.size();
        double avgWr = winRate(w, total);
        double avgDailyWins = Math.round((w * 10.0) / days) / 10.0;
        double avgDailyFc = Math.round((fc * 10.0) / days) / 10.0;
        return new ApiDtos.MultiDaySummaryDto(avgWr, avgDailyWins, fc, avgDailyFc);
    }

    private String[] computeCurrentStreak(List<MatchRecord> descRecords) {
        if (descRecords.isEmpty()) return new String[]{"-", "NONE"};
        String first = descRecords.get(0).getResult();
        int count = 0;
        for (MatchRecord m : descRecords) {
            if (first.equals(m.getResult())) count++;
            else break;
        }
        return switch (first) {
            case "W" -> new String[]{count + "연승", "W"};
            case "L" -> new String[]{count + "연패", "L"};
            default -> new String[]{count + "연무", "D"};
        };
    }

    private ApiDtos.MatchRowDto toMatchRow(MatchRecord m) {
        return toMatchRow(m, m.getGoals());
    }

    private ApiDtos.MatchRowDto toMatchRow(MatchRecord m, List<MatchGoal> goals) {
        List<ApiDtos.ScorerItem> myScorers = goals.stream()
                .filter(g -> "MY".equals(g.getSide()))
                .map(g -> new ApiDtos.ScorerItem(g.getMinuteText(), g.getPlayerName()))
                .toList();
        return new ApiDtos.MatchRowDto(
                m.getId(), m.getNickname(), m.getPlayedAt(), m.getOpponentNickname(),
                m.getResult(), m.getPointAfter(), m.getPointDelta(),
                m.getRankAfter(), m.getRankDelta(), m.getPromotionPointsLeft(),
                m.getMyScore(), m.getOppScore(),
                m.isPk(), m.getPkMyScore(), m.getPkOppScore(),
                m.getTier(), m.getEarnedFc(), myScorers
        );
    }

    @Transactional(readOnly = true)
    public ApiDtos.ScreenshotDto getScreenshot(String nickname) {
        String target = resolveNickname(nickname);
        return screenshotRepo.findById(target)
                .map(s -> new ApiDtos.ScreenshotDto(s.getNickname(), s.getImageData(), s.getCapturedAt()))
                .orElse(new ApiDtos.ScreenshotDto(target, null, null));
    }

    private ApiDtos.LiveStatusDto toLiveDto(PlayerLiveStatus l) {
        return new ApiDtos.LiveStatusDto(
                l.getNickname(),
                l.isRunning(),
                isOnline(l.getLastHeartbeatAt()),
                l.getStatusText(),
                TierRankUtil.normalizeTier(l.getCurrentTier()),
                l.getCurrentPoint(),
                l.getCurrentRank(),
                l.getPromotionPointsLeft(),
                l.getOppNickname(),
                l.getOppPoint(),
                l.getLiveMyScore(),
                l.getLiveOppScore(),
                l.getMatchTimeText(),
                readScorers(l.getLiveMyScorersJson()),
                readScorers(l.getLiveOppScorersJson()),
                l.getLastScreenshotAt() != null,
                l.getLastScreenshotAt(),
                l.getLastUpdatedAt()
        );
    }

    private boolean isOnline(LocalDateTime heartbeat) {
        return heartbeat != null && Duration.between(heartbeat, LocalDateTime.now()).toMinutes() <= 3;
    }

    private double winRate(int wins, int total) {
        if (total == 0) return 0.0;
        return Math.round((wins * 1000.0) / total) / 10.0;
    }

    private String normalizeResult(String result, Integer my, Integer opp, Integer pkMy, Integer pkOpp) {
        if (result != null && !result.isBlank()) {
            String r = result.trim().toUpperCase();
            if (r.startsWith("W") || r.equals("승")) return "W";
            if (r.startsWith("D") || r.equals("무")) return "D";
            if (r.startsWith("L") || r.equals("패")) return "L";
        }
        int m = my != null ? my : 0;
        int o = opp != null ? opp : 0;
        if (m == o && pkMy != null && pkOpp != null) {
            m = pkMy;
            o = pkOpp;
        }
        return m > o ? "W" : (m < o ? "L" : "D");
    }

    private String writeScorers(List<ApiDtos.ScorerItem> items) {
        try {
            return objectMapper.writeValueAsString(items);
        } catch (Exception e) {
            return "[]";
        }
    }

    private List<ApiDtos.ScorerItem> readScorers(String json) {
        if (json == null || json.isBlank()) return List.of();
        try {
            return objectMapper.readValue(json, new TypeReference<List<ApiDtos.ScorerItem>>() {});
        } catch (Exception e) {
            return List.of();
        }
    }

    private String requireText(String val, String fallback) {
        return (val == null || val.trim().isEmpty()) ? fallback : val.trim();
    }

    private boolean isPlaceholderTier(String tier) {
        if (tier == null || tier.isBlank()) return true;
        String clean = tier.replace("티어:", "").replace(" ", "").trim();
        return clean.isEmpty() || clean.equals("측정중") || clean.equals("미확인");
    }

    private boolean isNonChampionTier(String tier) {
        if (isPlaceholderTier(tier)) return false;
        return !tier.contains("챔피언스");
    }

    private String trimOrNull(String val) {
        return (val == null || val.trim().isEmpty()) ? null : val.trim();
    }
}
