import React from 'react'
import { SignalHigh, SignalMedium, SignalLow } from 'lucide-react'
import { timeAgo, useT } from '../i18n/useT'
import type { Confidence } from '../types'

const META = {
  high: { key: 'confHigh', Icon: SignalHigh, cls: 'text-ok' },
  medium: { key: 'confMedium', Icon: SignalMedium, cls: 'text-low' },
  low: { key: 'confLow', Icon: SignalLow, cls: 'text-out' },
} as const

/** Stock status always ships with how sure we are and when it was last synced. */
export function ConfidenceTag({ confidence, lastSynced, compact }: { confidence: Confidence; lastSynced: string; compact?: boolean }) {
  const t = useT()
  const m = META[confidence]
  return (
    <span className="inline-flex flex-wrap items-center gap-x-1.5 text-sm text-muted">
      <m.Icon aria-hidden className={`size-4 shrink-0 ${m.cls}`} />
      <span className="font-medium text-ink">{t(m.key)}</span>
      {!compact && <span aria-hidden>·</span>}
      <span>{t('updated', { n: timeAgo(lastSynced, t) })}</span>
    </span>
  )
}
