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
    draft: string
    phase: BulkGenerationPhase
    submittedTitles: string[]
    validationError?: string
    requestError?: ApiError | SerializedError
    result?: BulkCardGenerationResponseDto
    retryIndices?: number[]
    activeRequestId?: string
}

export interface BulkGenerationState {
    byDeckId: Record<number, DeckBulkGenerationState>
}

export interface BulkGenerationRootState {
    bulkGeneration: BulkGenerationState
}

const createInitialDeckState = (): DeckBulkGenerationState => ({
    draft: '',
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
function indexedResults(result: BulkCardGenerationResponseDto, count: number) {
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
        bulkDraftUpdated(
            state,
            action: PayloadAction<{ deckId: number; draft: string }>,
        ) {
            const deckState = getOrCreateDeckState(state, action.payload.deckId)

            deckState.draft = action.payload.draft
            deckState.validationError = undefined
            deckState.requestError = undefined
        },
        bulkEntryRemoved(
            state,
            action: PayloadAction<{ deckId: number; lineIndex: number }>,
        ) {
            const deckState = getOrCreateDeckState(state, action.payload.deckId)

            const lines = deckState.draft.split(/\r?\n/)
            lines.splice(action.payload.lineIndex, 1)

            deckState.draft = lines.join('\n')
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
                indices: number[]
                requestId: string
            }>,
        ) {
            const deck = state.byDeckId[action.payload.deckId]
            deck.retryIndices = action.payload.indices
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
            if (deckState.retryIndices && deckState.result) {
                const original = indexedResults(
                    deckState.result,
                    deckState.submittedTitles.length,
                )
                const retried = indexedResults(
                    result,
                    deckState.retryIndices.length,
                )
                deckState.retryIndices.forEach((index, offset) => {
                    original[index] = retried[offset]
                })
                const merged: BulkCardGenerationResponseDto = {
                    created: [],
                    failed: [],
                }
                original.forEach((item, inputIndex) => {
                    if ('retryable' in item)
                        merged.failed.push({ ...item, inputIndex })
                    else merged.created.push(item)
                })
                deckState.result = merged
            } else {
                deckState.result = result
            }
            deckState.retryIndices = undefined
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
            deckState.retryIndices = undefined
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
    bulkDraftUpdated,
    bulkEntryRemoved,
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
