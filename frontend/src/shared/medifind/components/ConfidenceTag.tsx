import React from 'react'
import { AlertTriangle, SignalHigh, SignalMedium, SignalLow } from 'lucide-react'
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
  const ageMs = Date.now() - new Date(lastSynced).getTime()
  const isStale = Number.isFinite(ageMs) && ageMs > 24 * 3600 * 1000
  return (
    <span className="inline-flex flex-wrap items-center gap-x-1.5 text-sm text-muted">
      <m.Icon aria-hidden className={`size-4 shrink-0 ${m.cls}`} />
      <span className="font-medium text-ink">{t(m.key)}</span>
      {!compact && <span aria-hidden>·</span>}
      <span>{t('updated', { n: timeAgo(lastSynced, t) })}</span>
      {isStale && (
        <span className="inline-flex items-center gap-1 rounded-full bg-low-soft px-2 py-0.5 text-xs font-medium text-low">
          <AlertTriangle className="size-3" aria-hidden />
          Stale sync (&gt;24h)
        </span>
      )}
    </span>
  )
}
