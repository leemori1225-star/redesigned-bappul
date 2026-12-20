package com.waggu.entity;

import jakarta.persistence.*;
import java.time.LocalDateTime;

@Entity
@Table(name = "player_screenshots")
public class PlayerScreenshot {

    @Id
    @Column(length = 60)
    private String nickname;

    @Column(name = "image_data", columnDefinition = "TEXT")
    private String imageData;

    @Column(name = "captured_at")
    private LocalDateTime capturedAt;

    public PlayerScreenshot() {}

    public PlayerScreenshot(String nickname, String imageData, LocalDateTime capturedAt) {
        this.nickname = nickname;
        this.imageData = imageData;
        this.capturedAt = capturedAt;
    }

    public String getNickname() { return nickname; }
    public void setNickname(String nickname) { this.nickname = nickname; }
    public String getImageData() { return imageData; }
    public void setImageData(String imageData) { this.imageData = imageData; }
    public LocalDateTime getCapturedAt() { return capturedAt; }
    public void setCapturedAt(LocalDateTime capturedAt) { this.capturedAt = capturedAt; }
}
