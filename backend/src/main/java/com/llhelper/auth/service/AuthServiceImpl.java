package com.llhelper.auth.service;

import com.llhelper.auth.dto.request.LoginRequest;
import com.llhelper.auth.dto.request.RegisterRequest;
import com.llhelper.auth.dto.response.AuthResponse;
import com.llhelper.auth.entity.AuthUser;
import com.llhelper.auth.repository.AuthRepository;
import com.llhelper.common.security.JwtService;
import com.llhelper.common.security.RateLimitAction;
import com.llhelper.common.security.UserRateLimiter;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;

import java.util.Collections;

@Service
public class AuthServiceImpl implements AuthService {

    private final AuthRepository authRepository;
    private final PasswordEncoder passwordEncoder;
    private final JwtService jwtService;
    private final UserRateLimiter userRateLimiter;

    public AuthServiceImpl(
        AuthRepository authRepository,
        PasswordEncoder passwordEncoder,
        JwtService jwtService,
        UserRateLimiter userRateLimiter
    ) {
        this.authRepository = authRepository;
        this.passwordEncoder = passwordEncoder;
        this.jwtService = jwtService;
        this.userRateLimiter = userRateLimiter;
    }

    @Override
    public AuthResponse login(LoginRequest request) {
        userRateLimiter.checkLimitByEmail(request.email(), RateLimitAction.AUTH_LOGIN);

        AuthUser authUser = authRepository.findByEmail(request.email())
                .orElseThrow(() -> new BadCredentialsException("Invalid email or password"));

        if (!passwordEncoder.matches(request.password(), authUser.getPasswordHash())) {
            throw new BadCredentialsException("Invalid email or password");
        }

        UserDetails userDetails = toUserDetails(authUser);
        String token = jwtService.generateToken(userDetails);
        return new AuthResponse(token);
    }

    @Override
    public AuthResponse register(RegisterRequest request) {
        // TODO: Email-based rate limiting for register is weak — attacker can use different emails.
        // Level 2: Replace with IP-based rate limiting (e.g., 10 req/10min per IP).
        // See IMPROVEMENTS.md and RateLimitAction.AUTH_REGISTER.
        userRateLimiter.checkLimitByEmail(request.email(), RateLimitAction.AUTH_REGISTER);

        if (authRepository.findByEmail(request.email()).isPresent()) {
            throw new IllegalStateException("Email already registered");
        }

        AuthUser newAuthUser = new AuthUser();
        newAuthUser.setEmail(request.email());
        newAuthUser.setPasswordHash(passwordEncoder.encode(request.password()));

        AuthUser savedAuthUser = authRepository.save(newAuthUser);

        UserDetails userDetails = toUserDetails(savedAuthUser);
        String token = jwtService.generateToken(userDetails);
        return new AuthResponse(token);
    }

    private UserDetails toUserDetails(AuthUser authUser) {
        return new User(
                authUser.getEmail(),
                authUser.getPasswordHash(),
                Collections.emptyList()
        );
    }
}
