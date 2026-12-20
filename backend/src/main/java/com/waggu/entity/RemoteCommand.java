package com.waggu.entity;

import jakarta.persistence.*;
import java.time.LocalDateTime;

@Entity
@Table(name = "remote_commands", indexes = {
        @Index(name = "idx_cmd_nick_status", columnList = "nickname, status")
})
public class RemoteCommand {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 60)
    private String nickname;

    @Column(name = "command_type", nullable = false, length = 30)
    private String commandType; // START, STOP, STOP_AFTER_MATCH, SCREENSHOT

    @Column(nullable = false, length = 20)
    private String status = "PENDING"; // PENDING, ACKED, FAILED

    @Column(name = "requested_by", length = 60)
    private String requestedBy;

    @Column(name = "result_message", length = 255)
    private String resultMessage;

    @Column(name = "created_at", nullable = false)
    private LocalDateTime createdAt = LocalDateTime.now();

    @Column(name = "acked_at")
    private LocalDateTime ackedAt;

    public RemoteCommand() {}

    public RemoteCommand(String nickname, String commandType, String requestedBy) {
        this.nickname = nickname;
        this.commandType = commandType;
        this.requestedBy = requestedBy;
        this.status = "PENDING";
        this.createdAt = LocalDateTime.now();
    }

    public Long getId() { return id; }
    public String getNickname() { return nickname; }
    public void setNickname(String nickname) { this.nickname = nickname; }
    public String getCommandType() { return commandType; }
    public void setCommandType(String commandType) { this.commandType = commandType; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public String getRequestedBy() { return requestedBy; }
    public void setRequestedBy(String requestedBy) { this.requestedBy = requestedBy; }
    public String getResultMessage() { return resultMessage; }
    public void setResultMessage(String resultMessage) { this.resultMessage = resultMessage; }
    public LocalDateTime getCreatedAt() { return createdAt; }
    public void setCreatedAt(LocalDateTime createdAt) { this.createdAt = createdAt; }
    public LocalDateTime getAckedAt() { return ackedAt; }
    public void setAckedAt(LocalDateTime ackedAt) { this.ackedAt = ackedAt; }
}
