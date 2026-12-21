package com.llhelper.user.service;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import com.llhelper.auth.entity.AuthUser;
import com.llhelper.auth.repository.AuthRepository;
import com.llhelper.common.security.SecurityUtils;
import com.llhelper.common.security.UserRateLimiter;
import com.llhelper.user.dto.request.CreateUserRequest;
import com.llhelper.user.dto.request.UpdateUserRequest;
import com.llhelper.user.dto.response.UserResponse;
import com.llhelper.user.entity.User;
import com.llhelper.user.mapper.UserMapper;
import com.llhelper.user.model.InvalidUsernameSlugException;
import com.llhelper.user.model.UsernameSlug;
import com.llhelper.user.repository.UserRepository;
import jakarta.persistence.EntityNotFoundException;
import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.security.access.AccessDeniedException;

@ExtendWith(MockitoExtension.class)
class UserServiceImplTest {

    private static final Long SELF_ID = 1L;
    private static final Long AUTH_USER_ID = 3L;
    private static final String USER_EMAIL = "user@example.com";
    private static final Long OTHER_USER_ID = 2L;

    @Mock
    private UserRepository userRepository;

    @Mock
    private AuthRepository authRepository;

    @Mock
    private UserMapper userMapper;

    @Mock
    private SecurityUtils securityUtils;

    @Mock
    private UserRateLimiter userRateLimiter;

    private UserServiceImpl userService;

    @BeforeEach
    void setUp() {
        userService = new UserServiceImpl(userRepository, authRepository, userMapper, securityUtils, userRateLimiter);
    }

    private static User userWithId(Long id) {
        User user = new User();
        user.setId(id);
        return user;
    }

    private static UpdateUserRequest updateUserRequest() {
        return new UpdateUserRequest("First", "Last", "en", "ru", null, "en");
    }

    private static CreateUserRequest createUserRequest(String username) {
        return new CreateUserRequest("First", "Last", username, "en", "ru", null, "en");
    }

    @Test
    void getCurrentUser_shouldReturnResponse_whenProfileExists() {
        AuthUser authUser = new AuthUser();
        authUser.setId(AUTH_USER_ID);
        User user = userWithId(SELF_ID);
        UserResponse expectedResponse = new UserResponse(
            SELF_ID, "username", "First", "Last", "en", "ru", null, "en", null, null
        );
        when(authRepository.findByEmail(USER_EMAIL)).thenReturn(Optional.of(authUser));
        when(userRepository.findByAuthUserId(AUTH_USER_ID)).thenReturn(Optional.of(user));
        when(userMapper.toResponse(user)).thenReturn(expectedResponse);

        UserResponse actualResponse = userService.getCurrentUser(USER_EMAIL);

        assertThat(actualResponse).isEqualTo(expectedResponse);
    }

    @Test
    void getCurrentUser_shouldThrowNotFound_whenProfileDoesNotExist() {
        AuthUser authUser = new AuthUser();
        authUser.setId(AUTH_USER_ID);
        when(authRepository.findByEmail(USER_EMAIL)).thenReturn(Optional.of(authUser));
        when(userRepository.findByAuthUserId(AUTH_USER_ID)).thenReturn(Optional.empty());

        assertThatThrownBy(() -> userService.getCurrentUser(USER_EMAIL))
            .isInstanceOf(EntityNotFoundException.class)
            .hasMessage("User not found for authUserId: " + AUTH_USER_ID);

        verify(userRepository, never()).save(org.mockito.ArgumentMatchers.any(User.class));
    }

    @Test
    void getUserByUsername_shouldUseCanonicalLookupValue() {
        User user = userWithId(SELF_ID);
        UserResponse expectedResponse = new UserResponse(
            SELF_ID, "polyglot-reader", "First", "Last", "en", "ru", null, "en", null, null
        );
        when(userRepository.findByUsername("polyglot-reader")).thenReturn(Optional.of(user));
        when(userMapper.toResponse(user)).thenReturn(expectedResponse);

        UserResponse actualResponse = userService.getUserByUsername("polyglot-reader");

        assertThat(actualResponse).isEqualTo(expectedResponse);
    }

    @Test
    void getUserByUsername_shouldRejectNonCanonicalLookupValue() {
        assertThatThrownBy(() -> userService.getUserByUsername("POLYGLOT-READER"))
            .isInstanceOf(InvalidUsernameSlugException.class)
            .hasMessage(UsernameSlug.VALIDATION_MESSAGE);

        verifyNoInteractions(userRepository);
    }

