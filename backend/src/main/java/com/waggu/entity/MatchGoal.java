package com.waggu.entity;

import jakarta.persistence.*;

@Entity
@Table(name = "match_goals", indexes = {
        @Index(name = "idx_goal_match_side", columnList = "match_id, side")
})
public class MatchGoal {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "match_id", nullable = false)
    private MatchRecord match;

    @Column(nullable = false, length = 3)
    private String side; // MY or OPP

    @Column(name = "minute_text", length = 16)
    private String minuteText;

    @Column(name = "player_name", nullable = false, length = 80)
    private String playerName;

    public MatchGoal() {}

    public MatchGoal(MatchRecord match, String side, String minuteText, String playerName) {
        this.match = match;
        this.side = side;
        this.minuteText = minuteText;
        this.playerName = playerName;
    }

    public Long getId() { return id; }
    public MatchRecord getMatch() { return match; }
    public void setMatch(MatchRecord match) { this.match = match; }
    public String getSide() { return side; }
    public void setSide(String side) { this.side = side; }
    public String getMinuteText() { return minuteText; }
    public void setMinuteText(String minuteText) { this.minuteText = minuteText; }
    public String getPlayerName() { return playerName; }
    public void setPlayerName(String playerName) { this.playerName = playerName; }
}
