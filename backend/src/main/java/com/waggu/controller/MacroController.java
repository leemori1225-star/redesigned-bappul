package com.waggu.controller;

import com.waggu.dto.ApiDtos;
import com.waggu.entity.PlayerLiveStatus;
import com.waggu.entity.PlayerScreenshot;
import com.waggu.entity.RemoteCommand;
import com.waggu.repository.PlayerLiveStatusRepository;
import com.waggu.repository.PlayerScreenshotRepository;
import com.waggu.repository.RemoteCommandRepository;
import com.waggu.service.AuthService;
import com.waggu.service.StatsService;
import org.springframework.http.HttpStatus;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import java.time.LocalDateTime;
import java.util.List;

@RestController
@RequestMapping("/api")
public class MacroController {

    private final AuthService authService;
    private final StatsService statsService;
    private final RemoteCommandRepository commandRepo;
    private final PlayerLiveStatusRepository liveRepo;
    private final PlayerScreenshotRepository screenshotRepo;

    public MacroController(AuthService authService,
                           StatsService statsService,
                           RemoteCommandRepository commandRepo,
                           PlayerLiveStatusRepository liveRepo,
                           PlayerScreenshotRepository screenshotRepo) {
        this.authService = authService;
        this.statsService = statsService;
        this.commandRepo = commandRepo;
        this.liveRepo = liveRepo;
        this.screenshotRepo = screenshotRepo;
    }

    @PostMapping("/matches")
    @ResponseStatus(HttpStatus.CREATED)
    public ApiDtos.MatchRowDto recordMatch(
            @RequestHeader(value = "X-API-Key", required = false) String apiKey,
            @RequestBody ApiDtos.MatchCreateRequest request
    ) {
        authService.requireMacroApiKeyForNickname(apiKey, request != null ? request.nickname() : null);
        return statsService.recordMatch(request);
    }

    @PostMapping("/live/status")
    public ApiDtos.LiveStatusDto updateLiveStatus(
            @RequestHeader(value = "X-API-Key", required = false) String apiKey,
            @RequestBody ApiDtos.LiveStatusUpdateRequest request
    ) {
        authService.requireMacroApiKeyForNickname(apiKey, request != null ? request.nickname() : null);
        return statsService.updateLiveStatus(request);
    }

    @GetMapping("/commands/pending")
    @Transactional(readOnly = true)
    public List<ApiDtos.CommandDto> pendingCommands(
            @RequestHeader(value = "X-API-Key", required = false) String apiKey,
            @RequestParam String nickname
    ) {
        authService.requireMacroApiKeyForNickname(apiKey, nickname);
        return commandRepo.findByNicknameAndStatusOrderByCreatedAtAsc(nickname.trim(), "PENDING").stream()
                .map(CommandController::toDto)
                .toList();
    }

    @PostMapping("/commands/{id}/ack")
    @Transactional
    public ApiDtos.CommandDto ackCommand(
            @RequestHeader(value = "X-API-Key", required = false) String apiKey,
            @PathVariable Long id,
            @RequestBody(required = false) ApiDtos.CommandAckRequest request
    ) {
        authService.requireMacroApiKey(apiKey);
        RemoteCommand cmd = commandRepo.findById(id)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "명령을 찾을 수 없습니다."));
        authService.requireMacroApiKeyForNickname(apiKey, cmd.getNickname());
        String status = (request != null && request.status() != null && !request.status().isBlank())
                ? request.status().trim().toUpperCase()
                : "ACKED";
        cmd.setStatus(status);
        cmd.setResultMessage(request != null ? request.resultMessage() : null);
        cmd.setAckedAt(LocalDateTime.now());
        final RemoteCommand savedCmd = commandRepo.save(cmd);

        if (request != null && request.screenshotBase64() != null && !request.screenshotBase64().isBlank()) {
            String nick = savedCmd.getNickname();
            LocalDateTime now = LocalDateTime.now();
            screenshotRepo.save(new PlayerScreenshot(nick, request.screenshotBase64(), now));
            PlayerLiveStatus live = liveRepo.findById(nick)
                    .orElseGet(() -> new PlayerLiveStatus(nick));
            live.setLastScreenshotAt(now);
            live.setLastHeartbeatAt(now);
            liveRepo.save(live);
        }
        return CommandController.toDto(savedCmd);
    }
}
