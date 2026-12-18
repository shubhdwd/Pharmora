import React, { useEffect, useMemo, useState } from 'react'
import { Check, Info, Loader2 } from 'lucide-react'
import { addMinutes, format } from 'date-fns'

import { AppShell } from '../shared/medifind/components/AppShell'
import { Button } from '../shared/medifind/components/Button'
import { ErrorState } from '../shared/medifind/components/EmptyState'
import { FeedbackSheet } from '../shared/medifind/components/FeedbackSheet'
import { ReservationTimeline } from '../shared/medifind/components/ReservationTimeline'
import { Skeleton } from '../shared/medifind/components/Skeleton'
import { StatusBadge } from '../shared/medifind/components/StatusBadge'
import { localizeBrand, localizePharmacyName } from '../shared/medifind/i18n/medicineLocale'
import { useT } from '../shared/medifind/i18n/useT'
import { useAsync, type LoadState } from '../shared/medifind/lib/useAsync'
import type { Navigate } from '../shared/medifind/nav'
import { getPharmacy, requestReservation } from '../shared/medifind/services/api'
import { useAppStore } from '../shared/medifind/store/useAppStore'

type Props = Partial<typeof args> & { onNavigate?: Navigate; onBack?: () => void }

export default function Reserve(props: Props) {
  const { pharmacyId, state, onNavigate, onBack } = { ...args, ...props }
  const t = useT()
  const location = useAppStore((s) => s.location)
  const items = useAppStore((s) => s.items)
  const addReservation = useAppStore((s) => s.addReservation)
  const cancelReservation = useAppStore((s) => s.cancelReservation)
  const [resId, setResId] = useState<string | null>(state === 'status' ? 'res-seed-1' : null)
  const reservation = useAppStore((s) => s.reservations.find((r) => r.id === resId) ?? null)
  const [selected, setSelected] = useState<string[]>([])
  const [windowMins, setWindowMins] = useState<30 | 60 | 120>(60)
  const [sending, setSending] = useState(false)
  const [feedbackOpen, setFeedbackOpen] = useState(false)

  useEffect(() => setResId(state === 'status' ? 'res-seed-1' : null), [state])

  const ids = useMemo(() => items.map((i) => i.medicineId).filter((x): x is string => !!x), [items])
  const forced: LoadState | null = state === 'loading' || state === 'error' || state === 'offline' ? state : null
  const res = useAsync(() => getPharmacy(pharmacyId, ids, location), [pharmacyId, ids.join(), location], forced)
  const available = (res.data?.items ?? []).filter((i) => i.stock && i.stock.status !== 'out')

  // Pre-select everything that's available once loaded.
  useEffect(() => setSelected(available.map((i) => i.medicineId)), [res.data]) // eslint-disable-line react-hooks/exhaustive-deps

  const submit = async () => {
    const chosenItems = available
      .filter((i) => selected.includes(i.medicineId))
      .map((i) => ({ medicineId: i.medicineId, name: i.name }))
    if (chosenItems.length === 0) return
    setSending(true)
    const result = await requestReservation({
      pharmacyId,
      pickupWindowMins: windowMins,
      items: chosenItems,
    }).catch(() => null)
    setSending(false)
    if (!result?.ok) return
    const id = addReservation(
      {
        pharmacyId,
        pickupWindowMins: windowMins,
        items: chosenItems,
      },
      result.id,
    )
    setResId(id)
  }

  // ---- Status view (after requesting) ----
  if (reservation) {
    const holdUntil = format(addMinutes(new Date(reservation.createdAt), reservation.pickupWindowMins), 'h:mm a')
    const live = ['requested', 'confirmed', 'ready'].includes(reservation.status)
    return (
      <AppShell title={t('reserveTitle')} onBack={onBack} tab={null} onNavigate={onNavigate}>
        <div className="space-y-5 px-4 pb-6 pt-5">
          <section className="rounded-2xl bg-surface p-5 ring-1 ring-line/70">
            <p className="text-sm text-muted">{res.data?.pharmacy.name}</p>
            <h2 className="mt-0.5 text-2xl font-bold text-ink" aria-live="polite">
              {t(reservation.status)}
            </h2>
            {reservation.status === 'requested' && (
              <p className="mt-1 flex items-center gap-2 text-base text-muted">
                <Loader2 className="size-4 animate-spin" aria-hidden />
                {t('waitingPharmacy')}
              </p>
            )}
            {live && reservation.status !== 'requested' && (
              <p className="mt-1 text-base text-muted">{t('holdUntil', { n: holdUntil })}</p>
            )}
            <div className="mt-5">
              <ReservationTimeline reservation={reservation} />
            </div>
          </section>

          <section className="rounded-2xl bg-surface p-5 ring-1 ring-line/70">
            <h3 className="mb-2 text-base font-semibold text-ink">{t('items', { n: reservation.items.length })}</h3>
            <ul className="space-y-1.5">
              {reservation.items.map((i) => (
                <li key={i.medicineId} className="flex items-center gap-2 text-base text-ink">
                  <Check className="size-4 text-primary" aria-hidden />
                  {localizeBrand(i.name, useAppStore.getState().lang)}
                </li>
              ))}
            </ul>
          </section>

          <div className="grid gap-2">
            {reservation.status === 'ready' && (
              <Button variant="secondary" onClick={() => setFeedbackOpen(true)}>
                {t('giveFeedback')}
              </Button>
            )}
            <Button onClick={() => onNavigate?.('reservations')}>{t('viewReservations')}</Button>
            {live && (
              <Button variant="danger" onClick={() => cancelReservation(reservation.id)}>
                {t('cancelHold')}
              </Button>
            )}
          </div>
        </div>
        <FeedbackSheet open={feedbackOpen} onClose={() => setFeedbackOpen(false)} pharmacyId={pharmacyId} reservationId={reservation.id} />
      </AppShell>
    )
  }

  // ---- Selection view ----
  return (
    <AppShell
      title={t('reserveTitle')}
      onBack={onBack}
      tab={null}
      onNavigate={onNavigate}
      bottomBar={
        res.state === 'ready' && (
          <Button className="w-full" disabled={!selected.length || sending} onClick={submit}>
            {sending ? t('loading') + '…' : t('confirmReserve')}
          </Button>
        )
      }
    >
      {res.state === 'loading' && (
        <div role="status" className="space-y-3 p-4">
          <span className="sr-only">{t('loading')}</span>
          <Skeleton className="h-6 w-2/3" />
          <Skeleton className="h-48 w-full rounded-2xl" />
          <Skeleton className="h-24 w-full rounded-2xl" />
        </div>
      )}
      {(res.state === 'error' || res.state === 'offline') && <ErrorState kind={res.state} onRetry={res.reload} />}

      {res.state === 'ready' && res.data && (
        <div className="space-y-6 px-4 pb-6 pt-4">
          <h2 className="text-xl font-bold text-ink">{localizePharmacyName(res.data.pharmacy.name, useAppStore.getState().lang)}</h2>

          <fieldset>
            <legend className="mb-2 text-base font-semibold text-ink">{t('selectItems')}</legend>
            <ul className="divide-y divide-line overflow-hidden rounded-2xl bg-surface ring-1 ring-line/70">
              {res.data.items.map((i) => {
                const disabled = !i.stock || i.stock.status === 'out'
                const on = selected.includes(i.medicineId)
                return (
                  <li key={i.medicineId}>
                    <label className={`flex min-h-14 items-center gap-3 px-4 py-3 ${disabled ? 'opacity-70' : 'cursor-pointer hover:bg-soft'}`}>
                      <input
                        type="checkbox"
                        checked={on}
                        disabled={disabled}
                        onChange={() => setSelected((s) => (on ? s.filter((x) => x !== i.medicineId) : [...s, i.medicineId]))}
                        className="size-5 shrink-0 accent-[var(--color-primary)]"
                      />
                      <span className="min-w-0 flex-1 text-base font-medium text-ink">{localizeBrand(i.name, useAppStore.getState().lang)}</span>
                      <StatusBadge status={i.stock?.status ?? 'out'} size="sm" />
                    </label>
                  </li>
                )
              })}
            </ul>
          </fieldset>

          <fieldset>
            <legend className="mb-2 text-base font-semibold text-ink">{t('pickupWindow')}</legend>
            <div role="radiogroup" className="grid grid-cols-3 gap-2">
              {([30, 60, 120] as const).map((m) => (
                <button
                  key={m}
                  role="radio"
                  aria-checked={windowMins === m}
                  onClick={() => setWindowMins(m)}
                  className={`min-h-12 rounded-2xl border text-base font-semibold ${
                    windowMins === m ? 'border-primary bg-primary-soft text-primary-strong' : 'border-line bg-surface text-ink hover:bg-soft'
                  }`}
                >
                  {t('mins', { n: m })}
                </button>
              ))}
            </div>
          </fieldset>

          <p className="flex gap-2 rounded-2xl bg-soft p-4 text-sm leading-relaxed text-muted">
            <Info className="mt-0.5 size-4 shrink-0" aria-hidden />
            {t('reserveNote')}
          </p>
        </div>
      )}
    </AppShell>
  )
}

export const args = {
  pharmacyId: 'ph-02',
  state: 'select',
}

export const argTypes = {
  pharmacyId: { control: 'select', options: ['ph-01', 'ph-02', 'ph-03', 'ph-06'] },
  state: { control: 'select', options: ['select', 'status', 'loading', 'error', 'offline'] },
}
