package com.waggu.repository;

import com.waggu.entity.MatchRecord;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;

public interface MatchRecordRepository extends JpaRepository<MatchRecord, Long> {

    Optional<MatchRecord> findTopByNicknameOrderByPlayedAtDesc(String nickname);

    List<MatchRecord> findTop2ByNicknameOrderByPlayedAtDesc(String nickname);

    List<MatchRecord> findByNicknameAndMatchDateOrderByPlayedAtDesc(String nickname, LocalDate matchDate);

    List<MatchRecord> findByNicknameAndMatchDateBetweenOrderByPlayedAtDesc(String nickname, LocalDate start, LocalDate end);

    List<MatchRecord> findByNicknameOrderByPlayedAtDesc(String nickname, Pageable pageable);

    List<MatchRecord> findByMatchDateOrderByPlayedAtDesc(LocalDate matchDate);

    List<MatchRecord> findByMatchDateBetweenOrderByPlayedAtDesc(LocalDate start, LocalDate end);

    @Query("SELECT DISTINCT m.nickname FROM MatchRecord m ORDER BY m.nickname ASC")
    List<String> findDistinctNicknames();

    @Query("SELECT m FROM MatchRecord m WHERE (:nickname IS NULL OR LOWER(m.nickname) LIKE LOWER(CONCAT('%', :nickname, '%')) OR LOWER(COALESCE(m.opponentNickname, '')) LIKE LOWER(CONCAT('%', :nickname, '%'))) AND m.matchDate BETWEEN :start AND :end ORDER BY m.playedAt DESC")
    List<MatchRecord> searchMatches(@Param("nickname") String nickname, @Param("start") LocalDate start, @Param("end") LocalDate end, Pageable pageable);
}
