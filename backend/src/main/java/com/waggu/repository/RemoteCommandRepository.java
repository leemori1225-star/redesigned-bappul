package com.waggu.repository;

import com.waggu.entity.RemoteCommand;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.List;

public interface RemoteCommandRepository extends JpaRepository<RemoteCommand, Long> {
    List<RemoteCommand> findByNicknameAndStatusOrderByCreatedAtAsc(String nickname, String status);
    List<RemoteCommand> findTop20ByNicknameOrderByCreatedAtDesc(String nickname);
}
