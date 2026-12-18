import React from 'react'
import { Check, X } from 'lucide-react'
import { format } from 'date-fns'
import { useT } from '../i18n/useT'
import type { Reservation, ReservationStatus } from '../types'

const ORDER: ReservationStatus[] = ['requested', 'confirmed', 'ready']

/** Requested → Confirmed → Ready, then Expired or Cancelled as the terminal step. */
export function ReservationTimeline({ reservation }: { reservation: Reservation }) {
  const t = useT()
  const ended = reservation.status === 'expired' || reservation.status === 'cancelled'
  const steps: ReservationStatus[] = ended ? [...ORDER.filter((s) => reservation.history[s]), reservation.status] : ORDER
  const currentIdx = steps.indexOf(reservation.status)

  return (
    <ol className="relative">
      {steps.map((s, i) => {
        const reached = !!reservation.history[s]
        const isEnd = s === 'expired' || s === 'cancelled'
        const current = i === currentIdx
        return (
          <li key={s} className="relative flex gap-3 pb-5 last:pb-0" aria-current={current ? 'step' : undefined}>
            {i < steps.length - 1 && (
              <span aria-hidden className={`absolute left-[13px] top-7 h-[calc(100%-24px)] w-0.5 ${reached && steps[i + 1] && reservation.history[steps[i + 1]] ? 'bg-primary' : 'bg-line'}`} />
            )}
            <span
              className={`relative flex size-7 shrink-0 items-center justify-center rounded-full ${
                isEnd ? 'bg-out text-white' : reached ? 'bg-primary text-white' : 'border-2 border-line bg-surface'
              }`}
            >
              {isEnd ? <X className="size-4" aria-hidden /> : reached ? <Check className="size-4" aria-hidden /> : null}
            </span>
            <div className="min-w-0 pt-0.5">
              <p className={`text-base ${current ? 'font-semibold text-ink' : reached ? 'text-ink' : 'text-faint'}`}>{t(s)}</p>
              {reservation.history[s] && (
                <p className="text-sm text-muted">{format(new Date(reservation.history[s]!), 'h:mm a')}</p>
              )}
            </div>
          </li>
        )
      })}
    </ol>
  )
}
