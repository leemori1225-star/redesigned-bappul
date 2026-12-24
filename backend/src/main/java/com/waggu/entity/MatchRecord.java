package com.waggu.entity;

import jakarta.persistence.*;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "match_records", indexes = {
        @Index(name = "idx_match_nick_played", columnList = "nickname, played_at"),
        @Index(name = "idx_match_date", columnList = "match_date"),
        @Index(name = "idx_match_nick_date", columnList = "nickname, match_date")
})
public class MatchRecord {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 60)
    private String nickname;

    @Column(name = "opponent_nickname", length = 60)
    private String opponentNickname;

    @Column(nullable = false, length = 1)
    private String result; // W, D, L

    @Column(name = "my_score", nullable = false)
    private Integer myScore = 0;

    @Column(name = "opp_score", nullable = false)
    private Integer oppScore = 0;

    @Column(name = "is_pk", nullable = false)
    private boolean pk = false;

    @Column(name = "pk_my_score")
    private Integer pkMyScore;

    @Column(name = "pk_opp_score")
    private Integer pkOppScore;

    @Column(length = 60)
    private String tier;

    @Column(name = "point_after")
    private Integer pointAfter;

    @Column(name = "point_delta")
    private Integer pointDelta;

    @Column(name = "rank_after")
    private Integer rankAfter;

    @Column(name = "rank_delta")
    private Integer rankDelta;

    @Column(name = "promotion_points_left")
    private Integer promotionPointsLeft;

    @Column(name = "earned_fc", nullable = false)
    private Integer earnedFc = 0;

    @Column(name = "played_at", nullable = false)
    private LocalDateTime playedAt = LocalDateTime.now();

    @Column(name = "match_date", nullable = false)
    private LocalDate matchDate = LocalDate.now();

    @OneToMany(mappedBy = "match", cascade = CascadeType.ALL, orphanRemoval = true, fetch = FetchType.LAZY)
    private List<MatchGoal> goals = new ArrayList<>();

    public MatchRecord() {}

    public Long getId() { return id; }
    public String getNickname() { return nickname; }
    public void setNickname(String nickname) { this.nickname = nickname; }
    public String getOpponentNickname() { return opponentNickname; }
    public void setOpponentNickname(String opponentNickname) { this.opponentNickname = opponentNickname; }
    public String getResult() { return result; }
    public void setResult(String result) { this.result = result; }
    public Integer getMyScore() { return myScore; }
    public void setMyScore(Integer myScore) { this.myScore = myScore; }
    public Integer getOppScore() { return oppScore; }
    public void setOppScore(Integer oppScore) { this.oppScore = oppScore; }
    public boolean isPk() { return pk; }
    public void setPk(boolean pk) { this.pk = pk; }
    public Integer getPkMyScore() { return pkMyScore; }
    public void setPkMyScore(Integer pkMyScore) { this.pkMyScore = pkMyScore; }
    public Integer getPkOppScore() { return pkOppScore; }
    public void setPkOppScore(Integer pkOppScore) { this.pkOppScore = pkOppScore; }
    public String getTier() { return tier; }
    public void setTier(String tier) { this.tier = tier; }
    public Integer getPointAfter() { return pointAfter; }
    public void setPointAfter(Integer pointAfter) { this.pointAfter = pointAfter; }
    public Integer getPointDelta() { return pointDelta; }
    public void setPointDelta(Integer pointDelta) { this.pointDelta = pointDelta; }
    public Integer getRankAfter() { return rankAfter; }
    public void setRankAfter(Integer rankAfter) { this.rankAfter = rankAfter; }
    public Integer getRankDelta() { return rankDelta; }
    public void setRankDelta(Integer rankDelta) { this.rankDelta = rankDelta; }
    public Integer getPromotionPointsLeft() { return promotionPointsLeft; }
    public void setPromotionPointsLeft(Integer promotionPointsLeft) { this.promotionPointsLeft = promotionPointsLeft; }
    public Integer getEarnedFc() { return earnedFc; }
    public void setEarnedFc(Integer earnedFc) { this.earnedFc = earnedFc; }
    public LocalDateTime getPlayedAt() { return playedAt; }
    public void setPlayedAt(LocalDateTime playedAt) { this.playedAt = playedAt; }
    public LocalDate getMatchDate() { return matchDate; }
    public void setMatchDate(LocalDate matchDate) { this.matchDate = matchDate; }
    public List<MatchGoal> getGoals() { return goals; }
    public void setGoals(List<MatchGoal> goals) { this.goals = goals; }
}
