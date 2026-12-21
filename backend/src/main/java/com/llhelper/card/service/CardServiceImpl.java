package com.llhelper.card.service;

import com.llhelper.ai.config.AiProperties;
import com.llhelper.ai.dto.AiCardData;
import com.llhelper.ai.exception.AiServiceException;
import com.llhelper.ai.service.AiCardGenerationService;
import com.llhelper.card.dto.request.BulkCardGenerateRequest;
import com.llhelper.card.dto.request.CardRequest;
import com.llhelper.card.dto.request.GenerateCardRequest;
import com.llhelper.card.dto.response.BulkCardGenerationFailure;
import com.llhelper.card.dto.response.BulkCardGenerationFailureCode;
import com.llhelper.card.dto.response.BulkCardGenerationResponse;
import com.llhelper.card.dto.response.CardDetailsResponse;
import com.llhelper.card.dto.response.CardResponse;
import com.llhelper.card.entity.Card;
import com.llhelper.card.mapper.CardMapper;
import com.llhelper.card.repository.CardRepository;
import com.llhelper.common.exception.RateLimitExceededException;
import com.llhelper.common.security.RateLimitAction;
import com.llhelper.common.security.SecurityUtils;
import com.llhelper.common.security.UserRateLimiter;
import com.llhelper.deck.access.DeckAccessPolicy;
import com.llhelper.deck.entity.Deck;
import com.llhelper.deck.repository.DeckRepository;
import com.llhelper.learning.repository.UserCardProgressRepository;
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityNotFoundException;
import jakarta.persistence.PersistenceContext;
import java.time.Clock;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import lombok.extern.slf4j.Slf4j;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Slf4j
@Service
public class CardServiceImpl implements CardService {

    private final CardRepository cardRepository;
    private final DeckRepository deckRepository;
    private final AiCardGenerationService aiCardGenerationService;
    private final SecurityUtils securityUtils;
    private final CardMapper cardMapper;
    private final UserRateLimiter userRateLimiter;
    private final AiProperties aiProperties;
    private final DeckAccessPolicy deckAccessPolicy;
    private final NewCardProgressProvisioner newCardProgressProvisioner;
    private final UserCardProgressRepository userCardProgressRepository;
    private final Clock clock;

    @PersistenceContext
    private EntityManager entityManager;

    // FIXME maybe better lombok in future
    public CardServiceImpl(
        CardRepository cardRepository,
        DeckRepository deckRepository,
        AiCardGenerationService aiCardGenerationService,
        SecurityUtils securityUtils,
        CardMapper cardMapper,
        UserRateLimiter userRateLimiter,
        AiProperties aiProperties,
        DeckAccessPolicy deckAccessPolicy,
        NewCardProgressProvisioner newCardProgressProvisioner,
        UserCardProgressRepository userCardProgressRepository,
        Clock clock
    ) {
        this.cardRepository = cardRepository;
        this.deckRepository = deckRepository;
        this.aiCardGenerationService = aiCardGenerationService;
        this.securityUtils = securityUtils;
        this.cardMapper = cardMapper;
        this.userRateLimiter = userRateLimiter;
        this.aiProperties = aiProperties;
        this.deckAccessPolicy = deckAccessPolicy;
        this.newCardProgressProvisioner = newCardProgressProvisioner;
        this.userCardProgressRepository = userCardProgressRepository;
        this.clock = clock;
    }

    private void validateDeckOwnership(Deck deck) {
        Long currentUserId = securityUtils.getCurrentUserId();
        if (!Objects.equals(deck.getOwner().getId(), currentUserId)) {
            throw new AccessDeniedException("Access denied: not deck owner");
        }
    }

    private void validateBulkSize(BulkCardGenerateRequest request) {
        int maxBulkSize = aiProperties.getMaxBulkSize();
        if (request.titles().size() > maxBulkSize) {
            throw new IllegalArgumentException(
                "Bulk size exceeds limit: " + request.titles().size() + " > " + maxBulkSize);
        }
    }

    private void validateGeneratedTranslation(AiCardData aiData) {
        if (aiData.translation() == null || aiData.translation().isBlank()) {
            throw new AiServiceException("Generated card has no translation");
        }
    }

