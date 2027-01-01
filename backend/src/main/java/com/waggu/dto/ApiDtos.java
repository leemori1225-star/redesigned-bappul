package com.waggu.dto;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.List;

public final class ApiDtos {
    private ApiDtos() {}

    public record ScorerItem(String minute, String playerName) {}

    public record LoginRequest(String username, String password) {}
    public record RegisterRequest(String username, String password, String passwordConfirm, String nickname) {}
    public record RegisterResponse(String message, String username, String nickname, String approvalStatus) {}
    public record AuthUserDto(Long id, String username, String nickname, String role, String approvalStatus, String apiKey) {}
    public record AuthResponse(String token, AuthUserDto user) {}

    public record MatchCreateRequest(
            String nickname,
            String opponentNickname,
            String result,
            Integer myScore,
            Integer oppScore,
            Boolean pk,
            Integer pkMyScore,
            Integer pkOppScore,
            String tier,
            Integer pointAfter,
            Integer pointDelta,
            Integer rankAfter,
            Integer rankDelta,
            Integer promotionPointsLeft,
            Integer earnedFc,
            LocalDateTime playedAt,
            List<ScorerItem> myScorers,
            List<ScorerItem> oppScorers
    ) {}

    public record LiveStatusUpdateRequest(
            String nickname,
            Boolean running,
            String statusText,
            String currentTier,
            Integer currentPoint,
            Integer currentRank,
            Integer promotionPointsLeft,
            Boolean clearRankAndPoint,
            String oppNickname,
            Integer oppPoint,
            Integer liveMyScore,
            Integer liveOppScore,
            String matchTimeText,
            List<ScorerItem> liveMyScorers,
            List<ScorerItem> liveOppScorers,
            String screenshotBase64,
            Boolean clearLiveMatch,
            Boolean clearRank
    ) {}

    public record LiveStatusDto(
            String nickname,
            boolean running,
            boolean online,
            String statusText,
            String currentTier,
            Integer currentPoint,
            Integer currentRank,
            Integer promotionPointsLeft,
            String oppNickname,
            Integer oppPoint,
            Integer liveMyScore,
            Integer liveOppScore,
            String matchTimeText,
            List<ScorerItem> myScorers,
            List<ScorerItem> oppScorers,
            boolean hasScreenshot,
            LocalDateTime lastScreenshotAt,
            LocalDateTime lastUpdatedAt
    ) {}

    public record ScreenshotDto(
            String nickname,
            String imageData,
            LocalDateTime capturedAt
    ) {}

    public record TodayStatsDto(
            int total,
            int wins,
            int draws,
            int losses,
            double winRate,
            int earnedFc,
            String currentTier,
            Integer currentPoint,
            Integer currentRank,
            Integer promotionPointsLeft
    ) {}

    public record ExtremesDto(
            String tier,
            Integer point,
            Integer rank,
            int maxStreak
    ) {}

    public record Recent20Dto(
            List<String> results,
            String streakLabel,
            String streakType,
            int wins,
            int draws,
            int losses
    ) {}

    public record TopScorerDto(
            int rank,
            String playerName,
            int goals,
            double ratio
    ) {}

    public record MatchRowDto(
            Long id,
            String nickname,
            LocalDateTime playedAt,
            String opponentNickname,
            String result,
            Integer pointAfter,
            Integer pointDelta,
            Integer rankAfter,
            Integer rankDelta,
            Integer promotionPointsLeft,
            Integer myScore,
            Integer oppScore,
            boolean pk,
            Integer pkMyScore,
            Integer pkOppScore,
            String tier,
            int earnedFc,
            List<ScorerItem> myScorers
    ) {}

    public record AwardWinnerDto(String nickname, int matchCount, double winRate) {}

    public record DashboardResponse(
            String nickname,
            LocalDateTime lastUpdated,
            List<String> availableNicknames,
            List<AwardWinnerDto> awardWinners,
            LiveStatusDto live,
            TodayStatsDto today,
            ExtremesDto todayHigh,
            ExtremesDto todayLow,
            Recent20Dto recent20,
            List<TopScorerDto> recent5TopScorers,
            List<TopScorerDto> todayTopScorers,
            List<MatchRowDto> recent10Matches
    ) {}

    public record PeriodSummaryDto(
            int total,
            int wins,
            int draws,
            int losses,
            double winRate,
            int earnedFc,
            LocalDate startDate
    ) {}

    public record RankingRowDto(
            int rank,
            String nickname,
            boolean online,
            String streakLabel,
            String streakType,
            String tier,
            int wins,
            int draws,
            int losses,
            int total,
            double winRate,
            Integer point,
            Integer currentRank,
            int earnedFc,
            String todayBestTier
    ) {}

    public record MultiDaySummaryDto(
            double avgWinRate,
            double avgDailyWins,
            int totalFc,
            double avgDailyFc
    ) {}

    public record DailyRowDto(
            LocalDate date,
            int wins,
            int draws,
            int losses,
            int total,
            double winRate,
            int earnedFc,
            Integer bestPoint,
            Integer bestRank
    ) {}

    public record StatisticsResponse(
            String nickname,
            LocalDateTime lastUpdated,
            PeriodSummaryDto weeklySummary,
            List<RankingRowDto> todayRankings,
            List<RankingRowDto> weeklyTop10,
            MultiDaySummaryDto last14Days,
            MultiDaySummaryDto last7Days,
            List<DailyRowDto> dailyRows
    ) {}

    public record SearchResponse(
            String queryNickname,
            LocalDate startDate,
            LocalDate endDate,
            PeriodSummaryDto summary,
            List<MatchRowDto> matches
    ) {}

    public record CommandCreateRequest(String nickname, String commandType) {}
    public record CommandAckRequest(String status, String resultMessage, String screenshotBase64) {}
    public record CommandDto(
            Long id,
            String nickname,
            String commandType,
            String status,
            String requestedBy,
            String resultMessage,
            LocalDateTime createdAt,
            LocalDateTime ackedAt
    ) {}

    public record ResetPasswordRequest(String newPassword) {}
    public record ResetPasswordResponse(Long userId, String username, String nickname, String temporaryPassword) {}

    public record AdminUserRowDto(
            Long id,
            String username,
            String nickname,
            String role,
            String approvalStatus,
            String apiKey,
            boolean online,
            boolean running,
            LocalDateTime lastHeartbeatAt,
            LocalDateTime createdAt
    ) {}
}
