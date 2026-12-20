package com.waggu.repository;

import com.waggu.entity.PlayerLiveStatus;
import org.springframework.data.jpa.repository.JpaRepository;

public interface PlayerLiveStatusRepository extends JpaRepository<PlayerLiveStatus, String> {
}