    @Override
    @Transactional
    public CardResponse create(Long deckId, CardRequest request) {
        String currentUserEmail = securityUtils.getCurrentUserEmail();
        userRateLimiter.checkLimitByEmail(currentUserEmail, RateLimitAction.CARD_CREATE);

        Deck deck = deckRepository.findActiveWithOwnerByIdForUpdate(deckId)
            .orElseThrow(() -> new EntityNotFoundException("Deck not found: " + deckId));

        validateDeckOwnership(deck);

        Card card = cardMapper.toEntity(request);

        card.setDeck(deck);
        return saveNewCard(card);
    }

    @Override
    @Transactional
    public CardResponse generate(GenerateCardRequest request) {
        userRateLimiter.checkLimitByEmail(securityUtils.getCurrentUserEmail(), RateLimitAction.CARD_CREATE);

        Deck deck = deckRepository.findWithOwnerById(request.deckId())
            .orElseThrow(() -> new EntityNotFoundException("Deck not found: " + request.deckId()));
        validateDeckOwnership(deck);

        AiCardData aiData = aiCardGenerationService.generateCardData(
            request.title(), deck.getSourceLanguage(), deck.getTargetLanguage());

        validateGeneratedTranslation(aiData);

        Deck lockedDeck = deckRepository.findActiveWithOwnerByIdForUpdate(request.deckId())
            .orElseThrow(() -> new EntityNotFoundException("Deck not found: " + request.deckId()));
        validateDeckOwnership(lockedDeck);

        return saveNewCard(cardMapper.fromAiData(request.title(), aiData, lockedDeck));
    }

    private CardResponse saveNewCard(Card card) {
        Card saved = persistCard(card);
        newCardProgressProvisioner.provisionForActiveEnrollments(saved.getDeckId(), saved.getId());
        return cardMapper.toResponse(saved);
    }

    private CardResponse saveUpdatedCard(Card card) {
        return cardMapper.toResponse(persistCard(card));
    }

    private Card persistCard(Card card) {
        String definition = card.getDefinition();
        String translation = card.getTranslation();
        card.setDefinition(definition == null || definition.isBlank() ? null : definition.trim());
        card.setTranslation(translation == null || translation.isBlank() ? null : translation.trim());

        Card saved = cardRepository.saveAndFlush(card);
        entityManager.refresh(saved);
        return saved;
    }

    @Override
    @Transactional
    public BulkCardGenerationResponse createBulk(BulkCardGenerateRequest request) {
        String currentUserEmail = securityUtils.getCurrentUserEmail();
        userRateLimiter.checkLimitByEmail(currentUserEmail, RateLimitAction.CARD_BULK_GENERATE);

        validateBulkSize(request);

        Deck deck = deckRepository.findWithOwnerById(request.deckId())
            .orElseThrow(() -> new EntityNotFoundException("Deck not found: " + request.deckId()));

        validateDeckOwnership(deck);

        List<GeneratedCardCandidate> generatedCandidates = new ArrayList<>();
        List<BulkCardGenerationFailure> generationFailures = new ArrayList<>();

        List<String> titles = request.titles();
        for (int inputIndex = 0; inputIndex < titles.size(); inputIndex++) {
            String title = titles.get(inputIndex);
            AiCardData aiData;

            try {
                aiData = aiCardGenerationService.generateCardData(
                    title,
                    deck.getSourceLanguage(),
                    deck.getTargetLanguage()
                );
                validateGeneratedTranslation(aiData);
            } catch (AiServiceException | RateLimitExceededException e) {
                generationFailures.add(toBulkFailure(inputIndex, title, e));
                log.debug("Failed to generate card for title='{}' in deckId={}", title, deck.getId(), e);
                continue;
            }

            generatedCandidates.add(new GeneratedCardCandidate(title, aiData));
        }

        List<CardResponse> createdCards = new ArrayList<>();
        if (!generatedCandidates.isEmpty()) {
            Deck lockedDeck = deckRepository.findActiveWithOwnerByIdForUpdate(request.deckId())
                .orElseThrow(() -> new EntityNotFoundException("Deck not found: " + request.deckId()));
            validateDeckOwnership(lockedDeck);
            generatedCandidates.stream()
                .map(candidate -> cardMapper.fromAiData(
                    candidate.title(), candidate.aiData(), lockedDeck
                ))
                .map(this::saveNewCard)
                .forEach(createdCards::add);
        }

        if (!generationFailures.isEmpty()) {
            log.warn("Bulk generation completed. Created: {}, Failed: {}. Failed titles: {}",
                createdCards.size(), generationFailures.size(), generationFailures.stream()
                    .map(BulkCardGenerationFailure::title)
                    .toList());
        }

        return new BulkCardGenerationResponse(createdCards, generationFailures);
    }

