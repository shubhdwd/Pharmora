import React, { useMemo } from 'react'
import { Award, ChevronRight, Clock, ShoppingBag, XCircle } from 'lucide-react'

import { AppShell } from '../shared/medifind/components/AppShell'
import { Button } from '../shared/medifind/components/Button'
import { ConfidenceTag } from '../shared/medifind/components/ConfidenceTag'
import { ErrorState } from '../shared/medifind/components/EmptyState'
import { Skeleton } from '../shared/medifind/components/Skeleton'
import { StatusBadge } from '../shared/medifind/components/StatusBadge'
import { localizeBrand, localizePharmacyName } from '../shared/medifind/i18n/medicineLocale'
import { useT } from '../shared/medifind/i18n/useT'
import { formatKm } from '../shared/medifind/lib/geo'
import { useAsync, type LoadState } from '../shared/medifind/lib/useAsync'
import type { Navigate } from '../shared/medifind/nav'
import { getBestPharmacy } from '../shared/medifind/services/api'
import { useAppStore } from '../shared/medifind/store/useAppStore'

type Props = Partial<typeof args> & { onNavigate?: Navigate; onBack?: () => void }

export default function BestPharmacy(props: Props) {
  const { state, onNavigate, onBack } = { ...args, ...props }
  const t = useT()
  const location = useAppStore((s) => s.location)
  const items = useAppStore((s) => s.items)
  const ids = useMemo(() => items.map((i) => i.medicineId).filter((x): x is string => !!x), [items])
  const forced: LoadState | null = state === 'default' ? null : (state as LoadState)
  const res = useAsync(() => getBestPharmacy(ids, location), [ids.join(), location], forced)
  const best = res.data?.best
  const missing = res.data?.missing ?? []

  return (
    <AppShell title={t('bestTitle')} onBack={onBack} tab={null} onNavigate={onNavigate} disclaimer={res.state === 'ready'}>
      {res.state === 'loading' && (
        <div role="status" className="space-y-3 p-4">
          <span className="sr-only">{t('loading')}</span>
          <Skeleton className="h-64 w-full rounded-2xl" />
          <Skeleton className="h-32 w-full rounded-2xl" />
        </div>
      )}
      {(res.state === 'error' || res.state === 'offline') && <ErrorState kind={res.state} onRetry={res.reload} />}

      {res.state === 'ready' && best && (
        <div className="space-y-6 px-4 pb-4 pt-4">
          {/* The winner */}
          <section className="overflow-hidden rounded-3xl bg-surface shadow-md ring-2 ring-primary">
            <div className="bg-primary px-5 py-4 text-white">
              <p className="flex items-center gap-2 text-sm font-semibold text-white/90">
                <Award className="size-4" aria-hidden />
                {best.availableCount === best.totalCount ? t('bestAll') : t('hasXofY', { n: `${best.availableCount}/${best.totalCount}` })}
              </p>
              <h2 className="mt-1 text-2xl font-bold leading-tight">{localizePharmacyName(best.pharmacy.name, useAppStore.getState().lang)}</h2>
              <p className="mt-1 flex flex-wrap items-center gap-x-2 text-base text-white/90">
                <span>{formatKm(best.distanceKm)}</span>
                <span aria-hidden>·</span>
                <span className="inline-flex items-center gap-1">
                  <Clock className="size-4" aria-hidden />
                  {best.isOpen ? t('open') : t('closed')}
                </span>
              </p>
            </div>
            <ul className="divide-y divide-line px-5">
              {best.items.map((i) => (
                <li key={i.medicineId} className="flex flex-wrap items-center justify-between gap-2 py-3">
                  <span className="text-base font-medium text-ink">{localizeBrand(i.name, useAppStore.getState().lang)}</span>
                  <StatusBadge status={i.stock?.status ?? 'out'} size="sm" />
                </li>
              ))}
            </ul>
            <div className="space-y-3 border-t border-line px-5 py-4">
              <ConfidenceTag confidence={best.confidence} lastSynced={best.lastSynced} />
              <div className="grid grid-cols-2 gap-2">
                <Button onClick={() => onNavigate?.('reserve', { pharmacyId: best.pharmacy.id })}>
                  <ShoppingBag className="size-5" aria-hidden />
                  {t('reserve')}
                </Button>
                <Button variant="secondary" onClick={() => onNavigate?.('pharmacy', { id: best.pharmacy.id })}>
                  {t('viewDetails')}
                </Button>
              </div>
            </div>
          </section>

          {/* What's missing and where else to get it */}
          {missing.length > 0 && (
            <section aria-labelledby="missing-h">
              <h2 id="missing-h" className="mb-3 text-lg font-semibold text-ink">
                {t('missingHere')}
              </h2>
              <div className="space-y-4">
                {missing.map((m) => (
                  <div key={m.medicineId}>
                    <p className="mb-2 flex items-center gap-2 text-base font-semibold text-ink">
                      <XCircle className="size-5 text-out" aria-hidden />
                      {localizeBrand(m.name, useAppStore.getState().lang)}
                    </p>
                    {m.elsewhere.length === 0 ? (
                      <div className="rounded-2xl bg-soft p-4">
                        <p className="text-base text-muted">{t('noneElsewhere')}</p>
                        <div className="mt-3 flex flex-wrap gap-2">
                          <Button variant="secondary" onClick={() => onNavigate?.('alerts', { create: m.medicineId })}>
                            {t('notifyMe')}
                          </Button>
                          <Button variant="ghost" onClick={() => onNavigate?.('substitutes', { medicineId: m.medicineId })}>
                            {t('seeSubstitutes')}
                          </Button>
                        </div>
                      </div>
                    ) : (
                      <ul className="divide-y divide-line rounded-2xl bg-surface ring-1 ring-line/70">
                        {m.elsewhere.map(({ match, stock }) => (
                          <li key={match.pharmacy.id}>
                            <button
                              onClick={() => onNavigate?.('pharmacy', { id: match.pharmacy.id })}
                              className="flex min-h-16 w-full items-center gap-3 px-4 py-3 text-left hover:bg-soft"
                            >
                              <span className="min-w-0 flex-1">
                                <span className="block text-base font-semibold text-ink">{localizePharmacyName(match.pharmacy.name, useAppStore.getState().lang)}</span>
                                <span className="mt-1 flex flex-wrap items-center gap-2 text-sm text-muted">
                                  {formatKm(match.distanceKm)}
                                  {stock && <StatusBadge status={stock.status} size="sm" />}
                                </span>
                              </span>
                              <ChevronRight className="size-5 shrink-0 text-faint" aria-hidden />
                            </button>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                ))}
              </div>
            </section>
          )}
        </div>
      )}
    </AppShell>
  )
}

export const args = {
  state: 'default',
}

export const argTypes = {
  state: { control: 'select', options: ['default', 'loading', 'error', 'offline'] },
}
