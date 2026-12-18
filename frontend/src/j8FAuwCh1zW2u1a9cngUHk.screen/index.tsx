import React, { useEffect } from 'react'
import { AlertTriangle, ShieldAlert, Shuffle, MapPin } from 'lucide-react'

import { AppShell } from '../shared/medifind/components/AppShell'
import { Button } from '../shared/medifind/components/Button'
import { EmptyState, ErrorState } from '../shared/medifind/components/EmptyState'
import { Skeleton } from '../shared/medifind/components/Skeleton'
import { localizeBrand, localizeForm, localizeSalt } from '../shared/medifind/i18n/medicineLocale'
import { useT } from '../shared/medifind/i18n/useT'
import { formatKm } from '../shared/medifind/lib/geo'
import { useAsync, type LoadState } from '../shared/medifind/lib/useAsync'
import type { Navigate } from '../shared/medifind/nav'
import { getSubstitutes, logSubstituteEvent } from '../shared/medifind/services/api'
import { useAppStore } from '../shared/medifind/store/useAppStore'

type Props = Partial<typeof args> & { onNavigate?: Navigate; onBack?: () => void }

/**
 * Same-salt options for an unavailable medicine. Never framed as a recommendation:
 * the safety notice is always shown, restricted categories show no options at all,
 * and every view/choice is logged via logSubstituteEvent().
 */
export default function Substitutes(props: Props) {
  const { medicineId, state, onNavigate, onBack } = { ...args, ...props }
  const t = useT()
  const lang = useAppStore((s) => s.lang)
  const location = useAppStore((s) => s.location)
  const setItems = useAppStore((s) => s.setItems)
  const forced: LoadState | null = state === 'default' ? null : (state as LoadState)
  const res = useAsync(() => getSubstitutes(medicineId, location), [medicineId, location], forced)
  const data = res.data

  useEffect(() => {
    if (res.state === 'ready' && data && !data.restricted && data.options.length) {
      logSubstituteEvent('shown', data.original.id, data.options.map((o) => o.medicine.id))
    }
  }, [res.state, data])

  return (
    <AppShell title={t('substitutesTitle')} onBack={onBack} tab={null} onNavigate={onNavigate} disclaimer={res.state === 'ready'}>
      {res.state === 'loading' && (
        <div role="status" className="space-y-3 p-4">
          <span className="sr-only">{t('loading')}</span>
          <Skeleton className="h-20 w-full rounded-2xl" />
          <Skeleton className="h-16 w-full rounded-2xl" />
          <Skeleton className="h-36 w-full rounded-2xl" />
          <Skeleton className="h-36 w-full rounded-2xl" />
        </div>
      )}
      {(res.state === 'error' || res.state === 'offline') && <ErrorState kind={res.state} onRetry={res.reload} />}

      {res.state === 'ready' && data && (
        <div className="space-y-4 px-4 pb-4 pt-4">
          {/* What they searched */}
          <div className="rounded-2xl bg-surface p-4 ring-1 ring-line/70">
            <p className="text-sm text-muted">{t('originalMedicine')}</p>
            <p className="text-lg font-semibold text-ink">{localizeBrand(data.original.brand, lang)}</p>
            <p className="text-base text-muted">
              {localizeSalt(data.original.salt, lang)} · {data.original.strength} · {localizeForm(data.original.form, lang)}
            </p>
          </div>

          {data.restricted ? (
            <div role="note" className="rounded-2xl bg-low-soft p-5">
              <ShieldAlert className="size-8 text-low" aria-hidden />
              <p className="mt-3 text-lg font-semibold text-ink">{t('restrictedNotice')}</p>
              <p className="mt-1.5 text-base text-muted">{t('restrictedWhy')}</p>
              <Button variant="secondary" className="mt-4 w-full" onClick={() => onNavigate?.('alerts', { create: data.original.id })}>
                {t('notifyMe')}
              </Button>
            </div>
          ) : (
            <>
              <p role="note" className="flex gap-3 rounded-2xl bg-low-soft p-4 text-base font-medium leading-snug text-ink">
                <AlertTriangle className="mt-0.5 size-5 shrink-0 text-low" aria-hidden />
                {t('substituteNotice')}
              </p>

              {data.options.length === 0 ? (
                <EmptyState icon={<Shuffle className="size-7" aria-hidden />} title={t('noSubstitutes')} body={t('noSubstitutesBody')} />
              ) : (
                <ul className="space-y-3">
                  {data.options.map((o) => (
                    <li key={o.medicine.id} className="rounded-2xl bg-surface p-4 ring-1 ring-line/70">
                      <p className="text-lg font-semibold text-ink">{localizeBrand(o.medicine.brand, lang)}</p>
                      <dl className="mt-2 grid grid-cols-2 gap-x-4 gap-y-1.5 text-base">
                        <Field label="Salt" value={localizeSalt(o.medicine.salt, lang)} />
                        <Field label={t('strength')} value={o.medicine.strength} />
                        <Field label={t('form')} value={localizeForm(o.medicine.form, lang)} />
                        <Field label="Maker" value={o.medicine.manufacturer} />
                      </dl>
                      <p className={`mt-3 flex items-center gap-2 text-base font-medium ${o.nearbyInStock ? 'text-ok' : 'text-out'}`}>
                        <MapPin className="size-4" aria-hidden />
                        {o.nearbyInStock
                          ? `${t('availableAt', { n: o.nearbyInStock })} · ${t('nearestAt', { n: formatKm(o.nearestKm ?? 0) })}`
                          : t('notAvailableNearby')}
                      </p>
                      {o.nearbyInStock > 0 && (
                        <Button
                          variant="secondary"
                          className="mt-3 w-full"
                          onClick={() => {
                            logSubstituteEvent('chosen', data.original.id, [o.medicine.id])
                            setItems([{ id: 'sub', medicineId: o.medicine.id, name: o.medicine.brand, strength: o.medicine.strength, form: o.medicine.form, quantity: '—', duration: '—' }])
                            onNavigate?.('results')
                          }}
                        >
                          {t('checkAvailability')}
                        </Button>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </>
          )}
        </div>
      )}
    </AppShell>
  )
}

export const args = {
  medicineId: 'm17',
  state: 'default',
}

export const argTypes = {
  medicineId: {
    control: 'select',
    options: ['m17', 'm01', 'm04', 'm26', 'm30', 'm39'],
  },
  state: { control: 'select', options: ['default', 'loading', 'error', 'offline'] },
}

function Field({ label, value }: { label: string; value: string }) {
  return (
    <div className="min-w-0">
      <dt className="text-sm text-muted">{label}</dt>
      <dd className="text-ink">{value}</dd>
    </div>
  )
}
