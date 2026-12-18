import React, { useEffect, useState } from 'react'
import { CalendarClock, MessageSquare, Phone } from 'lucide-react'
import { addMinutes, format } from 'date-fns'

import { AppShell } from '../shared/medifind/components/AppShell'
import { Button, LinkButton } from '../shared/medifind/components/Button'
import { EmptyState } from '../shared/medifind/components/EmptyState'
import { FeedbackSheet } from '../shared/medifind/components/FeedbackSheet'
import { ReservationTimeline } from '../shared/medifind/components/ReservationTimeline'
import { localizeBrand, localizePharmacyName } from '../shared/medifind/i18n/medicineLocale'
import { useT } from '../shared/medifind/i18n/useT'
import { telLink } from '../shared/medifind/lib/geo'
import type { Navigate } from '../shared/medifind/nav'
import { cancelReservationRequest, pharmacyById } from '../shared/medifind/services/api'
import { useAppStore } from '../shared/medifind/store/useAppStore'
import type { Reservation } from '../shared/medifind/types'

type Props = Partial<typeof args> & { onNavigate?: Navigate }

const LIVE = ['requested', 'confirmed', 'ready']

export default function Reservations(props: Props) {
  const { state, onNavigate } = { ...args, ...props }
  const t = useT()
  const all = useAppStore((s) => s.reservations)
  const syncFromBackend = useAppStore((s) => s.syncFromBackend)
  useEffect(() => {
    void syncFromBackend()
  }, [syncFromBackend])
  const list = state === 'empty' ? [] : all
  const active = list.filter((r) => LIVE.includes(r.status))
  const past = list.filter((r) => !LIVE.includes(r.status))
  const [feedbackFor, setFeedbackFor] = useState<Reservation | null>(null)

  return (
    <AppShell title={t('reservationsTitle')} tab="reservations" onNavigate={onNavigate} disclaimer={list.length > 0}>
      {list.length === 0 ? (
        <EmptyState icon={<CalendarClock className="size-7" aria-hidden />} title={t('noReservations')} body={t('noReservationsBody')}>
          <Button onClick={() => onNavigate?.('home')}>{t('navHome')}</Button>
        </EmptyState>
      ) : (
        <div className="space-y-6 px-4 pb-4 pt-4">
          {active.length > 0 && (
            <section aria-labelledby="active-h">
              <h2 id="active-h" className="mb-2.5 text-lg font-semibold text-ink">
                {t('active')}
              </h2>
              <div className="space-y-3">
                {active.map((r) => (
                  <Card key={r.id} r={r} onFeedback={() => setFeedbackFor(r)} />
                ))}
              </div>
            </section>
          )}
          {past.length > 0 && (
            <section aria-labelledby="past-h">
              <h2 id="past-h" className="mb-2.5 text-lg font-semibold text-ink">
                {t('past')}
              </h2>
              <div className="space-y-3">
                {past.map((r) => (
                  <Card key={r.id} r={r} onFeedback={() => setFeedbackFor(r)} />
                ))}
              </div>
            </section>
          )}
        </div>
      )}
      <FeedbackSheet
        open={!!feedbackFor}
        onClose={() => setFeedbackFor(null)}
        pharmacyId={feedbackFor?.pharmacyId ?? ''}
        reservationId={feedbackFor?.id}
      />
    </AppShell>
  )
}

export const args = {
  state: 'default',
}

export const argTypes = {
  state: { control: 'radio', options: ['default', 'empty'] },
}

function Card({ r, onFeedback }: { r: Reservation; onFeedback: () => void }) {
  const t = useT()
  const lang = useAppStore((s) => s.lang)
  const cancel = useAppStore((s) => s.cancelReservation)
  const [open, setOpen] = useState(r.status !== 'expired' && r.status !== 'cancelled')
  const p = pharmacyById(r.pharmacyId)
  const live = LIVE.includes(r.status)
  const tone =
    r.status === 'ready' ? 'bg-ok-soft text-ok' : r.status === 'expired' || r.status === 'cancelled' ? 'bg-soft text-muted' : 'bg-primary-soft text-primary-strong'
  return (
    <article className="rounded-2xl bg-surface p-4 shadow-sm ring-1 ring-line/70">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="text-base font-semibold text-ink">{p ? localizePharmacyName(p.name, lang) : ''}</h3>
          <p className="text-sm text-muted">
            {r.items.map((i) => localizeBrand(i.name, lang)).join(', ')}
          </p>
          {live && (
            <p className="mt-0.5 text-sm text-muted">
              {t('holdUntil', { n: format(addMinutes(new Date(r.createdAt), r.pickupWindowMins), 'h:mm a') })}
            </p>
          )}
        </div>
        <span className={`shrink-0 rounded-full px-2.5 py-1 text-sm font-semibold ${tone}`}>{t(r.status)}</span>
      </div>

      <button onClick={() => setOpen((o) => !o)} aria-expanded={open} className="mt-2 min-h-11 text-sm font-semibold text-primary">
        {open ? '−' : '+'} {t('status')}
      </button>
      {open && (
        <div className="mt-1">
          <ReservationTimeline reservation={r} />
        </div>
      )}

      {(live || ((r.status === 'ready' || r.status === 'expired') && !r.feedbackGiven)) && (
        <div className="mt-4 flex flex-wrap gap-2">
          {(r.status === 'ready' || r.status === 'expired') && !r.feedbackGiven && (
            <Button variant="secondary" className="flex-1" onClick={onFeedback}>
              <MessageSquare className="size-5" aria-hidden />
              {t('wasAvailable')}
            </Button>
          )}
          {live && p && (
            <LinkButton href={telLink(p.phone)} aria-label={`${t('call')} ${p.name}`} className="px-4">
              <Phone className="size-5" aria-hidden />
            </LinkButton>
          )}
          {live && (
            <Button
              variant="danger"
              onClick={async () => {
                await cancelReservationRequest(r.id).catch(() => null)
                cancel(r.id)
              }}
            >
              {t('cancelHold')}
            </Button>
          )}
        </div>
      )}
    </article>
  )
}
