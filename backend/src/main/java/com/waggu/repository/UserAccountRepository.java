package com.waggu.repository;

import com.waggu.entity.UserAccount;
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.Optional;

public interface UserAccountRepository extends JpaRepository<UserAccount, Long> {
    Optional<UserAccount> findByUsername(String username);
    Optional<UserAccount> findByNickname(String nickname);
    Optional<UserAccount> findByApiKey(String apiKey);
    boolean existsByUsername(String username);
    boolean existsByNickname(String nickname);
}
