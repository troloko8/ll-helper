package com.llhelper.card.service;

import com.llhelper.card.dto.request.BulkCardGenerateRequest;
import com.llhelper.card.dto.request.CardRequest;
import com.llhelper.card.dto.request.GenerateCardRequest;
import com.llhelper.card.dto.response.BulkCardGenerationResponse;
import com.llhelper.card.dto.response.CardDetailsResponse;
import com.llhelper.card.dto.response.CardResponse;
import java.util.List;

public interface CardService {
    CardResponse create(Long deckId, CardRequest request);
    CardResponse generate(GenerateCardRequest request);
    BulkCardGenerationResponse createBulk(BulkCardGenerateRequest request);
    CardDetailsResponse getById(Long cardId);
    List<CardResponse> getPublicCards();
    CardResponse update(Long cardId, CardRequest request);
    void delete(Long cardId);
}
