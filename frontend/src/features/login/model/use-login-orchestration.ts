import { useCallback } from 'react'
import type { ThunkDispatch, UnknownAction } from '@reduxjs/toolkit'
import { useDispatch } from 'react-redux'
import { useNavigate } from 'react-router-dom'
import {
    sessionAuthenticated,
    sessionNeedsProfile,
    userScopedStateReset,
    type AuthResponseDto,
} from '@/entities/session'
import { userApi } from '@/entities/user'
import { baseApi, isApiError, setToken } from '@/shared/api'

type LoginOrchestrationDispatch = ThunkDispatch<unknown, unknown, UnknownAction>

export function useLoginOrchestration() {
    const dispatch = useDispatch<LoginOrchestrationDispatch>()
    const navigate = useNavigate()

    return useCallback(
        async (authResponse: AuthResponseDto) => {
            setToken(authResponse.accessToken)
            dispatch(userScopedStateReset())
            dispatch(baseApi.util.resetApiState())

            // TODO: Extract a shared current-user session resolver and reuse it in bootstrapSession.
            const currentUserRequest = dispatch(
                userApi.endpoints.getCurrentUser.initiate(undefined, {
                    forceRefetch: true,
                }),
            )

            try {
                const currentUserQueryResult = await currentUserRequest

                if (currentUserQueryResult.isSuccess) {
                    dispatch(sessionAuthenticated())
                    navigate('/learning', { replace: true })
                    return
                }

                if (
                    isApiError(currentUserQueryResult.error) &&
                    currentUserQueryResult.error.status === 404
                ) {
                    dispatch(sessionNeedsProfile())
                    navigate('/onboarding/profile', { replace: true })
                    return
                }

                if (
                    isApiError(currentUserQueryResult.error) &&
                    currentUserQueryResult.error.status === 401
                ) {
                    navigate('/login', { replace: true })
                    return
                }

                throw currentUserQueryResult.error
            } finally {
                currentUserRequest.unsubscribe()
            }
        },
        [dispatch, navigate],
    )
}
