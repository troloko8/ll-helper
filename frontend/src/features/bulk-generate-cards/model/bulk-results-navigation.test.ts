import { describe, expect, it } from 'vitest'
import {
    createBulkResultsNavigationState,
    getBulkResultsReturnPath,
} from './bulk-results-navigation'

describe('bulk results navigation', () => {
    it('restores results only for the matching deck', () => {
        const state = createBulkResultsNavigationState(12)

        expect(getBulkResultsReturnPath(state, 12)).toBe('/decks/12/cards/bulk')
        expect(getBulkResultsReturnPath(state, 13)).toBeUndefined()
    })

    it('rejects missing and untrusted return locations', () => {
        expect(getBulkResultsReturnPath(undefined, 12)).toBeUndefined()
        expect(
            getBulkResultsReturnPath(
                { bulkResultsReturnPath: 'https://example.com' },
                12,
            ),
        ).toBeUndefined()
    })
})
