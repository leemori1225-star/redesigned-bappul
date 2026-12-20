package com.waggu.controller;

import com.waggu.dto.ApiDtos;
import com.waggu.entity.UserAccount;
import com.waggu.service.AuthService;
import org.springframework.web.bind.annotation.*;

import java.util.Map;

@RestController
@RequestMapping("/api/auth")
public class AuthController {

    private final AuthService authService;

    public AuthController(AuthService authService) {
        this.authService = authService;
    }

    @PostMapping("/register")
    public ApiDtos.RegisterResponse register(@RequestBody ApiDtos.RegisterRequest request) {
        return authService.register(request);
    }

    @PostMapping("/login")
    public ApiDtos.AuthResponse login(@RequestBody ApiDtos.LoginRequest request) {
        return authService.login(request);
    }

    @PostMapping("/logout")
    public Map<String, Object> logout(@RequestHeader(value = "Authorization", required = false) String auth) {
        authService.logout(auth);
        return Map.of("ok", true);
    }

    @GetMapping("/me")
    public ApiDtos.AuthUserDto me(@RequestHeader(value = "Authorization", required = false) String auth) {
        UserAccount user = authService.requireUser(auth);
        return authService.toDto(user);
    }
}
