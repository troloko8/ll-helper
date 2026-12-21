import { z } from 'zod'
import type { CardResponseDto } from './types'

export const CARD_LIMITS = {
    TITLE_MAX_LENGTH: 100,
    DEFINITION_MAX_LENGTH: 1000,
    TRANSLATION_MAX_LENGTH: 200,
    SYNONYMS_MAX_COUNT: 20,
    SYNONYM_MAX_LENGTH: 100,
    EXAMPLES_MAX_COUNT: 20,
    EXAMPLE_MAX_LENGTH: 500,
} as const

function synonymListSchema(original?: string[] | null) {
    return z
        .string()
        .refine(
            (synonymsText) =>
                parseSynonyms(synonymsText, original).length <=
                CARD_LIMITS.SYNONYMS_MAX_COUNT,
            `Add at most ${CARD_LIMITS.SYNONYMS_MAX_COUNT} synonyms`,
        )
        .refine(
            (synonymsText) =>
                parseSynonyms(synonymsText, original).every(
                    (synonym) =>
                        synonym.length <= CARD_LIMITS.SYNONYM_MAX_LENGTH,
                ),
            `Each synonym must be at most ${CARD_LIMITS.SYNONYM_MAX_LENGTH} characters`,
        )
}

export const cardTitleSchema = z
    .string()
    .trim()
    .min(1, 'Word or phrase is required')
    .max(
        CARD_LIMITS.TITLE_MAX_LENGTH,
        `Word or phrase must be at most ${CARD_LIMITS.TITLE_MAX_LENGTH} characters`,
    )

export const cardFormSchema = z.object({
    title: cardTitleSchema,
    definition: z
        .string()
        .trim()
        .max(
            CARD_LIMITS.DEFINITION_MAX_LENGTH,
            `Definition must be at most ${CARD_LIMITS.DEFINITION_MAX_LENGTH} characters`,
        ),
    translation: z
        .string()
        .trim()
        .min(1, 'Translation is required')
        .max(
            CARD_LIMITS.TRANSLATION_MAX_LENGTH,
            `Translation must be at most ${CARD_LIMITS.TRANSLATION_MAX_LENGTH} characters`,
        ),
    synonyms: synonymListSchema(),
    examples: z
        .array(
            z.object({
                value: z
                    .string()
                    .trim()
                    .max(
                        CARD_LIMITS.EXAMPLE_MAX_LENGTH,
                        `Example must be at most ${CARD_LIMITS.EXAMPLE_MAX_LENGTH} characters`,
                    ),
            }),
        )
        .max(
            CARD_LIMITS.EXAMPLES_MAX_COUNT,
            `Add at most ${CARD_LIMITS.EXAMPLES_MAX_COUNT} examples`,
        ),
})

export function editCardSchema(originalSynonyms: string[] | null) {
    return cardFormSchema.extend({
        synonyms: synonymListSchema(originalSynonyms),
    })
}

export type CardFormValues = z.infer<typeof cardFormSchema>

export interface CardRequestDto {
    title: string
    definition: string | null
    synonyms: string[] | null
    examples: string[] | null
    translation: string
}

export function parseSynonyms(
    synonymsText: string,
    original?: string[] | null,
): string[] {
    // A single server value can contain commas. Only split manually edited text.
    if (original && synonymsText === original.join(', ')) return original
    return synonymsText
        .split(',')
        .map((synonym) => synonym.trim())
        .filter(Boolean)
}

export function parseExamples(examples: CardFormValues['examples']): string[] {
    return examples
        .map(({ value: exampleText }) => exampleText.trim())
        .filter(Boolean)
}

export function cardFormValuesToRequest(
    values: CardFormValues,
    originalSynonyms?: string[] | null,
): CardRequestDto {
    const synonyms = parseSynonyms(values.synonyms, originalSynonyms)
    const examples = parseExamples(values.examples)

    return {
        title: values.title,
        definition: values.definition || null,
        translation: values.translation,
        synonyms: synonyms.length > 0 ? synonyms : null,
        examples: examples.length > 0 ? examples : null,
    }
}

export function cardToFormValues(card: CardResponseDto): CardFormValues {
    return {
        title: card.title,
        definition: card.definition ?? '',
        translation: card.translation ?? '',
        synonyms: card.synonyms?.join(', ') ?? '',
        examples:
            card.examples && card.examples.length > 0
                ? card.examples.map((exampleText) => ({ value: exampleText }))
                : [{ value: '' }],
    }
}
