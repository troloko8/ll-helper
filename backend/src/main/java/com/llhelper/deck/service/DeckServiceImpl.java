package com.llhelper.deck.service;

import com.llhelper.deck.dto.request.DeckRequest;
import com.llhelper.deck.dto.request.PublicDeckQuery;
import com.llhelper.deck.dto.response.DeckDetailsResponse;
import com.llhelper.deck.dto.response.DeckResponse;
import com.llhelper.deck.dto.response.OwnedDeckListResponse;
import com.llhelper.deck.dto.response.PublicDeckListResponse;
import com.llhelper.deck.dto.response.PublicDeckPageResponse;
import com.llhelper.deck.entity.Deck;
import com.llhelper.deck.mapper.DeckMapper;
import com.llhelper.deck.repository.DeckRepository;
import com.llhelper.common.security.RateLimitAction;
import com.llhelper.common.security.SecurityUtils;
import com.llhelper.common.security.UserRateLimiter;
import com.llhelper.deck.access.DeckAccessPolicy;
import com.llhelper.learning.enums.UserDeckStatus;
import com.llhelper.learning.repository.UserCardProgressRepository;
import com.llhelper.learning.repository.UserDeckProgressRepository;
import com.llhelper.user.model.UsernameSlug;
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityNotFoundException;
import jakarta.persistence.PersistenceContext;
import java.time.Clock;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DeckServiceImpl implements DeckService {

    private final DeckRepository deckRepository;
    private final SecurityUtils securityUtils;
    private final DeckMapper deckMapper;
    private final UserRateLimiter userRateLimiter;
    private final DeckAccessPolicy deckAccessPolicy;
    private final UserDeckProgressRepository userDeckProgressRepository;
    private final UserCardProgressRepository userCardProgressRepository;
    private final Clock clock;

    @PersistenceContext
    private EntityManager entityManager;

    public DeckServiceImpl(
        DeckRepository deckRepository,
        SecurityUtils securityUtils,
        DeckMapper deckMapper,
        UserRateLimiter userRateLimiter,
        DeckAccessPolicy deckAccessPolicy,
        UserDeckProgressRepository userDeckProgressRepository,
        UserCardProgressRepository userCardProgressRepository,
        Clock clock
    ) {
        this.deckRepository = deckRepository;
        this.securityUtils = securityUtils;
        this.deckMapper = deckMapper;
        this.userRateLimiter = userRateLimiter;
        this.deckAccessPolicy = deckAccessPolicy;
        this.userDeckProgressRepository = userDeckProgressRepository;
        this.userCardProgressRepository = userCardProgressRepository;
        this.clock = clock;
    }

    private void validateDeckOwnership(Deck deck) {
        Long currentUserId = securityUtils.getCurrentUserId();
        if (!Objects.equals(deck.getOwner().getId(), currentUserId)) {
            throw new AccessDeniedException("Access denied: not deck owner");
        }
    }



    @Override
    @Transactional
    public DeckResponse create(DeckRequest request) {
        userRateLimiter.checkLimitByEmail(securityUtils.getCurrentUserEmail(), RateLimitAction.DECK_CREATE);

        Deck deck = deckMapper.toEntity(request);
        deck.setIsPublic(request.isPublic() != null ? request.isPublic() : true);
        deck.setOwner(securityUtils.getCurrentUser());
        Deck savedDeck = deckRepository.saveAndFlush(deck);
        entityManager.refresh(savedDeck);
        return deckMapper.toResponse(savedDeck);
    }

    @Override
    @Transactional(readOnly = true)
    public DeckDetailsResponse getById(Long deckId) {
        Deck deck = deckRepository.findWithOwnerById(deckId)
            .orElseThrow(() -> new EntityNotFoundException("Deck not found: " + deckId));
        deckAccessPolicy.validateReadAccess(deck);
        // FIXME check if it's efficient later
        Long currentUserId = securityUtils.getCurrentUserId();
        boolean isEnrolled = userDeckProgressRepository
            .findByUserIdAndDeckId(currentUserId, deckId)
            .filter(progress -> progress.getStatus() == UserDeckStatus.ACTIVE)
            .isPresent();
        return deckMapper.toDetailsResponse(deck, isEnrolled);
    }

    @Override
    @Transactional(readOnly = true)
    public PublicDeckPageResponse getPublicDecks(PublicDeckQuery query) {
        Long currentUserId = securityUtils.getCurrentUserId();
        String escapedSearchTerm = normalizeSearchQuery(query.q());
        Page<DeckRepository.PublicDeckListProjection> publicDeckPage = deckRepository.findPublicDecks(
            currentUserId,
            escapedSearchTerm,
            query.sourceLanguage() == null ? null : query.sourceLanguage().name(),
            query.targetLanguage() == null ? null : query.targetLanguage().name(),
            query.enrolled(),
            query.sort().name(),
            PageRequest.of(query.page(), query.size())
        );
        List<PublicDeckListResponse> publicDecks = publicDeckPage.stream()
            .map(deckMapper::toPublicListResponse)
            .toList();
        return new PublicDeckPageResponse(
            publicDecks,
            publicDeckPage.getNumber(),
            publicDeckPage.getSize(),
            publicDeckPage.getTotalElements(),
            publicDeckPage.getTotalPages(),
            publicDeckPage.hasNext()
        );
    }

    @Override
    @Transactional(readOnly = true)
    public List<PublicDeckListResponse> getCreatorPublicDecks(String username) {
        Long currentUserId = securityUtils.getCurrentUserId();

        return deckRepository.findPublicDecksByOwnerUsername(
            currentUserId,
            UsernameSlug.of(username).value()
        ).stream()
            .map(deckMapper::toPublicListResponse)
            .toList();
    }

    private String normalizeSearchQuery(String query) {
        if (query == null || query.isBlank()) {
            return null;
        }
        String trimmedSearchTerm = query.trim();
        if (trimmedSearchTerm.length() > PublicDeckQuery.MAX_QUERY_LENGTH) {
            throw new IllegalArgumentException(
                "q must not exceed " + PublicDeckQuery.MAX_QUERY_LENGTH + " characters after trimming"
            );
        }
        return trimmedSearchTerm.toLowerCase(Locale.ROOT)
            .replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_");
    }

    @Override
    @Transactional(readOnly = true)
    public List<OwnedDeckListResponse> getCurrentUserDecks() {
        Long currentUserId = securityUtils.getCurrentUserId();
        return deckRepository.findOwnedDecks(currentUserId).stream()
            .map(deckMapper::toOwnedListResponse)
            .toList();
    }

    @Override
    @Transactional
    public DeckResponse update(Long deckId, DeckRequest request) {
        userRateLimiter.checkLimitByEmail(securityUtils.getCurrentUserEmail(), RateLimitAction.DECK_UPDATE);

        Deck deck = deckRepository.findActiveWithOwnerByIdForUpdate(deckId)
            .orElseThrow(() -> new EntityNotFoundException("Deck not found: " + deckId));
        
        validateDeckOwnership(deck);
        
        deckMapper.updateEntity(request, deck);
        Deck savedDeck = deckRepository.saveAndFlush(deck);
        entityManager.refresh(savedDeck);
        return deckMapper.toResponse(savedDeck);
    }

    @Override
    @Transactional
    public void delete(Long deckId) {
        userRateLimiter.checkLimitByEmail(securityUtils.getCurrentUserEmail(), RateLimitAction.DECK_DELETE);

        Deck deck = deckRepository.findActiveWithOwnerByIdForUpdate(deckId)
            .orElseThrow(() -> new EntityNotFoundException("Deck not found: " + deckId));
        
        validateDeckOwnership(deck);
        
        if (userDeckProgressRepository.existsByDeckId(deckId)
                || userCardProgressRepository.existsByCardDeckId(deckId)) {
            deck.setDeletedAt(clock.instant());
            deckRepository.save(deck);
            return;
        }

        deckRepository.delete(deck);
    }
}
