package com.waggu.controller;

import com.waggu.dto.ApiDtos;
import com.waggu.entity.RemoteCommand;
import com.waggu.entity.UserAccount;
import com.waggu.repository.RemoteCommandRepository;
import com.waggu.service.AuthService;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import java.util.List;
import java.util.Set;

@RestController
@RequestMapping("/api/commands")
public class CommandController {

    private static final Set<String> ALLOWED_TYPES = Set.of("START", "STOP", "STOP_AFTER_MATCH", "SCREENSHOT");

    private final RemoteCommandRepository commandRepo;
    private final AuthService authService;

    @Value("${app.remote.require-auth:true}")
    private boolean requireAuth;

    public CommandController(RemoteCommandRepository commandRepo, AuthService authService) {
        this.commandRepo = commandRepo;
        this.authService = authService;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    @Transactional
    public ApiDtos.CommandDto createCommand(
            @RequestHeader(value = "Authorization", required = false) String auth,
            @RequestBody ApiDtos.CommandCreateRequest request
    ) {
        if (request == null || request.commandType() == null || request.nickname() == null || request.nickname().isBlank()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "nickname과 commandType이 필요합니다.");
        }
        String type = request.commandType().trim().toUpperCase();
        if (!ALLOWED_TYPES.contains(type)) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "지원하지 않는 명령입니다: " + type);
        }
        UserAccount user = authService.requireUser(auth);
        RemoteCommand cmd = commandRepo.save(new RemoteCommand(request.nickname().trim(), type, user.getUsername()));
        return toDto(cmd);
    }

    @GetMapping
    @Transactional(readOnly = true)
    public List<ApiDtos.CommandDto> recentCommands(
            @RequestHeader(value = "Authorization", required = false) String auth,
            @RequestParam String nickname
    ) {
        authService.requireUser(auth);
        return commandRepo.findTop20ByNicknameOrderByCreatedAtDesc(nickname.trim()).stream()
                .map(CommandController::toDto)
                .toList();
    }

    public static ApiDtos.CommandDto toDto(RemoteCommand c) {
        return new ApiDtos.CommandDto(
                c.getId(), c.getNickname(), c.getCommandType(), c.getStatus(),
                c.getRequestedBy(), c.getResultMessage(), c.getCreatedAt(), c.getAckedAt()
        );
    }
}
