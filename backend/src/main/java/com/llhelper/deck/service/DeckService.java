package com.llhelper.deck.service;

import com.llhelper.deck.dto.request.DeckRequest;
import com.llhelper.deck.dto.request.PublicDeckQuery;
import com.llhelper.deck.dto.response.DeckDetailsResponse;
import com.llhelper.deck.dto.response.DeckResponse;
import com.llhelper.deck.dto.response.OwnedDeckListResponse;
import com.llhelper.deck.dto.response.PublicDeckListResponse;
import com.llhelper.deck.dto.response.PublicDeckPageResponse;
import java.util.List;

public interface DeckService {
    DeckResponse create(DeckRequest request);
    DeckDetailsResponse getById(Long deckId);
    PublicDeckPageResponse getPublicDecks(PublicDeckQuery query);
    List<PublicDeckListResponse> getCreatorPublicDecks(String username);
    List<OwnedDeckListResponse> getCurrentUserDecks();
    DeckResponse update(Long deckId, DeckRequest request);
    void delete(Long deckId);
}
