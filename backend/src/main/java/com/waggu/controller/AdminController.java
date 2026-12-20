package com.waggu.controller;

import com.waggu.config.PasswordUtil;
import com.waggu.dto.ApiDtos;
import com.waggu.entity.PlayerLiveStatus;
import com.waggu.entity.UserAccount;
import com.waggu.repository.PlayerLiveStatusRepository;
import com.waggu.repository.UserAccountRepository;
import com.waggu.repository.UserSessionRepository;
import com.waggu.service.AuthService;
import org.springframework.http.HttpStatus;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import java.security.SecureRandom;
import java.time.Duration;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.stream.Collectors;

@RestController
@RequestMapping("/api/admin")
public class AdminController {

    private static final String TEMP_PW_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghjkmnpqrstuvwxyz23456789";
    private static final SecureRandom SECURE_RANDOM = new SecureRandom();

    private final AuthService authService;
    private final UserAccountRepository userRepo;
    private final UserSessionRepository sessionRepo;
    private final PlayerLiveStatusRepository liveRepo;

    public AdminController(AuthService authService,
                           UserAccountRepository userRepo,
                           UserSessionRepository sessionRepo,
                           PlayerLiveStatusRepository liveRepo) {
        this.authService = authService;
        this.userRepo = userRepo;
        this.sessionRepo = sessionRepo;
        this.liveRepo = liveRepo;
    }

    @GetMapping("/users")
    @Transactional(readOnly = true)
    public List<ApiDtos.AdminUserRowDto> listUsers(
            @RequestHeader(value = "Authorization", required = false) String auth
    ) {
        authService.requireAdmin(auth);
        Map<String, PlayerLiveStatus> liveMap = liveRepo.findAll().stream()
                .collect(Collectors.toMap(PlayerLiveStatus::getNickname, l -> l));

        return userRepo.findAll().stream()
                .sorted((a, b) -> {
                    int pa = "PENDING".equalsIgnoreCase(a.getApprovalStatus()) ? 0 : 1;
                    int pb = "PENDING".equalsIgnoreCase(b.getApprovalStatus()) ? 0 : 1;
                    if (pa != pb) return Integer.compare(pa, pb);
                    return a.getId().compareTo(b.getId());
                })
                .map(u -> {
                    PlayerLiveStatus live = liveMap.get(u.getNickname());
                    boolean online = live != null && live.getLastHeartbeatAt() != null
                            && Duration.between(live.getLastHeartbeatAt(), LocalDateTime.now()).toMinutes() <= 3;
                    boolean running = live != null && live.isRunning();
                    LocalDateTime hb = live != null ? live.getLastHeartbeatAt() : null;
                    return new ApiDtos.AdminUserRowDto(
                            u.getId(), u.getUsername(), u.getNickname(), u.getRole(),
                            u.getApprovalStatus(), u.getApiKey(), online, running, hb, u.getCreatedAt()
                    );
                }).toList();
    }

    @PostMapping("/users/{id}/rotate-key")
    @Transactional
    public ApiDtos.AuthUserDto rotateKey(
            @RequestHeader(value = "Authorization", required = false) String auth,
            @PathVariable Long id
    ) {
        authService.requireAdmin(auth);
        UserAccount u = userRepo.findById(id)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "사용자를 찾을 수 없습니다."));
        u.setApiKey("wk_" + UUID.randomUUID().toString().replace("-", ""));
        return authService.toDto(userRepo.save(u));
    }

    @PostMapping("/users/{id}/reset-password")
    @Transactional
    public ApiDtos.ResetPasswordResponse resetPassword(
            @RequestHeader(value = "Authorization", required = false) String auth,
            @PathVariable Long id,
            @RequestBody(required = false) ApiDtos.ResetPasswordRequest request
    ) {
        authService.requireAdmin(auth);
        UserAccount u = userRepo.findById(id)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "사용자를 찾을 수 없습니다."));

        String tempPw;
        if (request != null && request.newPassword() != null && !request.newPassword().isBlank()) {
            tempPw = request.newPassword().trim();
            if (tempPw.length() < 4) {
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "새 비밀번호는 4자 이상이어야 합니다.");
            }
        } else {
            tempPw = generateTemporaryPassword();
        }

        u.setPasswordHash(PasswordUtil.hash(tempPw));
        userRepo.save(u);
        sessionRepo.deleteByUser_Id(u.getId());

        return new ApiDtos.ResetPasswordResponse(u.getId(), u.getUsername(), u.getNickname(), tempPw);
    }

    private String generateTemporaryPassword() {
        StringBuilder sb = new StringBuilder("wg-");
        for (int i = 0; i < 8; i++) {
            sb.append(TEMP_PW_CHARS.charAt(SECURE_RANDOM.nextInt(TEMP_PW_CHARS.length())));
        }
        return sb.toString();
    }

    @PatchMapping("/users/{id}/approval")
    @Transactional
    public ApiDtos.AuthUserDto updateApproval(
            @RequestHeader(value = "Authorization", required = false) String auth,
            @PathVariable Long id,
            @RequestBody Map<String, String> body
    ) {
        authService.requireAdmin(auth);
        String status = body.getOrDefault("status", "APPROVED").trim().toUpperCase();
        if (!status.equals("PENDING") && !status.equals("APPROVED") && !status.equals("REJECTED")) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "status는 PENDING, APPROVED, REJECTED 중 하나여야 합니다.");
        }
        UserAccount u = userRepo.findById(id)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "사용자를 찾을 수 없습니다."));
        u.setApprovalStatus(status);
        return authService.toDto(userRepo.save(u));
    }

    @PatchMapping("/users/{id}/role")
    @Transactional
    public ApiDtos.AuthUserDto updateRole(
            @RequestHeader(value = "Authorization", required = false) String auth,
            @PathVariable Long id,
            @RequestBody Map<String, String> body
    ) {
        authService.requireAdmin(auth);
        String role = body.getOrDefault("role", "USER").trim().toUpperCase();
        if (!role.equals("USER") && !role.equals("ADMIN")) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "role은 USER 또는 ADMIN이어야 합니다.");
        }
        UserAccount u = userRepo.findById(id)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "사용자를 찾을 수 없습니다."));
        u.setRole(role);
        return authService.toDto(userRepo.save(u));
    }
}
