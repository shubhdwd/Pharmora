import React, { useMemo, useState } from 'react'
import { Clock, MapPin, Navigation, Phone, ShoppingBag, Flag, Shuffle } from 'lucide-react'

import { AppShell } from '../shared/medifind/components/AppShell'
import { BottomSheet } from '../shared/medifind/components/BottomSheet'
import { Button, LinkButton } from '../shared/medifind/components/Button'
import { ConfidenceTag } from '../shared/medifind/components/ConfidenceTag'
import { EmptyState, ErrorState } from '../shared/medifind/components/EmptyState'
import { Skeleton } from '../shared/medifind/components/Skeleton'
import { StatusBadge } from '../shared/medifind/components/StatusBadge'
import { localizeBrand, localizeLocation, localizePharmacyName } from '../shared/medifind/i18n/medicineLocale'
import { useT } from '../shared/medifind/i18n/useT'
import { formatKm, formatTime, mapsLink, telLink } from '../shared/medifind/lib/geo'
import { useAsync, type LoadState } from '../shared/medifind/lib/useAsync'
import type { Navigate } from '../shared/medifind/nav'
import { getPharmacy, reportAvailability } from '../shared/medifind/services/api'
import { useAppStore } from '../shared/medifind/store/useAppStore'

type Props = Partial<typeof args> & { onNavigate?: Navigate; onBack?: () => void }

