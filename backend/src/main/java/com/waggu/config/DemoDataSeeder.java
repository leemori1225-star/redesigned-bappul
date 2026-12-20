package com.waggu.config;

import com.waggu.entity.MatchGoal;
import com.waggu.entity.MatchRecord;
import com.waggu.entity.PlayerLiveStatus;
import com.waggu.entity.UserAccount;
import com.waggu.repository.MatchRecordRepository;
import com.waggu.repository.PlayerLiveStatusRepository;
import com.waggu.repository.UserAccountRepository;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.context.event.ApplicationReadyEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;
import org.springframework.transaction.support.TransactionTemplate;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Random;

@Component
public class DemoDataSeeder {

    private static final Logger log = LoggerFactory.getLogger(DemoDataSeeder.class);

    private final UserAccountRepository userRepo;
    private final PlayerLiveStatusRepository liveRepo;
    private final MatchRecordRepository matchRepo;
    private final TransactionTemplate txTemplate;

    @Value("${app.seed.enabled:true}")
    private boolean seedEnabled;

    @Value("${app.admin.username:admin}")
    private String adminUsername;

    @Value("${app.admin.password:admin1234!}")
    private String adminPassword;

    @Value("${app.admin.nickname:와꾸대장밥풀}")
    private String adminNickname;

    @Value("${app.api-key:waggu-local-api-key-change-me}")
    private String defaultApiKey;

    public DemoDataSeeder(UserAccountRepository userRepo,
                          PlayerLiveStatusRepository liveRepo,
                          MatchRecordRepository matchRepo,
                          TransactionTemplate txTemplate) {
        this.userRepo = userRepo;
        this.liveRepo = liveRepo;
        this.matchRepo = matchRepo;
        this.txTemplate = txTemplate;
    }

    @EventListener(ApplicationReadyEvent.class)
    public void seedOnReady() {
        log.info("DemoDataSeeder starting (seedEnabled={}, adminUsername={})", seedEnabled, adminUsername);
        try {
            txTemplate.executeWithoutResult(status -> runSeed());
            log.info("DemoDataSeeder finished (users={}, matches={})", userRepo.count(), matchRepo.count());
        } catch (Exception e) {
            log.error("DemoDataSeeder failed", e);
        }
    }

