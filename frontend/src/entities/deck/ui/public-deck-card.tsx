import { Link } from 'react-router-dom'
import { getDeckLanguageLabel } from '../lib/language-options'
import type { PublicDeckListResponseDto } from '../model/types'
import styles from './public-deck-card.module.css'

function OwnerAvatar({ deck }: { deck: PublicDeckListResponseDto }) {
    if (deck.owner.avatarUrl)
        return (
            <img
                className={styles.avatar}
                src={deck.owner.avatarUrl}
                alt=""
                width={28}
                height={28}
                loading="lazy"
                decoding="async"
            />
        )
    return (
        <span className={styles.avatarFallback} aria-hidden="true">
            {deck.owner.username.slice(0, 2).toUpperCase()}
        </span>
    )
}

export function PublicDeckCard({
    deck,
    shouldShowOwner,
    headingLevel = 2,
}: {
    deck: PublicDeckListResponseDto
    shouldShowOwner: boolean
    headingLevel?: 2 | 3
}) {
    const Heading = headingLevel === 2 ? 'h2' : 'h3'
    const sourceLanguage = getDeckLanguageLabel(deck.sourceLanguage)
    const targetLanguage = getDeckLanguageLabel(deck.targetLanguage)

    return (
        <Link
            className={styles.deckCard}
            to={`/decks/${deck.id}`}
            aria-label={`Open ${deck.title}`}
        >
            <div className={styles.badges}>
                <span className={styles.publicBadge}>Public</span>
                {deck.isEnrolled && (
                    <span className={styles.enrolledBadge}>Enrolled</span>
                )}
            </div>
            <Heading className={styles.title}>{deck.title}</Heading>
            <p
                className={styles.languages}
                aria-label={`${sourceLanguage} to ${targetLanguage}`}
            >
                {sourceLanguage}
                <span aria-hidden="true"> → </span>
                {targetLanguage}
            </p>
            <div className={styles.cardFooter}>
                {shouldShowOwner && (
                    <span className={styles.owner}>
                        <OwnerAvatar deck={deck} />
                        <span>@{deck.owner.username}</span>
                    </span>
                )}
                <span className={styles.cardCount}>
                    {deck.cardCount} {deck.cardCount === 1 ? 'card' : 'cards'}
                </span>
            </div>
        </Link>
    )
}
