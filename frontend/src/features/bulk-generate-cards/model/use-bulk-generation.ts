import { useMemo } from 'react'
import type { SerializedError } from '@reduxjs/toolkit'
import { useDispatch, useSelector, useStore } from 'react-redux'
import type { ApiError } from '@/shared/api'
import { useGenerateCardsBulkMutation } from '../api/bulk-generate-cards-api'
import {
    bulkTitlesTextUpdated,
    bulkTitleEntryRemoved,
    bulkGenerationFailed,
    bulkGenerationRequested,
    bulkRetryRequested,
    bulkGenerationStartedOver,
    bulkGenerationSucceeded,
    bulkValidationFailed,
    selectBulkGenerationForDeck,
    type BulkGenerationRootState,
} from './bulk-generation-slice'
import { prepareBulkTitles } from './prepare-bulk-titles'

export function useBulkGeneration(deckId: number) {
    const store = useStore<BulkGenerationRootState>()
    const dispatch = useDispatch()
    const bulkGenerationState = useSelector((state: BulkGenerationRootState) =>
        selectBulkGenerationForDeck(state, deckId),
    )
    const rawTitlesText = bulkGenerationState.rawTitlesText
    const [requestBulkCardGeneration] = useGenerateCardsBulkMutation()
    const preparedTitles = useMemo(
        () => prepareBulkTitles(rawTitlesText),
        [rawTitlesText],
    )

    const updateRawTitlesText = (nextRawTitlesText: string) => {
        dispatch(
            bulkTitlesTextUpdated({ deckId, rawTitlesText: nextRawTitlesText }),
        )
    }

    const removeTitleEntry = (sourceLineIndex: number) => {
        dispatch(bulkTitleEntryRemoved({ deckId, sourceLineIndex }))
    }

    const clearRawTitlesText = () => updateRawTitlesText('')

    const submitBulkGeneration = () => {
        if (preparedTitles.entries.length === 0) {
            dispatch(
                bulkValidationFailed({
                    deckId,
                    message: 'Add at least one word or phrase',
                }),
            )
            return
        }
        if (preparedTitles.error) {
            dispatch(
                bulkValidationFailed({
                    deckId,
                    message: preparedTitles.error,
                }),
            )
            return
        }

        const submittedTitles = preparedTitles.entries.map(({ title }) => title)
        requestGeneration(submittedTitles)
    }

    const retry = (inputIndex?: number) => {
        const current = selectBulkGenerationForDeck(store.getState(), deckId)
        if (!current.result || current.activeRequestId) return

        const retryInputIndices = current.result.failed
            .filter(
                (failure) =>
                    failure.retryable &&
                    (inputIndex === undefined ||
                        inputIndex === failure.inputIndex),
            )
            .map((failure) => failure.inputIndex)
        if (retryInputIndices.length)
            requestGeneration(
                retryInputIndices.map(
                    (index) => current.submittedTitles[index],
                ),
                retryInputIndices,
            )
    }

    const requestGeneration = (
        titles: string[],
        retryInputIndices?: number[],
    ) => {
        const generationRequest = requestBulkCardGeneration({ deckId, titles })
        const request = { deckId, requestId: generationRequest.requestId }
        dispatch(
            retryInputIndices
                ? bulkRetryRequested({ ...request, retryInputIndices })
                : bulkGenerationRequested({ ...request, titles }),
        )

        void generationRequest
            .unwrap()
            .then((generationResult) => {
                dispatch(
                    bulkGenerationSucceeded({
                        deckId,
                        requestId: generationRequest.requestId,
                        result: generationResult,
                    }),
                )
            })
            .catch((generationError: ApiError | SerializedError) => {
                dispatch(
                    bulkGenerationFailed({
                        deckId,
                        requestId: generationRequest.requestId,
                        error: generationError,
                    }),
                )
            })
    }

    const startNewBatch = () => {
        dispatch(bulkGenerationStartedOver(deckId))
    }

    return {
        ...bulkGenerationState,
        preparedTitles,
        updateRawTitlesText,
        removeTitleEntry,
        clear: clearRawTitlesText,
        generate: submitBulkGeneration,
        retry,
        startAnotherBatch: startNewBatch,
    }
}
