package com.waggu.controller;

import com.waggu.dto.ApiDtos;
import com.waggu.entity.UserAccount;
import com.waggu.service.AuthService;
import com.waggu.service.StatsService;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.web.bind.annotation.*;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api")
public class DashboardController {

    private final StatsService statsService;
    private final AuthService authService;

    public DashboardController(StatsService statsService, AuthService authService) {
        this.statsService = statsService;
        this.authService = authService;
    }

    @GetMapping("/health")
    public Map<String, Object> health() {
        return Map.of("status", "UP", "timestamp", LocalDateTime.now().toString());
    }

    @GetMapping("/players")
    public List<String> players(@RequestHeader(value = "Authorization", required = false) String auth) {
        authService.requireUser(auth);
        return statsService.getAllNicknames();
    }

    @GetMapping("/dashboard")
    public ApiDtos.DashboardResponse dashboard(
            @RequestHeader(value = "Authorization", required = false) String auth,
            @RequestParam(required = false) String nickname
    ) {
        UserAccount user = authService.requireUser(auth);
        String target = (nickname == null || nickname.isBlank()) ? user.getNickname() : nickname;
        return statsService.getDashboard(target);
    }

    @GetMapping("/statistics")
    public ApiDtos.StatisticsResponse statistics(
            @RequestHeader(value = "Authorization", required = false) String auth,
            @RequestParam(required = false) String nickname
    ) {
        UserAccount user = authService.requireUser(auth);
        String target = (nickname == null || nickname.isBlank()) ? user.getNickname() : nickname;
        return statsService.getStatistics(target);
    }

    @GetMapping("/live/screenshot")
    public ApiDtos.ScreenshotDto liveScreenshot(
            @RequestHeader(value = "Authorization", required = false) String auth,
            @RequestParam(required = false) String nickname
    ) {
        UserAccount user = authService.requireUser(auth);
        String target = (nickname == null || nickname.isBlank()) ? user.getNickname() : nickname;
        return statsService.getScreenshot(target);
    }

    @GetMapping("/search")
    public ApiDtos.SearchResponse search(
            @RequestHeader(value = "Authorization", required = false) String auth,
            @RequestParam(required = false) String nickname,
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate startDate,
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE) LocalDate endDate
    ) {
        authService.requireUser(auth);
        return statsService.search(nickname, startDate, endDate);
    }
}