    private BulkCardGenerationFailure toBulkFailure(
        int inputIndex,
        String title,
        RuntimeException exception
    ) {
        if (exception instanceof RateLimitExceededException) {
            return new BulkCardGenerationFailure(
                inputIndex,
                title,
                BulkCardGenerationFailureCode.AI_RATE_LIMITED,
                "AI request limit reached. Try again later.",
                true
            );
        }

        if ("Generated card has no translation".equals(exception.getMessage())) {
            return new BulkCardGenerationFailure(
                inputIndex,
                title,
                BulkCardGenerationFailureCode.INVALID_AI_TRANSLATION,
                "AI could not generate a valid translation.",
                true
            );
        }

        return new BulkCardGenerationFailure(
            inputIndex,
            title,
            BulkCardGenerationFailureCode.AI_GENERATION_FAILED,
            "AI could not generate a valid card.",
            true
        );
    }

    @Override
    @Transactional(readOnly = true)
    public CardDetailsResponse getById(Long cardId) {
        Card card = cardRepository.findById(cardId)
            .orElseThrow(() -> new EntityNotFoundException("Card not found: " + cardId));

        Deck deck = deckRepository.findWithOwnerById(card.getDeckId())
            .orElseThrow(() -> new EntityNotFoundException("Deck not found: " + card.getDeckId()));
        deckAccessPolicy.validateReadAccess(deck);

        return cardMapper.toDetailsResponse(card, deck.getOwner().getId());
    }

    @Override
    @Transactional(readOnly = true)
    public List<CardResponse> getPublicCards() {
        return cardRepository.findAllByDeckIsPublicTrue().stream()
            .map(cardMapper::toResponse)
            .toList();
    }

    @Override
    @Transactional
    public CardResponse update(Long cardId, CardRequest request) {
        userRateLimiter.checkLimitByEmail(securityUtils.getCurrentUserEmail(), RateLimitAction.CARD_UPDATE);

        Card foundCard = cardRepository.findById(cardId)
            .orElseThrow(() -> new EntityNotFoundException("Card not found: " + cardId));

        Deck deck = deckRepository.findActiveWithOwnerByIdForUpdate(foundCard.getDeckId())
            .orElseThrow(() -> new EntityNotFoundException("Deck not found: " + foundCard.getDeckId()));
        validateDeckOwnership(deck);

        Card lockedCard = cardRepository.findActiveByIdForUpdate(cardId)
            .orElseThrow(() -> new EntityNotFoundException("Card not found: " + cardId));

        cardMapper.updateEntity(request, lockedCard);
        return saveUpdatedCard(lockedCard);
    }

    @Override
    @Transactional
    public void delete(Long cardId) {
        userRateLimiter.checkLimitByEmail(securityUtils.getCurrentUserEmail(), RateLimitAction.CARD_DELETE);

        Card foundCard = cardRepository.findById(cardId)
            .orElseThrow(() -> new EntityNotFoundException("Card not found: " + cardId));

        Deck deck = deckRepository.findActiveWithOwnerByIdForUpdate(foundCard.getDeckId())
            .orElseThrow(() -> new EntityNotFoundException("Deck not found: " + foundCard.getDeckId()));
        validateDeckOwnership(deck);

        Card lockedCard = cardRepository.findActiveByIdForUpdate(cardId)
            .orElseThrow(() -> new EntityNotFoundException("Card not found: " + cardId));

        if (userCardProgressRepository.existsByCardId(cardId)) {
            lockedCard.setDeletedAt(clock.instant());
            cardRepository.save(lockedCard);
            return;
        }

        cardRepository.delete(lockedCard);
    }

    private record GeneratedCardCandidate(String title, AiCardData aiData) {}
}
