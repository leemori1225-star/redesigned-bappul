package com.waggu.service;

import java.util.List;

public final class TierRankUtil {
    private static final List<String> TIER_ORDER = List.of(
            "아마추어3", "아마추어2", "아마추어1",
            "세미프로3", "세미프로2", "세미프로1",
            "프로3", "프로2", "프로1",
            "월드클래스3", "월드클래스2", "월드클래스1",
            "마스터3", "마스터2", "마스터1",
            "챌린져3", "챌린져2", "챌린져1",
            "슈퍼챌린져",
            "챔피언스",
            "슈퍼챔피언스"
    );

    private TierRankUtil() {}

    public static String normalizeTier(String raw) {
        if (raw == null || raw.isBlank()) {
            return null;
        }
        String clean = raw.replace("티어:", "").trim();
        String compact = clean.replace(" ", "");
        if (compact.isEmpty() || compact.equals("측정중") || compact.equals("미확인")) {
            return null;
        }
        if (clean.equals("챔피언스")) return "챔피언스 감독";
        if (clean.equals("슈퍼챔피언스")) return "슈퍼챔피언스 감독";
        return clean;
    }

    public static int tierScore(String tier) {
        if (tier == null || tier.isBlank()) return -1;
        String base = tier.replace("부감독", "").replace("감독", "").replace(" ", "");
        for (int i = TIER_ORDER.size() - 1; i >= 0; i--) {
            if (base.contains(TIER_ORDER.get(i))) {
                return i;
            }
        }
        return -1;
    }

    public static String higherTier(String a, String b) {
        if (a == null || a.isBlank()) return b;
        if (b == null || b.isBlank()) return a;
        return tierScore(a) >= tierScore(b) ? a : b;
    }

    public static String lowerTier(String a, String b) {
        if (a == null || a.isBlank()) return b;
        if (b == null || b.isBlank()) return a;
        int sa = tierScore(a);
        int sb = tierScore(b);
        if (sa < 0) return b;
        if (sb < 0) return a;
        return sa <= sb ? a : b;
    }
}
