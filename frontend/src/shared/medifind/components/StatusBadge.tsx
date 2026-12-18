import React from 'react'
import { CheckCircle2, AlertTriangle, XCircle, Check, Minus, X } from 'lucide-react'
import { useT } from '../i18n/useT'
import type { StockStatus } from '../types'

/** Colour is always paired with an icon and a text label. */
const META = {
  in_stock: { key: 'inStock', Icon: CheckCircle2, Mini: Check, cls: 'bg-ok-soft text-ok', dot: 'bg-ok' },
  low: { key: 'low', Icon: AlertTriangle, Mini: Minus, cls: 'bg-low-soft text-low', dot: 'bg-low' },
  out: { key: 'out', Icon: XCircle, Mini: X, cls: 'bg-out-soft text-out', dot: 'bg-out' },
} as const

export function StatusBadge({ status, size = 'md' }: { status: StockStatus; size?: 'sm' | 'md' }) {
  const t = useT()
  const m = META[status]
  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full font-semibold ${m.cls} ${
        size === 'sm' ? 'px-2 py-0.5 text-sm' : 'px-2.5 py-1 text-sm'
      }`}
    >
      <m.Icon aria-hidden className="size-4 shrink-0" />
      {t(m.key)}
    </span>
  )
}

/** Tiny per-item marker for pharmacy cards. Carries a glyph and an accessible name. */
export function StatusDot({ status, label }: { status: StockStatus; label: string }) {
  const t = useT()
  const m = META[status]
  return (
    <span
      role="img"
      aria-label={`${label}: ${t(m.key)}`}
      title={`${label}: ${t(m.key)}`}
      className={`inline-flex size-5 items-center justify-center rounded-full text-white ${m.dot}`}
    >
      <m.Mini aria-hidden className="size-3.5" strokeWidth={3} />
    </span>
  )
}