    private void runSeed() {
        userRepo.findByUsername(adminUsername).ifPresentOrElse(existing -> {
            if (!"APPROVED".equalsIgnoreCase(existing.getApprovalStatus())) {
                existing.setApprovalStatus("APPROVED");
                userRepo.save(existing);
            }
        }, () -> userRepo.save(new UserAccount(
                adminUsername,
                PasswordUtil.hash(adminPassword),
                adminNickname,
                "ADMIN",
                "APPROVED",
                defaultApiKey
        )));

        if (!seedEnabled || matchRepo.count() > 0) {
            return;
        }

        Random rnd = new Random(42);
        LocalDate today = LocalDate.now();
        LocalDateTime now = LocalDateTime.now();

        List<String> myPlayers = List.of("엘링 홀란", "손흥민", "킬리안 음바페", "주드 벨링엄", "케빈 더브라위너", "호나우두");
        List<String> oppPlayers = List.of("사뮈엘 에토", "뤼트 굴리트", "티에리 앙리", "비니시우스", "페드리");
        List<String> opps = List.of("PY089", "FC서울장인", "리버풀KOP", "강남감독", "슈챔가즈아", "택티션99", "맨시티원툴", "골결마스터");

        // Primary player live snapshot matching main.png
        PlayerLiveStatus mainLive = new PlayerLiveStatus(adminNickname);
        mainLive.setRunning(true);
        mainLive.setStatusText("게임 중");
        mainLive.setCurrentTier("챔피언스 감독");
        mainLive.setCurrentPoint(4140);
        mainLive.setCurrentRank(1842);
        mainLive.setOppNickname("PY089");
        mainLive.setLiveMyScore(1);
        mainLive.setLiveOppScore(1);
        mainLive.setMatchTimeText("시간 OCR 대기");
        mainLive.setLiveMyScorersJson("[{\"minute\":\"7'\",\"playerName\":\"엘링 홀란\"}]");
        mainLive.setLiveOppScorersJson("[{\"minute\":\"39'\",\"playerName\":\"사뮈엘 에토\"}]");
        mainLive.setLastUpdatedAt(now);
        mainLive.setLastHeartbeatAt(now);
        liveRepo.save(mainLive);

        // Seed 14 days of history for primary user (including today's recent matches)
        int point = 4080;
        int rank = 2050;
        for (int dayOffset = 13; dayOffset >= 0; dayOffset--) {
            LocalDate date = today.minusDays(dayOffset);
            int games = (dayOffset == 0) ? 14 : (8 + rnd.nextInt(7));
            for (int g = 0; g < games; g++) {
                int hour = (dayOffset == 0) ? Math.max(0, now.getHour() - (games - g)) : (1 + (g * 22 / games));
                int minute = rnd.nextInt(60);
                LocalDateTime playedAt = date.atTime(Math.min(hour, 23), minute);

                int roll = rnd.nextInt(100);
                String result = roll < 52 ? "W" : (roll < 62 ? "D" : "L");
                int myS, oppS;
                boolean isPk = false;
                Integer pkMy = null, pkOpp = null;

                if ("W".equals(result)) {
                    myS = 1 + rnd.nextInt(4);
                    oppS = rnd.nextInt(myS);
                } else if ("L".equals(result)) {
                    oppS = 1 + rnd.nextInt(4);
                    myS = rnd.nextInt(oppS);
                } else {
                    myS = rnd.nextInt(3);
                    oppS = myS;
                }
                int ptDelta = "W".equals(result) ? (12 + rnd.nextInt(8)) : ("L".equals(result) ? -(11 + rnd.nextInt(7)) : 0);
                int rkDelta = ptDelta * 3;
                point = Math.max(3000, point + ptDelta);
                rank = Math.max(100, rank - rkDelta);

                MatchRecord m = new MatchRecord();
                m.setNickname(adminNickname);
                m.setOpponentNickname(opps.get(rnd.nextInt(opps.size())));
                m.setResult(result);
                m.setMyScore(myS);
                m.setOppScore(oppS);
                m.setPk(isPk);
                m.setPkMyScore(pkMy);
                m.setPkOppScore(pkOpp);
                m.setTier("챔피언스 감독");
                m.setPointAfter(point);
                m.setPointDelta(ptDelta);
                m.setRankAfter(rank);
                m.setRankDelta(rkDelta);
                m.setEarnedFc("W".equals(result) ? 15 : 0);
                m.setPlayedAt(playedAt);
                m.setMatchDate(date);

                for (int s = 0; s < myS; s++) {
                    m.getGoals().add(new MatchGoal(m, "MY", (5 + rnd.nextInt(85)) + "'", myPlayers.get(rnd.nextInt(myPlayers.size()))));
                }
                for (int s = 0; s < oppS; s++) {
                    m.getGoals().add(new MatchGoal(m, "OPP", (5 + rnd.nextInt(85)) + "'", oppPlayers.get(rnd.nextInt(oppPlayers.size()))));
                }
                matchRepo.save(m);
            }
        }
        mainLive.setCurrentPoint(point);
        mainLive.setCurrentRank(rank);
        liveRepo.save(mainLive);

        // Seed ranking players matching tab2_1.png & tab2_2.png
        Object[][] peers = new Object[][]{
                {"와꾸대장룰루", 1, 0, 0, 3149, null, true},
                {"와꾸대장엘지", 51, 2, 31, 4274, 1459, true},
                {"와꾸대장지뉴", 39, 1, 29, 4265, 1665, true},
                {"와꾸대장윤도", 40, 6, 32, 4262, 1710, true},
                {"와꾸대장론소", 40, 6, 33, 4200, null, true},
                {"와꾸대장코롱", 42, 5, 36, 4195, null, true},
                {"와꾸대장바조", 37, 2, 35, 4326, 686, true},
                {"와꾸대장알라", 41, 5, 39, 3605, null, true},
                {"와꾸대장덕배", 38, 3, 38, 4118, null, true},
                {"와꾸대장파머", 37, 4, 38, 4067, null, true},
                {"와꾸대장찐득", 27, 1, 30, 4154, null, true},
                {"와꾸대장히피", 38, 5, 47, 2770, null, true}
        };

        for (Object[] p : peers) {
            String nick = (String) p[0];
            int w = (int) p[1];
            int d = (int) p[2];
            int l = (int) p[3];
            int pt = (int) p[4];
            Integer rk = (Integer) p[5];
            boolean online = (boolean) p[6];

            PlayerLiveStatus ls = new PlayerLiveStatus(nick);
            ls.setRunning(online);
            ls.setStatusText(online ? "게임 중" : "대기 중");
            ls.setCurrentTier("챔피언스 감독");
            ls.setCurrentPoint(pt);
            ls.setCurrentRank(rk);
            ls.setLastUpdatedAt(now);
            ls.setLastHeartbeatAt(online ? now : now.minusMinutes(15));
            liveRepo.save(ls);

            int total = w + d + l;
            for (int i = 0; i < total; i++) {
                String res = i < w ? "W" : (i < w + d ? "D" : "L");
                MatchRecord m = new MatchRecord();
                m.setNickname(nick);
                m.setOpponentNickname(opps.get(rnd.nextInt(opps.size())));
                m.setResult(res);
                m.setMyScore("W".equals(res) ? 2 : ("D".equals(res) ? 1 : 0));
                m.setOppScore("W".equals(res) ? 1 : ("D".equals(res) ? 1 : 2));
                m.setTier("챔피언스 감독");
                m.setPointAfter(pt);
                m.setPointDelta("W".equals(res) ? 15 : ("L".equals(res) ? -14 : 0));
                m.setRankAfter(rk);
                m.setEarnedFc("W".equals(res) ? 15 : 0);
                LocalDateTime played = today.atTime(rnd.nextInt(Math.max(1, now.getHour() + 1)), rnd.nextInt(60));
                m.setPlayedAt(played);
                m.setMatchDate(today);
                matchRepo.save(m);
            }
        }
    }
}
