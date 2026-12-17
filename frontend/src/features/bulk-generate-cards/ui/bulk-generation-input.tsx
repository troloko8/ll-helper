import { useState } from 'react'
import { ApiErrorPresentation, Button, FormField, Textarea } from '@/shared/ui'
import { BULK_MAX_TITLES, type ParsedBulkTitles } from '../model/types'
import styles from './bulk-generate-cards.module.css'

const ENTRY_PREVIEW_LIMIT = 10

interface BulkGenerationInputProps {
    rawTitlesText: string
    preparedTitles: ParsedBulkTitles
    sourceLanguageLabel: string
    targetLanguageLabel: string
    validationError?: string
    requestError?: unknown
    onDraftChange: (value: string) => void
    onRemoveEntry: (sourceLineIndex: number) => void
    onClear: () => void
    onGenerate: () => void
}

export function BulkGenerationInput({
    rawTitlesText,
    preparedTitles,
    sourceLanguageLabel,
    targetLanguageLabel,
    validationError,
    requestError,
    onDraftChange,
    onRemoveEntry,
    onClear,
    onGenerate,
}: BulkGenerationInputProps) {
    const [shouldShowAllEntries, setShouldShowAllEntries] = useState(false)

    const isTitleLimitExceeded = preparedTitles.entries.length > BULK_MAX_TITLES

    const visibleEntries = shouldShowAllEntries
        ? preparedTitles.entries
        : preparedTitles.entries.slice(0, ENTRY_PREVIEW_LIMIT)
    const hasCollapsedEntries =
        preparedTitles.entries.length > ENTRY_PREVIEW_LIMIT

    const handleDraftChange = (value: string) => {
        setShouldShowAllEntries(false)
        onDraftChange(value)
    }

    const handleClear = () => {
        setShouldShowAllEntries(false)
        onClear()
    }

    return (
        <div className={styles.inputLayout}>
            <section
                className={styles.inputPanel}
                aria-labelledby="bulk-input-title"
            >
                <div className={styles.panelHeading}>
                    <div>
                        <span>Input language</span>
                        <h2 id="bulk-input-title">One entry per line</h2>
                    </div>
                    <span>Maximum {BULK_MAX_TITLES}</span>
                </div>

                {requestError !== undefined && (
                    <ApiErrorPresentation
                        error={requestError}
                        mode="inline"
                        title="Bulk generation failed"
                    />
                )}

                <FormField
                    label={`Words or phrases in ${sourceLanguageLabel}`}
                    description={`AI will generate ${targetLanguageLabel} translations. Blank lines are ignored. Duplicate entries are excluded from the request.`}
                    error={validationError ?? preparedTitles.error}
                >
                    <Textarea
                        value={rawTitlesText}
                        rows={8}
                        placeholder={'ephemeral\nluminous\nserendipity'}
                        onChange={(event) =>
                            handleDraftChange(event.target.value)
                        }
                    />
                </FormField>

                <div className={styles.parseStats} aria-live="polite">
                    <strong
                        className={
                            isTitleLimitExceeded
                                ? styles.limitExceeded
                                : undefined
                        }
                    >
                        {isTitleLimitExceeded
                            ? `${preparedTitles.entries.length} / ${BULK_MAX_TITLES} entries`
                            : `${preparedTitles.entries.length} ${preparedTitles.entries.length === 1 ? 'entry' : 'entries'}`}
                    </strong>
                    {preparedTitles.duplicateCount > 0 && (
                        <span>
                            {preparedTitles.duplicateCount}{' '}
                            {preparedTitles.duplicateCount === 1
                                ? 'duplicate'
                                : 'duplicates'}{' '}
                            removed
                        </span>
                    )}
                </div>

                <div className={styles.stickyActions}>
                    <Button
                        disabled={
                            preparedTitles.entries.length === 0 ||
                            preparedTitles.error !== undefined
                        }
                        onClick={onGenerate}
                    >
                        {preparedTitles.entries.length > 0
                            ? `Generate ${preparedTitles.entries.length} ${preparedTitles.entries.length === 1 ? 'card' : 'cards'}`
                            : 'Generate cards'}
                    </Button>
                </div>

                <div className={styles.entriesHeading}>
                    <h3>Cards to generate ({preparedTitles.entries.length})</h3>
                    {rawTitlesText.trim() && (
                        <button type="button" onClick={handleClear}>
                            Clear all
                        </button>
                    )}
                </div>

                {preparedTitles.entries.length > 0 ? (
                    <ol id="bulk-entry-list" className={styles.entryList}>
                        {visibleEntries.map((entry, index) => (
                            <li key={`${entry.sourceLineIndex}-${entry.title}`}>
                                <span>
                                    {String(index + 1).padStart(2, '0')}
                                </span>
                                <strong>{entry.title}</strong>
                                <button
                                    type="button"
                                    className={styles.removeEntryButton}
                                    aria-label={`Remove ${entry.title}`}
                                    onClick={() =>
                                        onRemoveEntry(entry.sourceLineIndex)
                                    }
                                >
                                    ×
                                </button>
                            </li>
                        ))}
                    </ol>
                ) : (
                    <p className={styles.emptyEntries}>
                        No entries parsed yet.
                    </p>
                )}

                {hasCollapsedEntries && (
                    <button
                        type="button"
                        className={styles.previewToggle}
                        aria-controls="bulk-entry-list"
                        aria-expanded={shouldShowAllEntries}
                        onClick={() =>
                            setShouldShowAllEntries((current) => !current)
                        }
                    >
                        {shouldShowAllEntries
                            ? 'Show less'
                            : `Show all ${preparedTitles.entries.length}`}
                    </button>
                )}
            </section>
        </div>
    )
}
