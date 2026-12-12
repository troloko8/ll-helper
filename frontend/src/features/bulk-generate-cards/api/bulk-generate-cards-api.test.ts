import { HttpResponse, http } from 'msw'
import { waitFor } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { deckApi } from '@/entities/deck'
import { learningApi } from '@/entities/learning'
import { createApiTestStore, server } from '@/shared/lib/test'
import { bulkGenerateCardsApi } from './bulk-generate-cards-api'

describe('bulkGenerateCardsApi cache invalidation', () => {
    it('refreshes Created, Progress, and Study after a partial bulk result', async () => {
        let ownedDeckRequests = 0
        let learningDeckRequests = 0
        let progressRequests = 0
        let studyRequests = 0
        let cardCount = 0
        server.use(
            http.get('http://localhost/api/v1/decks/mine', () => {
                ownedDeckRequests += 1
                return HttpResponse.json([
                    {
                        id: 73,
                        title: 'Travel Japanese',
                        sourceLanguage: 'EN',
                        targetLanguage: 'JA',
                        isPublic: true,
                        cardCount,
                    },
                ])
            }),
            http.get('http://localhost/api/v1/learning/decks', () => {
                learningDeckRequests += 1
                return HttpResponse.json([
                    {
                        deckId: 73,
                        title: 'Travel Japanese',
                        sourceLanguage: 'EN',
                        targetLanguage: 'JA',
                        enrolledAt: '2026-09-28T10:00:00Z',
                        lastStudiedAt: null,
                        progress: { masteredCount: 0, totalCount: cardCount },
                    },
                ])
            }),
            http.get('http://localhost/api/v1/learning/progress', () => {
                progressRequests += 1
                return HttpResponse.json([
                    {
                        deckId: 73,
                        title: 'Travel Japanese',
                        sourceLanguage: 'EN',
                        targetLanguage: 'JA',
                        cardsByStatus: {
                            newCount: cardCount,
                            learningCount: 0,
                            reviewingCount: 0,
                            masteredCount: 0,
                        },
                        totalCards: cardCount,
                    },
                ])
            }),
            http.get('http://localhost/api/v1/decks/73/study', () => {
                studyRequests += 1
                return HttpResponse.json({
                    deckId: 73,
                    deckTitle: 'Travel Japanese',
                    cards: Array.from({ length: cardCount }, (_, index) => ({
                        id: index + 1,
                        title: `Card ${index + 1}`,
                        definition: 'Generated definition.',
                        synonyms: [],
                        examples: [],
                        translation: 'перевод',
                        progress: {
                            status: 'NEW',
                            timesSeen: 0,
                            timesCorrect: 0,
                            timesWrong: 0,
                            correctStreak: 0,
                        },
                    })),
                })
            }),
            http.post(
                'http://localhost/api/v1/card-generations/bulk',
                async ({ request }) => {
                    const body = (await request.json()) as { titles: string[] }
                    const created = body.titles
                        .slice(0, 1)
                        .map((title, index) => ({
                            id: index + 1,
                            deckId: 73,
                            title,
                            definition: 'Generated definition.',
                            synonyms: [],
                            examples: [],
                            translation: 'перевод',
                            createdAt: '2026-09-28T10:00:00Z',
                            updatedAt: '2026-09-28T10:00:00Z',
                        }))
                    cardCount = created.length
                    return HttpResponse.json(
                        {
                            created,
                            failed: [
                                {
                                    inputIndex: 1,
                                    title: body.titles[1],
                                    code: 'INVALID_AI_TRANSLATION',
                                    message: 'AI response was invalid.',
                                    retryable: true,
                                },
                            ],
                        },
                        { status: 201 },
                    )
                },
            ),
        )
        const store = createApiTestStore()
        const ownedDecksSubscription = store.dispatch(
            deckApi.endpoints.getOwnedDecks.initiate(),
        )
        const learningDecksSubscription = store.dispatch(
            learningApi.endpoints.getLearningDecks.initiate(),
        )
        const progressSubscription = store.dispatch(
            learningApi.endpoints.getLearningProgress.initiate(),
        )
        const studySubscription = store.dispatch(
            learningApi.endpoints.getStudySession.initiate(73),
        )
        await Promise.all([
            ownedDecksSubscription.unwrap(),
            learningDecksSubscription.unwrap(),
            progressSubscription.unwrap(),
            studySubscription.unwrap(),
        ])

        await store
            .dispatch(
                bulkGenerateCardsApi.endpoints.generateCardsBulk.initiate({
                    deckId: 73,
                    titles: ['Voyage', 'Trip'],
                }),
            )
            .unwrap()

        await waitFor(() => {
            expect(
                deckApi.endpoints.getOwnedDecks.select()(store.getState())
                    .data?.[0]?.cardCount,
            ).toBe(1)
            expect(
                learningApi.endpoints.getLearningProgress.select()(
                    store.getState(),
                ).data?.[0]?.totalCards,
            ).toBe(1)
            expect(
                learningApi.endpoints.getStudySession.select(73)(
                    store.getState(),
                ).data?.cards,
            ).toHaveLength(1)
        })
        expect(ownedDeckRequests).toBe(2)
        expect(learningDeckRequests).toBe(2)
        expect(progressRequests).toBe(2)
        expect(studyRequests).toBe(2)

        ownedDecksSubscription.unsubscribe()
        learningDecksSubscription.unsubscribe()
        progressSubscription.unsubscribe()
        studySubscription.unsubscribe()
    })
})
