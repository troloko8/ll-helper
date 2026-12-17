import styles from './bulk-generate-cards.module.css'

interface BulkGenerationPendingProps {
    submittedTitles: string[]
}

export function BulkGenerationPending({
    submittedTitles,
}: BulkGenerationPendingProps) {
    const entryCount = submittedTitles.length
    const cardLabel = entryCount === 1 ? 'card' : 'cards'

    return (
        <section
            className={styles.pending}
            aria-labelledby="bulk-generating-title"
            aria-busy="true"
        >
            <div className={styles.pendingBar} aria-hidden="true" />
            <div className={styles.panelHeading}>
                <div>
                    <span>Generation in progress</span>
                    <h2 id="bulk-generating-title">
                        Generating {entryCount} {cardLabel}…
                    </h2>
                </div>
                <span>
                    {entryCount} {cardLabel} submitted
                </span>
            </div>
            <p>
                Results will appear when the whole batch is ready. You can visit
                other pages and return here to see the result.
            </p>
            <details className={styles.submittedEntries}>
                <summary>View submitted entries</summary>
                <ol
                    className={`${styles.entryList} ${styles.submittedEntryList}`}
                >
                    {submittedTitles.map((title, submittedIndex) => (
                        <li key={title}>
                            <span>
                                {String(submittedIndex + 1).padStart(2, '0')}
                            </span>
                            <strong>{title}</strong>
                        </li>
                    ))}
                </ol>
            </details>
        </section>
    )
}
