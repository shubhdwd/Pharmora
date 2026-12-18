import React, { useMemo, useState } from 'react'
import { Phone, Search, Siren, X, Navigation } from 'lucide-react'

import { ErrorState, EmptyState } from '../shared/medifind/components/EmptyState'
import { LanguageSwitcher } from '../shared/medifind/components/LanguageSwitcher'
import { Skeleton } from '../shared/medifind/components/Skeleton'
import { StatusBadge } from '../shared/medifind/components/StatusBadge'
import { localizeBrand, localizePharmacyName } from '../shared/medifind/i18n/medicineLocale'
import { useT } from '../shared/medifind/i18n/useT'
import { formatKm, mapsLink, telLink } from '../shared/medifind/lib/geo'
import { useAsync, type LoadState } from '../shared/medifind/lib/useAsync'
import { MEDICINES } from '../shared/medifind/mock/medicines'
import { findEmergency, getCriticalMedicines, medicineById } from '../shared/medifind/services/api'
import { fuzzySearch } from '../shared/medifind/lib/fuzzy'
import { useAppStore } from '../shared/medifind/store/useAppStore'

type Props = Partial<typeof args> & { onExit?: () => void }

/** Simplified UI: critical medicines only, open-now pharmacies by distance, one-tap call. */
export default function Emergency(props: Props) {
  const { medicineId: initial, state, onExit } = { ...args, ...props }
  const t = useT()
  const lang = useAppStore((s) => s.lang)
  const location = useAppStore((s) => s.location)
  const criticalAsync = useAsync(getCriticalMedicines, [])
  const critical = useMemo(
    () => (criticalAsync.state === 'ready' && criticalAsync.data?.length ? criticalAsync.data : MEDICINES.filter((m) => m.critical)),
    [criticalAsync.state, criticalAsync.data],
  )
  const [query, setQuery] = useState('')
  const [medicineId, setMedicineId] = useState<string | null>(initial || null)
  const med = medicineById(medicineId)
  const forced: LoadState | null = state === 'default' ? null : (state as LoadState)
  const res = useAsync(() => findEmergency(medicineId, location), [medicineId, location], forced)
  const options = query.trim().length >= 2 ? fuzzySearch(query, critical, 6) : critical.slice(0, 6)

  return (
    <div className="relative flex h-[100dvh] w-full flex-col overflow-hidden bg-canvas">
      <header className="flex items-center gap-2 bg-alert px-3 py-3 text-white sm:px-6">
          <Siren className="size-6 shrink-0" aria-hidden />
          <h1 className="min-w-0 flex-1 truncate text-base font-bold sm:text-xl">{t('emergencyTitle')}</h1>
          <LanguageSwitcher />
          <button onClick={onExit} className="flex min-h-11 shrink-0 items-center gap-1 rounded-full bg-white/15 px-3 text-sm font-semibold hover:bg-white/25 sm:text-base">
            <X className="size-5" aria-hidden />
            {t('exitEmergency')}
          </button>
        </header>

        <main className="min-h-0 flex-1 overflow-y-auto px-4 pb-6 pt-4">
          <label htmlFor="em-search" className="text-xl font-bold text-ink">
            {t('emergencySearch')}
          </label>
          <div className="mt-3 flex items-center gap-2 rounded-2xl bg-surface px-4 ring-2 ring-alert/40 focus-within:ring-alert">
            <Search className="size-6 text-alert" aria-hidden />
            <input
              id="em-search"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={t('emergencyPlaceholder')}
              className="min-h-16 min-w-0 flex-1 bg-transparent text-xl text-ink placeholder:text-faint focus:outline-none"
            />
          </div>
          <div className="mt-3 flex flex-wrap gap-2">
            {options.map((m) => (
              <button
                key={m.id}
                aria-pressed={medicineId === m.id}
                onClick={() => setMedicineId(medicineId === m.id ? null : m.id)}
                className={`min-h-12 rounded-full px-4 text-base font-semibold ring-1 ${
                  medicineId === m.id ? 'bg-alert text-white ring-alert' : 'bg-surface text-ink ring-line hover:bg-alert-soft'
                }`}
              >
                {localizeBrand(m.brand, lang)}
              </button>
            ))}
          </div>

          <p className="mt-5 text-base font-medium text-muted">{t('emergencyHint')}</p>

          <div className="mt-3 space-y-3">
            {res.state === 'loading' && (
              <div role="status" className="space-y-3">
                <span className="sr-only">{t('loading')}</span>
                {[0, 1, 2].map((i) => (
                  <Skeleton key={i} className="h-36 w-full rounded-2xl" />
                ))}
              </div>
            )}
            {(res.state === 'error' || res.state === 'offline') && <ErrorState kind={res.state} onRetry={res.reload} />}
            {res.state === 'ready' && res.data!.length === 0 && (
              <EmptyState icon={<Search className="size-7" aria-hidden />} title={t('notFound')} body={t('notFoundBody')} />
            )}
            {res.state === 'ready' &&
              res.data!.map((r) => {
                const stock = r.items[0]?.stock
                return (
                  <article key={r.pharmacy.id} className="rounded-2xl bg-surface p-4 shadow-sm ring-1 ring-line/70">
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <h2 className="text-lg font-semibold text-ink">{localizePharmacyName(r.pharmacy.name, lang)}</h2>
                        <p className="text-base text-muted">
                          {formatKm(r.distanceKm)} · <span className="font-semibold text-ok">{t('open')}</span>
                        </p>
                      </div>
                      {med && stock && <StatusBadge status={stock.status} size="sm" />}
                    </div>
                    <div className="mt-3 grid grid-cols-[1fr_auto] gap-2">
                      <a
                        href={telLink(r.pharmacy.phone)}
                        className="flex min-h-14 items-center justify-center gap-2 rounded-2xl bg-alert text-lg font-bold text-white hover:brightness-95"
                      >
                        <Phone className="size-6" aria-hidden />
                        {t('callNow')}
                      </a>
                      <a
                        href={mapsLink(r.pharmacy)}
                        target="_blank"
                        rel="noreferrer"
                        aria-label={`${t('directions')}: ${r.pharmacy.name}`}
                        className="flex min-h-14 w-14 items-center justify-center rounded-2xl border border-line text-ink hover:bg-soft"
                      >
                        <Navigation className="size-6" aria-hidden />
                      </a>
                    </div>
                  </article>
                )
              })}
          </div>
          <p className="mt-6 text-sm leading-relaxed text-muted">{t('disclaimer')}</p>
        </main>
    </div>
  )
}

export const args = {
  medicineId: 'm26',
  state: 'default',
}

export const argTypes = {
  medicineId: { control: 'select', options: ['', 'm26', 'm24', 'm30', 'm37'] },
  state: { control: 'select', options: ['default', 'loading', 'error', 'offline'] },
}