export default function PharmacyDetail(props: Props) {
  const { pharmacyId, state, onNavigate, onBack } = { ...args, ...props }
  const t = useT()
  const location = useAppStore((s) => s.location)
  const items = useAppStore((s) => s.items)
  const showToast = useAppStore((s) => s.showToast)
  const [reportOpen, setReportOpen] = useState(false)
  const medicineIds = useMemo(() => items.map((i) => i.medicineId).filter((x): x is string => !!x), [items])
  const forced: LoadState | null = state === 'default' ? null : (state as LoadState)
  const res = useAsync(() => getPharmacy(pharmacyId, medicineIds, location), [pharmacyId, medicineIds.join(), location], forced)
  const m = res.data
  const anyAvailable = !!m && m.availableCount > 0

  return (
    <AppShell
      title={m?.pharmacy.name ?? t('results')}
      onBack={onBack}
      tab={null}
      onNavigate={onNavigate}
      bottomBar={
        m && (
          <div className="grid grid-cols-[1fr_auto_auto] gap-2">
            <Button disabled={!anyAvailable} onClick={() => onNavigate?.('reserve', { pharmacyId })}>
              <ShoppingBag className="size-5" aria-hidden />
              {t('reserve')}
            </Button>
            <LinkButton href={telLink(m.pharmacy.phone)} aria-label={`${t('call')} ${m.pharmacy.name}`} className="px-4">
              <Phone className="size-5" aria-hidden />
              <span className="sr-only sm:not-sr-only">{t('call')}</span>
            </LinkButton>
            <LinkButton href={mapsLink(m.pharmacy)} target="_blank" rel="noreferrer" aria-label={t('directions')} className="px-4">
              <Navigation className="size-5" aria-hidden />
              <span className="sr-only sm:not-sr-only">{t('directions')}</span>
            </LinkButton>
          </div>
        )
      }
    >
      {res.state === 'loading' && (
        <div role="status" className="space-y-4 p-4">
          <span className="sr-only">{t('loading')}</span>
          <Skeleton className="h-7 w-3/4" />
          <Skeleton className="h-4 w-1/2" />
          <Skeleton className="h-24 w-full rounded-2xl" />
          <Skeleton className="h-48 w-full rounded-2xl" />
        </div>
      )}
      {(res.state === 'error' || res.state === 'offline') && <ErrorState kind={res.state} onRetry={res.reload} />}
      {res.state === 'ready' && !m && <EmptyState icon={<MapPin className="size-7" aria-hidden />} title={t('notFound')} />}

      {res.state === 'ready' && m && (
        <div className="space-y-5 px-4 pb-6 pt-4">
          {/* Identity */}
          <section>
            <h2 className="text-2xl font-bold leading-tight text-ink">{localizePharmacyName(m.pharmacy.name, useAppStore.getState().lang)}</h2>
            <p className="mt-1 flex flex-wrap items-center gap-x-2 text-base text-muted">
              <span className={`inline-flex items-center gap-1 font-semibold ${m.isOpen ? 'text-ok' : 'text-out'}`}>
                <Clock className="size-4" aria-hidden />
                {m.isOpen ? t('open') : t('closed')}
              </span>
              <span aria-hidden>·</span>
              <span>{formatKm(m.distanceKm)}</span>
            </p>
            <dl className="mt-4 divide-y divide-line rounded-2xl bg-surface px-4 ring-1 ring-line/70">
              <Row icon={<MapPin className="size-5" aria-hidden />} label={localizeLocation(m.pharmacy.area, useAppStore.getState().lang)}>
                {m.pharmacy.address}
              </Row>
              <Row icon={<Clock className="size-5" aria-hidden />} label={t('timings')}>
                {m.pharmacy.open24h ? t('open24h') : `${formatTime(m.pharmacy.opensAt)} – ${formatTime(m.pharmacy.closesAt)}`}
              </Row>
              <Row icon={<Phone className="size-5" aria-hidden />} label={t('call')}>
                <a href={telLink(m.pharmacy.phone)} className="font-semibold text-primary underline-offset-2 hover:underline">
                  {m.pharmacy.phone}
                </a>
              </Row>
            </dl>
          </section>

          {/* Medicines */}
          <section aria-labelledby="meds-h">
            <div className="mb-2 flex items-baseline justify-between">
              <h2 id="meds-h" className="text-lg font-semibold text-ink">
                {t('yourMedicines')}
              </h2>
              <span className="text-sm font-semibold text-muted">{t('hasXofY', { n: `${m.availableCount}/${m.totalCount}` })}</span>
            </div>
            <ul className="divide-y divide-line overflow-hidden rounded-2xl bg-surface ring-1 ring-line/70">
              {m.items.map((i) => (
                <li key={i.medicineId} className="px-4 py-3.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-base font-semibold text-ink">{localizeBrand(i.name, useAppStore.getState().lang)}</span>
                    <StatusBadge status={i.stock?.status ?? 'out'} size="sm" />
                  </div>
                  {i.stock && (
                    <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1">
                      {i.stock.status !== 'out' && (
                        <span className="text-sm font-medium text-ink">{i.stock.quantityBand}</span>
                      )}
                      <ConfidenceTag confidence={i.stock.confidence} lastSynced={i.stock.lastSynced} />
                    </div>
                  )}
                  {(!i.stock || i.stock.status === 'out') && (
                    <button
                      onClick={() => onNavigate?.('substitutes', { medicineId: i.medicineId })}
                      className="mt-1 inline-flex min-h-11 items-center gap-1.5 text-base font-semibold text-primary"
                    >
                      <Shuffle className="size-4" aria-hidden />
                      {t('seeSubstitutes')}
                    </button>
                  )}
                </li>
              ))}
            </ul>
          </section>

          <button
            onClick={() => setReportOpen(true)}
            className="inline-flex min-h-11 items-center gap-2 text-base font-semibold text-primary underline-offset-2 hover:underline"
          >
            <Flag className="size-4" aria-hidden />
            {t('reportAvailability')}
          </button>
          <p className="text-sm leading-relaxed text-muted">{t('disclaimer')}</p>
        </div>
      )}

      <BottomSheet open={reportOpen} onClose={() => setReportOpen(false)} title={t('reportAvailability')}>
        <ul className="divide-y divide-line">
          {m?.items.map((i) => (
            <li key={i.medicineId} className="flex flex-wrap items-center justify-between gap-2 py-3">
              <span className="text-base font-medium text-ink">{localizeBrand(i.name, useAppStore.getState().lang)}</span>
              <span className="flex gap-2">
                {(['in_stock', 'out'] as const).map((s) => (
                  <button
                    key={s}
                    onClick={async () => {
                      await reportAvailability(pharmacyId, i.medicineId, s).catch(() => null)
                      setReportOpen(false)
                      showToast(t('reportThanks'))
                    }}
                    className="min-h-11 rounded-xl border border-line px-3 text-sm font-semibold text-ink hover:bg-soft"
                  >
                    {s === 'in_stock' ? t('inStock') : t('out')}
                  </button>
                ))}
              </span>
            </li>
          ))}
        </ul>
      </BottomSheet>
    </AppShell>
  )
}

export const args = {
  pharmacyId: 'ph-01',
  state: 'default',
}

export const argTypes = {
  pharmacyId: { control: 'select', options: ['ph-01', 'ph-02', 'ph-03', 'ph-04', 'ph-06', 'ph-10'] },
  state: { control: 'select', options: ['default', 'loading', 'error', 'offline'] },
}

function Row({ icon, label, children }: { icon: React.ReactNode; label: string; children: React.ReactNode }) {
  return (
    <div className="flex gap-3 py-3">
      <span className="mt-0.5 text-primary">{icon}</span>
      <div className="min-w-0">
        <dt className="text-sm text-muted">{label}</dt>
        <dd className="text-base text-ink">{children}</dd>
      </div>
    </div>
  )
}
