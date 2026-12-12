const BULK_RESULTS_RETURN_KEY = 'bulkResultsReturnPath'

export interface BulkResultsNavigationState {
    [BULK_RESULTS_RETURN_KEY]: string
}

export function createBulkResultsNavigationState(
    deckId: number,
): BulkResultsNavigationState {
    return {
        [BULK_RESULTS_RETURN_KEY]: `/decks/${deckId}/cards/bulk`,
    }
}

export function getBulkResultsReturnPath(
    state: unknown,
    deckId: number,
): string | undefined {
    const expectedPath = `/decks/${deckId}/cards/bulk`

    if (
        typeof state === 'object' &&
        state !== null &&
        BULK_RESULTS_RETURN_KEY in state &&
        state[BULK_RESULTS_RETURN_KEY] === expectedPath
    ) {
        return expectedPath
    }

    return undefined
}