    @Test
    void createUser_shouldPersistCanonicalUsername_whenRawValueIsCompatible() {
        CreateUserRequest request = createUserRequest("  Jane_Doe  ");
        AuthUser authUser = new AuthUser();
        authUser.setId(AUTH_USER_ID);
        User user = new User();
        UserResponse expectedResponse = new UserResponse(
            SELF_ID, "jane_doe", "First", "Last", "en", "ru", null, "en", null, null
        );
        when(authRepository.findByEmail(USER_EMAIL)).thenReturn(Optional.of(authUser));
        when(userRepository.findByAuthUserId(AUTH_USER_ID)).thenReturn(Optional.empty());
        when(userRepository.findByUsername("jane_doe")).thenReturn(Optional.empty());
        when(userMapper.toEntity(request)).thenReturn(user);
        when(userRepository.save(user)).thenReturn(user);
        when(userMapper.toResponse(user)).thenReturn(expectedResponse);

        UserResponse actualResponse = userService.createUser(USER_EMAIL, request);

        assertThat(actualResponse).isEqualTo(expectedResponse);
        assertThat(user.getUsername()).isEqualTo("jane_doe");
        assertThat(user.getAuthUser()).isSameAs(authUser);
        verify(userRepository).findByUsername("jane_doe");
        verify(userRepository).save(user);
    }

    @Test
    void createUser_shouldRejectUsernameBeforeRepositoryAccess_whenRawValueIsIncompatible() {
        CreateUserRequest request = createUserRequest("jane.doe");

        assertThatThrownBy(() -> userService.createUser(USER_EMAIL, request))
            .isInstanceOf(InvalidUsernameSlugException.class)
            .hasMessage(UsernameSlug.VALIDATION_MESSAGE);

        verifyNoInteractions(authRepository, userRepository, userMapper);
    }

    @Test
    void update_shouldThrowForbidden_whenUserIsNotSelf() {
        User user = userWithId(SELF_ID);
        when(securityUtils.getCurrentUserEmail()).thenReturn("attacker@example.com");
        when(userRepository.findById(SELF_ID)).thenReturn(Optional.of(user));
        when(securityUtils.getCurrentUserId()).thenReturn(OTHER_USER_ID);

        assertThatThrownBy(() -> userService.updateUser(SELF_ID, updateUserRequest()))
            .isInstanceOf(AccessDeniedException.class)
            .hasMessageContaining("not user owner");

        verify(userRepository, never()).save(user);
    }

    @Test
    void delete_shouldThrowForbidden_whenUserIsNotSelf() {
        User user = userWithId(SELF_ID);
        when(userRepository.findById(SELF_ID)).thenReturn(Optional.of(user));
        when(securityUtils.getCurrentUserId()).thenReturn(OTHER_USER_ID);

        assertThatThrownBy(() -> userService.deleteUser(SELF_ID))
            .isInstanceOf(AccessDeniedException.class)
            .hasMessageContaining("not user owner");

        verify(userRepository, never()).deleteById(SELF_ID);
    }

    @Test
    void update_shouldSucceed_whenUserIsSelf() {
        User user = userWithId(SELF_ID);
        UpdateUserRequest request = updateUserRequest();
        UserResponse expectedResponse = new UserResponse(
            SELF_ID, "username", request.firstName(), request.lastName(),
            request.nativeLanguage(), request.targetLanguage(), request.avatarUrl(), request.uiLanguage(), null, null
        );
        when(securityUtils.getCurrentUserEmail()).thenReturn("self@example.com");
        when(userRepository.findById(SELF_ID)).thenReturn(Optional.of(user));
        when(securityUtils.getCurrentUserId()).thenReturn(SELF_ID);
        when(userRepository.save(user)).thenReturn(user);
        when(userMapper.toResponse(user)).thenReturn(expectedResponse);

        UserResponse actualResponse = userService.updateUser(SELF_ID, request);

        assertThat(actualResponse).isEqualTo(expectedResponse);
        verify(userMapper).updateEntity(request, user);
        verify(userRepository).save(user);
    }

    @Test
    void delete_shouldSucceed_whenUserIsSelf() {
        User user = userWithId(SELF_ID);
        when(userRepository.findById(SELF_ID)).thenReturn(Optional.of(user));
        when(securityUtils.getCurrentUserId()).thenReturn(SELF_ID);

        userService.deleteUser(SELF_ID);

        verify(userRepository).deleteById(SELF_ID);
    }
}
