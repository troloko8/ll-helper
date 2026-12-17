import type { CardResponseDto } from '@/entities/card'
import { BulkGenerationInput } from './bulk-generation-input'
import { BulkGenerationPending } from './bulk-generation-pending'
import { BulkGenerationResult } from './bulk-generation-result'
import { useBulkGeneration } from '../model/use-bulk-generation'

export interface BulkGenerateCardsPanelProps {
    deckId: number
    sourceLanguageLabel: string
    targetLanguageLabel: string
    onViewCard: (card: CardResponseDto) => void
    onEditCard: (card: CardResponseDto) => void
    onBackToDeck: () => void
}

export function BulkGenerateCardsPanel({
    deckId,
    sourceLanguageLabel,
    targetLanguageLabel,
    onViewCard,
    onEditCard,
    onBackToDeck,
}: BulkGenerateCardsPanelProps) {
    const bulkGeneration = useBulkGeneration(deckId)

    if (bulkGeneration.phase === 'generating') {
        return (
            <BulkGenerationPending
                submittedTitles={bulkGeneration.submittedTitles}
            />
        )
    }

    if (bulkGeneration.phase === 'result' && bulkGeneration.result) {
        const bulkGenerationResult = bulkGeneration.result

        return (
            <BulkGenerationResult
                submittedCount={bulkGeneration.submittedTitles.length}
                result={bulkGenerationResult}
                isRetrying={Boolean(bulkGeneration.activeRequestId)}
                hasRetryError={Boolean(bulkGeneration.requestError)}
                onRetry={bulkGeneration.retry}
                onViewCard={onViewCard}
                onEditCard={onEditCard}
                onGenerateMore={bulkGeneration.startAnotherBatch}
                onBackToDeck={onBackToDeck}
            />
        )
    }

    return (
        <BulkGenerationInput
            rawTitlesText={bulkGeneration.rawTitlesText}
            preparedTitles={bulkGeneration.preparedTitles}
            sourceLanguageLabel={sourceLanguageLabel}
            targetLanguageLabel={targetLanguageLabel}
            validationError={bulkGeneration.validationError}
            requestError={bulkGeneration.requestError}
            onDraftChange={bulkGeneration.updateRawTitlesText}
            onRemoveEntry={bulkGeneration.removeTitleEntry}
            onClear={bulkGeneration.clear}
            onGenerate={() => void bulkGeneration.generate()}
        />
    )
}
