import {
    createSlice,
    type PayloadAction,
    type SerializedError,
} from '@reduxjs/toolkit'
import { sessionCleared, userScopedStateReset } from '@/entities/session'
import type { ApiError } from '@/shared/api'
import type { BulkCardGenerationResponseDto } from './types'

export type BulkGenerationPhase = 'input' | 'generating' | 'result'

export interface DeckBulkGenerationState {
    rawTitlesText: string
    phase: BulkGenerationPhase
    submittedTitles: string[]
    validationError?: string
    requestError?: ApiError | SerializedError
    result?: BulkCardGenerationResponseDto
    retryInputIndices?: number[]
    activeRequestId?: string
}

export interface BulkGenerationState {
    byDeckId: Record<number, DeckBulkGenerationState>
}

export interface BulkGenerationRootState {
    bulkGeneration: BulkGenerationState
}

const createInitialDeckState = (): DeckBulkGenerationState => ({
    rawTitlesText: '',
    phase: 'input',
    submittedTitles: [],
})

const initialState: BulkGenerationState = {
    byDeckId: {},
}

const emptyDeckState = createInitialDeckState()

function getOrCreateDeckState(
    state: BulkGenerationState,
    deckId: number,
): DeckBulkGenerationState {
    return (state.byDeckId[deckId] ??= createInitialDeckState())
}

// CARD-02 emits successes in submission order and identifies failures by index.
function resultsInSubmissionOrder(
    result: BulkCardGenerationResponseDto,
    count: number,
) {
    const failures = new Map(
        result.failed.map((failure) => [failure.inputIndex, failure]),
    )
    let createdIndex = 0
    return Array.from(
        { length: count },
        (_, index) => failures.get(index) ?? result.created[createdIndex++],
    )
}

const bulkGenerationSlice = createSlice({
    name: 'bulkGeneration',
    initialState,
    reducers: {
        bulkTitlesTextUpdated(
            state,
            action: PayloadAction<{ deckId: number; rawTitlesText: string }>,
        ) {
            const deckState = getOrCreateDeckState(state, action.payload.deckId)

            deckState.rawTitlesText = action.payload.rawTitlesText
            deckState.validationError = undefined
            deckState.requestError = undefined
        },
        bulkTitleEntryRemoved(
            state,
            action: PayloadAction<{ deckId: number; sourceLineIndex: number }>,
        ) {
            const deckState = getOrCreateDeckState(state, action.payload.deckId)

            const lines = deckState.rawTitlesText.split(/\r?\n/)
            lines.splice(action.payload.sourceLineIndex, 1)

            deckState.rawTitlesText = lines.join('\n')
            deckState.validationError = undefined
            deckState.requestError = undefined
        },
        bulkValidationFailed(
            state,
            action: PayloadAction<{ deckId: number; message: string }>,
        ) {
            const deckState = getOrCreateDeckState(state, action.payload.deckId)
            deckState.validationError = action.payload.message
        },
        bulkGenerationRequested(
            state,
            action: PayloadAction<{
                deckId: number
                titles: string[]
                requestId: string
            }>,
        ) {
            const { deckId, titles, requestId } = action.payload
            const deckState = getOrCreateDeckState(state, deckId)

            deckState.phase = 'generating'
            deckState.submittedTitles = titles
            deckState.validationError = undefined
            deckState.requestError = undefined
            deckState.result = undefined
            deckState.activeRequestId = requestId
        },
        bulkRetryRequested(
            state,
            action: PayloadAction<{
                deckId: number
                retryInputIndices: number[]
                requestId: string
            }>,
        ) {
            const deck = state.byDeckId[action.payload.deckId]
            deck.retryInputIndices = action.payload.retryInputIndices
            deck.activeRequestId = action.payload.requestId
            deck.requestError = undefined
        },
        bulkGenerationSucceeded(
            state,
            action: PayloadAction<{
                deckId: number
                requestId: string
                result: BulkCardGenerationResponseDto
            }>,
        ) {
            const { deckId, requestId, result } = action.payload
            const deckState = state.byDeckId[deckId]

            if (deckState?.activeRequestId !== requestId) {
                return
            }

            deckState.phase = 'result'
            if (deckState.retryInputIndices && deckState.result) {
                const originalResults = resultsInSubmissionOrder(
                    deckState.result,
                    deckState.submittedTitles.length,
                )
                const retryResults = resultsInSubmissionOrder(
                    result,
                    deckState.retryInputIndices.length,
                )
                deckState.retryInputIndices.forEach(
                    (originalInputIndex, retryPosition) => {
                        originalResults[originalInputIndex] =
                            retryResults[retryPosition]
                    },
                )
                const mergedGenerationResult: BulkCardGenerationResponseDto = {
                    created: [],
                    failed: [],
                }
                originalResults.forEach((item, inputIndex) => {
                    if ('retryable' in item)
                        mergedGenerationResult.failed.push({
                            ...item,
                            inputIndex,
                        })
                    else mergedGenerationResult.created.push(item)
                })
                deckState.result = mergedGenerationResult
            } else {
                deckState.result = result
            }
            deckState.retryInputIndices = undefined
            deckState.activeRequestId = undefined
        },
        bulkGenerationFailed(
            state,
            action: PayloadAction<{
                deckId: number
                requestId: string
                error: ApiError | SerializedError
            }>,
        ) {
            const { deckId, requestId, error } = action.payload
            const deckState = state.byDeckId[deckId]

            if (deckState?.activeRequestId !== requestId) {
                return
            }

            deckState.phase = deckState.result ? 'result' : 'input'
            deckState.retryInputIndices = undefined
            deckState.requestError = error
            deckState.activeRequestId = undefined
        },
        bulkGenerationStartedOver(state, action: PayloadAction<number>) {
            state.byDeckId[action.payload] = createInitialDeckState()
        },
        bulkGenerationDiscarded(state, action: PayloadAction<number>) {
            delete state.byDeckId[action.payload]
        },
    },
    extraReducers: (builder) => {
        builder.addCase(sessionCleared, () => initialState)
        builder.addCase(userScopedStateReset, () => initialState)
    },
})

export const {
    bulkTitlesTextUpdated,
    bulkTitleEntryRemoved,
    bulkValidationFailed,
    bulkGenerationRequested,
    bulkGenerationSucceeded,
    bulkRetryRequested,
    bulkGenerationFailed,
    bulkGenerationStartedOver,
    bulkGenerationDiscarded,
} = bulkGenerationSlice.actions

export const bulkGenerationReducer = bulkGenerationSlice.reducer

export function selectBulkGenerationForDeck(
    state: BulkGenerationRootState,
    deckId: number,
): DeckBulkGenerationState {
    return state.bulkGeneration.byDeckId[deckId] ?? emptyDeckState
}
