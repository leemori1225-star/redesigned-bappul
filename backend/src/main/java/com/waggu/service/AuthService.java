package com.waggu.service;

import com.waggu.config.PasswordUtil;
import com.waggu.dto.ApiDtos;
import com.waggu.entity.UserAccount;
import com.waggu.entity.UserSession;
import com.waggu.repository.UserAccountRepository;
import com.waggu.repository.UserSessionRepository;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

import java.time.LocalDateTime;
import java.util.Optional;
import java.util.UUID;

@Service
public class AuthService {

    private final UserAccountRepository userRepo;
    private final UserSessionRepository sessionRepo;

    @Value("${app.api-key:waggu-local-api-key-change-me}")
    private String globalApiKey;

    public AuthService(UserAccountRepository userRepo, UserSessionRepository sessionRepo) {
        this.userRepo = userRepo;
        this.sessionRepo = sessionRepo;
    }

    @Transactional
    public ApiDtos.RegisterResponse register(ApiDtos.RegisterRequest req) {
        if (req == null || isBlank(req.username()) || isBlank(req.password())
                || isBlank(req.passwordConfirm()) || isBlank(req.nickname())) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "아이디, 패스워드, 패스워드 확인, 닉네임을 모두 입력해주세요.");
        }
        if (!req.password().equals(req.passwordConfirm())) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "패스워드와 패스워드 확인이 일치하지 않습니다.");
        }
        if (req.password().length() < 4) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "패스워드는 4자 이상 입력해주세요.");
        }
        String username = req.username().trim();
        String nickname = req.nickname().trim();
        if (userRepo.existsByUsername(username)) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "이미 사용 중인 아이디입니다.");
        }
        if (userRepo.existsByNickname(nickname)) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "이미 사용 중인 닉네임입니다.");
        }
        String apiKey = "wk_" + UUID.randomUUID().toString().replace("-", "");
        UserAccount user = new UserAccount(
                username,
                PasswordUtil.hash(req.password()),
                nickname,
                "USER",
                "PENDING",
                apiKey
        );
        user = userRepo.save(user);
        return new ApiDtos.RegisterResponse(
                "회원가입 신청이 완료되었습니다. 관리자 승인 후 로그인할 수 있습니다.",
                user.getUsername(),
                user.getNickname(),
                user.getApprovalStatus()
        );
    }

    @Transactional
    public ApiDtos.AuthResponse login(ApiDtos.LoginRequest req) {
        if (req == null || isBlank(req.username()) || isBlank(req.password())) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "아이디와 비밀번호를 입력해주세요.");
        }
        UserAccount user = userRepo.findByUsername(req.username().trim())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED, "아이디 또는 비밀번호가 올바르지 않습니다."));
        if (!PasswordUtil.verify(req.password(), user.getPasswordHash())) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "아이디 또는 비밀번호가 올바르지 않습니다.");
        }
        String status = user.getApprovalStatus();
        if ("PENDING".equalsIgnoreCase(status)) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "관리자 승인 대기 중인 계정입니다. 승인 후 로그인해주세요.");
        }
        if ("REJECTED".equalsIgnoreCase(status)) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "가입이 거절된 계정입니다. 관리자에게 문의해주세요.");
        }
        return createSession(user);
    }

    @Transactional
    public void logout(String bearerHeader) {
        extractBearer(bearerHeader).ifPresent(sessionRepo::deleteById);
    }

    public Optional<UserAccount> resolveUser(String bearerHeader) {
        return extractBearer(bearerHeader)
                .flatMap(token -> sessionRepo.findByTokenAndExpiresAtAfter(token, LocalDateTime.now()))
                .map(UserSession::getUser);
    }

    public UserAccount requireUser(String bearerHeader) {
        UserAccount user = resolveUser(bearerHeader)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED, "로그인이 필요합니다."));
        if (!"APPROVED".equalsIgnoreCase(user.getApprovalStatus())) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "관리자 승인된 계정만 이용할 수 있습니다.");
        }
        return user;
    }

    public UserAccount requireAdmin(String bearerHeader) {
        UserAccount user = requireUser(bearerHeader);
        if (!"ADMIN".equalsIgnoreCase(user.getRole())) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "관리자 권한이 필요합니다.");
        }
        return user;
    }

    public void requireMacroApiKey(String apiKeyHeader) {
        requireMacroApiKeyForNickname(apiKeyHeader, null);
    }

    public UserAccount requireMacroApiKeyForNickname(String apiKeyHeader, String nickname) {
        if (isBlank(apiKeyHeader)) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "X-API-Key 헤더가 필요합니다.");
        }
        String key = apiKeyHeader.trim();
        if (key.equals(globalApiKey)) {
            return null;
        }
        UserAccount owner = userRepo.findByApiKey(key)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED, "유효하지 않은 API Key입니다."));
        if (!"APPROVED".equalsIgnoreCase(owner.getApprovalStatus())) {
            throw new ResponseStatusException(HttpStatus.FORBIDDEN, "관리자 승인되지 않은 계정의 API Key입니다.");
        }
        if (!isBlank(nickname) && !owner.getNickname().equalsIgnoreCase(nickname.trim())) {
            throw new ResponseStatusException(
                    HttpStatus.FORBIDDEN,
                    "API Key 소유자(" + owner.getNickname() + ")와 요청 닉네임(" + nickname.trim() + ")이 일치하지 않습니다."
            );
        }
        return owner;
    }

    private ApiDtos.AuthResponse createSession(UserAccount user) {
        String token = UUID.randomUUID().toString().replace("-", "") + UUID.randomUUID().toString().replace("-", "");
        UserSession session = new UserSession(token, user, LocalDateTime.now().plusDays(14));
        sessionRepo.save(session);
        return new ApiDtos.AuthResponse(token, toDto(user));
    }

    public ApiDtos.AuthUserDto toDto(UserAccount u) {
        return new ApiDtos.AuthUserDto(
                u.getId(), u.getUsername(), u.getNickname(),
                u.getRole(), u.getApprovalStatus(), u.getApiKey()
        );
    }

    private Optional<String> extractBearer(String header) {
        if (header == null || !header.startsWith("Bearer ")) return Optional.empty();
        String token = header.substring(7).trim();
        return token.isEmpty() ? Optional.empty() : Optional.of(token);
    }

    private boolean isBlank(String s) {
        return s == null || s.trim().isEmpty();
    }
}
