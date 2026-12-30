package com.waggu.repository;

import com.waggu.entity.MatchGoal;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.Collection;
import java.util.List;

public interface MatchGoalRepository extends JpaRepository<MatchGoal, Long> {

    @Query("SELECT g FROM MatchGoal g WHERE g.match.id IN :matchIds AND g.side = 'MY' ORDER BY g.id ASC")
    List<MatchGoal> findMyGoalsByMatchIds(@Param("matchIds") Collection<Long> matchIds);
}
