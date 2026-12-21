package com.llhelper.common.security;

import static org.assertj.core.api.Assertions.assertThatNoException;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import com.llhelper.common.exception.RateLimitExceededException;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class UserRateLimiterTest {

    private static final String EMAIL = "user@example.com";
    private static final RateLimitAction ACTION = RateLimitAction.AUTH_LOGIN;

    private UserRateLimiter rateLimiter;

    @BeforeEach
    void setUp() {
        rateLimiter = new UserRateLimiter();
    }

    @Test
    void checkLimitByEmail_shouldAllowRequests_whenWithinLimit() {
        for (int i = 0; i < ACTION.maxRequests(); i++) {
            assertThatNoException()
                .isThrownBy(() -> rateLimiter.checkLimitByEmail(EMAIL, ACTION));
        }
    }

    @Test
    void checkLimitByEmail_shouldThrow_whenLimitIsExceeded() {
        for (int i = 0; i < ACTION.maxRequests(); i++) {
            rateLimiter.checkLimitByEmail(EMAIL, ACTION);
        }

        assertThatThrownBy(() -> rateLimiter.checkLimitByEmail(EMAIL, ACTION))
            .isInstanceOf(RateLimitExceededException.class)
            .hasMessageContaining("rate limit exceeded");
    }

    @Test
    void checkLimitByEmail_shouldAllowRequest_whenAnotherUserReachedLimit() {
        // Exhaust limit for user1
        for (int i = 0; i < ACTION.maxRequests(); i++) {
            rateLimiter.checkLimitByEmail("user1@example.com", ACTION);
        }

        // user2 should still be allowed
        assertThatNoException()
            .isThrownBy(() -> rateLimiter.checkLimitByEmail("user2@example.com", ACTION));
    }

    @Test
    void checkLimitByEmail_shouldAllowRequest_whenAnotherActionReachedLimit() {
        // Exhaust AUTH_LOGIN limit
        for (int i = 0; i < ACTION.maxRequests(); i++) {
            rateLimiter.checkLimitByEmail(EMAIL, ACTION);
        }

        // PROFILE_UPDATE should still be allowed (separate bucket)
        assertThatNoException()
            .isThrownBy(() -> rateLimiter.checkLimitByEmail(EMAIL, RateLimitAction.PROFILE_UPDATE));
    }
}
