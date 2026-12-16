import { Provider } from 'react-redux'
import { RouterProvider, createMemoryRouter } from 'react-router-dom'
import { HttpResponse, http } from 'msw'
import { act, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'
import { sessionAuthenticated } from '@/entities/session'
import { setToken } from '@/shared/api'
import { server } from '@/shared/lib/test'
import { appRoutes } from './router/router'
import { bootstrapSession } from './session-bootstrap'
import { createAppStore } from './store'

describe('Logout orchestration', () => {
    it('returns to login and keeps protected content hidden after Back and refresh', async () => {
        server.use(
            http.get('http://localhost/api/v1/learning/decks', () =>
                HttpResponse.json([]),
            ),
            http.get('http://localhost/api/v1/users/me', () =>
                HttpResponse.json({
                    id: 42,
                    username: 'learner',
                    firstName: 'Test',
                    lastName: 'Learner',
                    nativeLanguage: 'EN',
                    targetLanguage: 'ES',
                    avatarUrl: null,
                    uiLanguage: 'EN',
                    createdAt: '2026-09-01T10:00:00Z',
                    updatedAt: '2026-09-01T10:00:00Z',
                }),
            ),
        )
        const store = createAppStore()
        setToken('current-user-token')
        store.dispatch(sessionAuthenticated())

        const router = createMemoryRouter(appRoutes, {
            initialEntries: ['/login', '/learning'],
            initialIndex: 1,
        })

        const view = render(
            <Provider store={store}>
                <RouterProvider router={router} />
            </Provider>,
        )
        const user = userEvent.setup()

        expect(
            await screen.findByRole('navigation', {
                name: 'Primary navigation',
            }),
        ).toBeInTheDocument()

        const logoutButtons = await screen.findAllByRole('button', {
            name: 'Log out',
        })
        await user.click(logoutButtons[0])

        await waitFor(() => {
            expect(router.state.location.pathname).toBe('/login')
        })
        expect(
            await screen.findByRole('button', { name: 'Sign In' }),
        ).toBeInTheDocument()
        expect(
            screen.queryByRole('navigation', { name: 'Primary navigation' }),
        ).not.toBeInTheDocument()

        await act(async () => {
            await router.navigate(-1)
        })

        await waitFor(() => {
            expect(router.state.location.pathname).toBe('/login')
        })
        expect(
            screen.queryByRole('navigation', { name: 'Primary navigation' }),
        ).not.toBeInTheDocument()

        view.unmount()

        const refreshedStore = createAppStore()
        await bootstrapSession(refreshedStore.dispatch)
        const refreshedRouter = createMemoryRouter(appRoutes, {
            initialEntries: ['/learning'],
        })

        render(
            <Provider store={refreshedStore}>
                <RouterProvider router={refreshedRouter} />
            </Provider>,
        )

        await waitFor(() => {
            expect(refreshedRouter.state.location.pathname).toBe('/login')
        })
        expect(
            await screen.findByRole('button', { name: 'Sign In' }),
        ).toBeInTheDocument()
        expect(
            screen.queryByRole('navigation', { name: 'Primary navigation' }),
        ).not.toBeInTheDocument()
    })

    it('does not expose the previous user cache after logging in as another user', async () => {
        const profileAuthorizations: (string | null)[] = []
        server.use(
            http.post('http://localhost/api/v1/auth/login', () =>
                HttpResponse.json({ accessToken: 'second-user-token' }),
            ),
            http.get('http://localhost/api/v1/users/me', ({ request }) => {
                const authorization = request.headers.get('Authorization')
                profileAuthorizations.push(authorization)
                const isPrevious =
                    authorization === 'Bearer previous-user-token'
                return HttpResponse.json({
                    id: isPrevious ? 42 : 84,
                    username: isPrevious
                        ? 'previous-learner'
                        : 'second-learner',
                    firstName: isPrevious ? 'Previous' : 'Second',
                    lastName: 'Learner',
                    nativeLanguage: 'EN',
                    targetLanguage: 'JA',
                    avatarUrl: null,
                    uiLanguage: 'EN',
                    createdAt: '2026-09-02T10:00:00Z',
                    updatedAt: '2026-09-02T10:00:00Z',
                })
            }),
            http.get(
                'http://localhost/api/v1/learning/decks',
                ({ request }) => {
                    const authorization = request.headers.get('Authorization')
                    const isSecondUser =
                        authorization === 'Bearer second-user-token'

                    return HttpResponse.json([
                        {
                            deckId: isSecondUser ? 24 : 12,
                            title: isSecondUser
                                ? 'Second user Japanese'
                                : 'Previous user Spanish',
                            sourceLanguage: 'EN',
                            targetLanguage: isSecondUser ? 'JA' : 'ES',
                            enrolledAt: '2026-09-01T10:00:00Z',
                            lastStudiedAt: null,
                            progress: { masteredCount: 0, totalCount: 5 },
                        },
                    ])
                },
            ),
        )
        const store = createAppStore()
        setToken('previous-user-token')
        store.dispatch(sessionAuthenticated())
        const router = createMemoryRouter(appRoutes, {
            initialEntries: ['/learning'],
        })
        const user = userEvent.setup()

        render(
            <Provider store={store}>
                <RouterProvider router={router} />
            </Provider>,
        )

        expect(
            await screen.findByRole('heading', {
                name: 'Previous user Spanish',
            }),
        ).toBeInTheDocument()
        const logoutButtons = await screen.findAllByRole('button', {
            name: 'Log out',
        })
        await user.click(logoutButtons[0])
        expect(profileAuthorizations).toContain('Bearer previous-user-token')
        profileAuthorizations.length = 0

        await user.type(
            await screen.findByRole('textbox', { name: 'Email' }),
            'second@example.com',
        )
        await user.type(screen.getByLabelText(/^Password/), 'password123')
        await user.click(screen.getByRole('button', { name: 'Sign In' }))

        expect(
            await screen.findByRole('heading', {
                name: 'Second user Japanese',
            }),
        ).toBeInTheDocument()
        expect(new Set(profileAuthorizations)).toEqual(
            new Set(['Bearer second-user-token']),
        )
        expect(
            screen.queryByRole('heading', { name: 'Previous user Spanish' }),
        ).not.toBeInTheDocument()
    })
})
