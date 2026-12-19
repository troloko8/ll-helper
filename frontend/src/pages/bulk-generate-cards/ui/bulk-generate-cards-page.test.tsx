import { Route, Routes, useLocation, useParams } from 'react-router-dom'
import { HttpResponse, http } from 'msw'
import { act, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it } from 'vitest'
import { renderWithProviders } from '@/app/test'
import type { CardResponseDto } from '@/entities/card'
import type { DeckDetailsResponseDto } from '@/entities/deck'
import type { UserResponseDto } from '@/entities/user'
import { getBulkResultsReturnPath } from '@/features/bulk-generate-cards'
import { baseApi, setToken } from '@/shared/api'
import { server } from '@/shared/lib/test'
import { BulkGenerateCardsPage } from './bulk-generate-cards-page'

const currentUser: UserResponseDto = {
    id: 42,
    username: 'learner',
    firstName: 'Test',
    lastName: 'Learner',
    nativeLanguage: 'en',
    targetLanguage: 'es',
    avatarUrl: null,
    uiLanguage: 'en',
    createdAt: '2026-09-01T10:00:00Z',
    updatedAt: '2026-09-01T10:00:00Z',
}

const deck: DeckDetailsResponseDto = {
    id: 12,
    title: 'Spanish Core 1000',
    description: 'Essential vocabulary.',
    sourceLanguage: 'ES',
    targetLanguage: 'EN',
    createdAt: '2026-09-01T10:00:00Z',
    updatedAt: '2026-09-01T10:00:00Z',
    owner: currentUser,
    isPublic: false,
    isEnrolled: false,
    cards: [],
}

const createdCard: CardResponseDto = {
    id: 91,
    deckId: 12,
    title: 'Ephemeral',
    definition: 'Lasting for a very short time.',
    translation: 'Efímero',
    synonyms: ['fleeting'],
    examples: ['The moment was ephemeral.'],
    createdAt: '2026-09-09T10:00:00Z',
    updatedAt: '2026-09-09T10:00:00Z',
}

function CardDestination({ title }: { title: string }) {
    const location = useLocation()
    const { deckId } = useParams()
    const returnPath = getBulkResultsReturnPath(location.state, Number(deckId))

    return (
        <>
            <h1>{title}</h1>
            <p>{returnPath ?? 'Missing return context'}</p>
        </>
    )
}

function renderPage() {
    return renderWithProviders(
        <Routes>
            <Route
                path="/decks/:deckId/cards/bulk"
                element={<BulkGenerateCardsPage />}
            />
            <Route
                path="/decks/:deckId/cards/:cardId"
                element={<CardDestination title="Card details destination" />}
            />
            <Route
                path="/decks/:deckId/cards/:cardId/edit"
                element={<CardDestination title="Card editor destination" />}
            />
        </Routes>,
        { route: '/decks/12/cards/bulk' },
    )
}

describe('BulkGenerateCardsPage', () => {
    beforeEach(() => {
        setToken('owner-token')
        server.use(
            http.get('http://localhost/api/v1/users/me', () =>
                HttpResponse.json(currentUser),
            ),
            http.get('http://localhost/api/v1/decks/12', () =>
                HttpResponse.json(deck),
            ),
        )
    })

    it('renders the owner bulk flow with deck context and mode navigation', async () => {
        renderPage()

        expect(
            await screen.findByRole('heading', {
                name: 'Generate cards with AI',
            }),
        ).toBeInTheDocument()
        expect(screen.getByText('Spanish → English')).toBeInTheDocument()
        expect(
            screen.getByText(/Enter words or phrases in Spanish/),
        ).toHaveTextContent(
            'Enter words or phrases in Spanish. AI will generate English translations.',
        )
        expect(
            screen.getByRole('textbox', {
                name: 'Words or phrases in Spanish',
            }),
        ).toHaveAccessibleDescription(/AI will generate English translations/)
        expect(
            screen.getByRole('link', { name: 'Single card' }),
        ).toHaveAttribute('href', '/decks/12/cards/new')
    })

    it.each([
        ['View', 'Card details destination'],
        ['Edit', 'Card editor destination'],
    ])(
        'preserves bulk results context when opening a generated card through %s',
        async (action, destination) => {
            server.use(
                http.post('http://localhost/api/v1/card-generations/bulk', () =>
                    HttpResponse.json(
                        { created: [createdCard], failed: [] },
                        { status: 201 },
                    ),
                ),
            )
            const user = userEvent.setup()
            renderPage()

            await user.type(
                await screen.findByRole('textbox', {
                    name: 'Words or phrases in Spanish',
                }),
                'Ephemeral',
            )
            await user.click(
                screen.getByRole('button', { name: 'Generate 1 card' }),
            )
            await screen.findByRole('heading', { name: '1 card created' })
            await user.click(screen.getByRole('button', { name: action }))

            expect(
                await screen.findByRole('heading', { name: destination }),
            ).toBeInTheDocument()
            expect(screen.getByText('/decks/12/cards/bulk')).toBeInTheDocument()
        },
    )

    it("does not expose bulk generation for another user's deck", async () => {
        server.use(
            http.get('http://localhost/api/v1/decks/12', () =>
                HttpResponse.json({
                    ...deck,
                    owner: { ...currentUser, id: 99 },
                }),
            ),
        )

        renderPage()

        expect(
            await screen.findByRole('heading', { name: 'Owner access only' }),
        ).toBeInTheDocument()
        expect(
            screen.queryByRole('textbox', {
                name: 'Words or phrases in Spanish',
            }),
        ).not.toBeInTheDocument()
    })

    it('discards the deck workflow when the deck is no longer available', async () => {
        const user = userEvent.setup()
        const { store } = renderPage()
        const input = await screen.findByRole('textbox', {
            name: 'Words or phrases in Spanish',
        })

        await user.type(input, 'Ephemeral')
        expect(
            store.getState().bulkGeneration.byDeckId[12]?.rawTitlesText,
        ).toBe('Ephemeral')

        server.use(
            http.get('http://localhost/api/v1/decks/12', () =>
                HttpResponse.json(
                    { message: 'Deck not found' },
                    { status: 404 },
                ),
            ),
        )
        act(() => {
            store.dispatch(baseApi.util.resetApiState())
        })

        expect(
            await screen.findByRole('heading', {
                name: 'Unable to prepare bulk generation',
            }),
        ).toBeInTheDocument()
        await waitFor(() => {
            expect(store.getState().bulkGeneration.byDeckId[12]).toBeUndefined()
        })
    })

    it('discards the deck workflow when the current user is not the owner', async () => {
        const user = userEvent.setup()
        const { store } = renderPage()
        const input = await screen.findByRole('textbox', {
            name: 'Words or phrases in Spanish',
        })

        await user.type(input, 'Ephemeral')
        expect(
            store.getState().bulkGeneration.byDeckId[12]?.rawTitlesText,
        ).toBe('Ephemeral')

        server.use(
            http.get('http://localhost/api/v1/decks/12', () =>
                HttpResponse.json({
                    ...deck,
                    owner: { ...currentUser, id: 99 },
                }),
            ),
        )
        act(() => {
            store.dispatch(baseApi.util.resetApiState())
        })

        expect(
            await screen.findByRole('heading', { name: 'Owner access only' }),
        ).toBeInTheDocument()
        await waitFor(() => {
            expect(store.getState().bulkGeneration.byDeckId[12]).toBeUndefined()
        })
    })
})
