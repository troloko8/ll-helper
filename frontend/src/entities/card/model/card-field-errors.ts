import type { UseFormSetError } from 'react-hook-form'
import { getApiFieldErrors } from '@/shared/api'
import type { CardFormValues } from './card-form'

const CARD_FIELDS = [
    'title',
    'definition',
    'translation',
    'synonyms',
    'examples',
] as const

export function applyCardFieldErrors(
    error: unknown,
    setError: UseFormSetError<CardFormValues>,
): boolean {
    const errors = getApiFieldErrors(error)
    let mapped = false
    for (const field of CARD_FIELDS) {
        let message = errors[field]
        if (!message && (field === 'examples' || field === 'synonyms')) {
            const key = Object.keys(errors).find((name) =>
                name.startsWith(field + '['),
            )
            if (key) message = errors[key]
        }
        if (message) {
            setError(field, { type: 'server', message })
            mapped = true
        }
    }
    return mapped
}
