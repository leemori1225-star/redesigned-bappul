package com.waggu.entity;

import jakarta.persistence.*;
import java.time.LocalDateTime;

@Entity
@Table(name = "player_live_status")
public class PlayerLiveStatus {

    @Id
    @Column(length = 60)
    private String nickname;

    @Column(name = "is_running", nullable = false)
    private boolean running = false;

    @Column(name = "status_text", length = 100)
    private String statusText = "대기 중";

    @Column(name = "current_tier", length = 60)
    private String currentTier;

    @Column(name = "current_point")
    private Integer currentPoint;

    @Column(name = "current_rank")
    private Integer currentRank;

    @Column(name = "promotion_points_left")
    private Integer promotionPointsLeft;

    @Column(name = "opp_nickname", length = 60)
    private String oppNickname;

    @Column(name = "opp_point")
    private Integer oppPoint;

    @Column(name = "live_my_score")
    private Integer liveMyScore;

    @Column(name = "live_opp_score")
    private Integer liveOppScore;

    @Column(name = "match_time_text", length = 40)
    private String matchTimeText = "시간 OCR 대기";

    @Column(name = "live_my_scorers_json", columnDefinition = "TEXT")
    private String liveMyScorersJson = "[]";

    @Column(name = "live_opp_scorers_json", columnDefinition = "TEXT")
    private String liveOppScorersJson = "[]";

    @Column(name = "last_screenshot_at")
    private LocalDateTime lastScreenshotAt;

    @Column(name = "last_updated_at")
    private LocalDateTime lastUpdatedAt = LocalDateTime.now();

    @Column(name = "last_heartbeat_at")
    private LocalDateTime lastHeartbeatAt;

    public PlayerLiveStatus() {}

    public PlayerLiveStatus(String nickname) {
        this.nickname = nickname;
        this.lastUpdatedAt = LocalDateTime.now();
    }

    public String getNickname() { return nickname; }
    public void setNickname(String nickname) { this.nickname = nickname; }
    public boolean isRunning() { return running; }
    public void setRunning(boolean running) { this.running = running; }
    public String getStatusText() { return statusText; }
    public void setStatusText(String statusText) { this.statusText = statusText; }
    public String getCurrentTier() { return currentTier; }
    public void setCurrentTier(String currentTier) { this.currentTier = currentTier; }
    public Integer getCurrentPoint() { return currentPoint; }
    public void setCurrentPoint(Integer currentPoint) { this.currentPoint = currentPoint; }
    public Integer getCurrentRank() { return currentRank; }
    public void setCurrentRank(Integer currentRank) { this.currentRank = currentRank; }
    public Integer getPromotionPointsLeft() { return promotionPointsLeft; }
    public void setPromotionPointsLeft(Integer promotionPointsLeft) { this.promotionPointsLeft = promotionPointsLeft; }
    public String getOppNickname() { return oppNickname; }
    public void setOppNickname(String oppNickname) { this.oppNickname = oppNickname; }
    public Integer getOppPoint() { return oppPoint; }
    public void setOppPoint(Integer oppPoint) { this.oppPoint = oppPoint; }
    public Integer getLiveMyScore() { return liveMyScore; }
    public void setLiveMyScore(Integer liveMyScore) { this.liveMyScore = liveMyScore; }
    public Integer getLiveOppScore() { return liveOppScore; }
    public void setLiveOppScore(Integer liveOppScore) { this.liveOppScore = liveOppScore; }
    public String getMatchTimeText() { return matchTimeText; }
    public void setMatchTimeText(String matchTimeText) { this.matchTimeText = matchTimeText; }
    public String getLiveMyScorersJson() { return liveMyScorersJson; }
    public void setLiveMyScorersJson(String liveMyScorersJson) { this.liveMyScorersJson = liveMyScorersJson; }
    public String getLiveOppScorersJson() { return liveOppScorersJson; }
    public void setLiveOppScorersJson(String liveOppScorersJson) { this.liveOppScorersJson = liveOppScorersJson; }
    public LocalDateTime getLastScreenshotAt() { return lastScreenshotAt; }
    public void setLastScreenshotAt(LocalDateTime lastScreenshotAt) { this.lastScreenshotAt = lastScreenshotAt; }
    public LocalDateTime getLastUpdatedAt() { return lastUpdatedAt; }
    public void setLastUpdatedAt(LocalDateTime lastUpdatedAt) { this.lastUpdatedAt = lastUpdatedAt; }
    public LocalDateTime getLastHeartbeatAt() { return lastHeartbeatAt; }
    public void setLastHeartbeatAt(LocalDateTime lastHeartbeatAt) { this.lastHeartbeatAt = lastHeartbeatAt; }
}
