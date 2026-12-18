import React, { useMemo, useState } from 'react'
import { Award, BellPlus, ChevronRight, List, Map as MapIcon, SearchX, SlidersHorizontal } from 'lucide-react'

import { AppShell } from '../shared/medifind/components/AppShell'
import { BottomSheet } from '../shared/medifind/components/BottomSheet'
import { Button } from '../shared/medifind/components/Button'
import { EmptyState, ErrorState } from '../shared/medifind/components/EmptyState'
import { PharmacyCard } from '../shared/medifind/components/PharmacyCard'
import { PharmacyMap } from '../shared/medifind/components/PharmacyMap'
import { LoadingList } from '../shared/medifind/components/Skeleton'
import { localizeBrand } from '../shared/medifind/i18n/medicineLocale'
import { useT } from '../shared/medifind/i18n/useT'
import { useAsync, type LoadState } from '../shared/medifind/lib/useAsync'
import type { Navigate } from '../shared/medifind/nav'
import { findPharmacies, type PharmacyFilters, type SortBy } from '../shared/medifind/services/api'
import { useAppStore } from '../shared/medifind/store/useAppStore'

type Props = Partial<typeof args> & { onNavigate?: Navigate; onBack?: () => void }

export default function Results(props: Props) {
  const { state, view: initialView, onNavigate, onBack } = { ...args, ...props }
  const t = useT()
  const location = useAppStore((s) => s.location)
  const storeItems = useAppStore((s) => s.items)
  const [view, setView] = useState<'list' | 'map'>(initialView as 'list' | 'map')
  const [filters, setFilters] = useState<PharmacyFilters>({ openNow: false, hasAll: false, radiusKm: null, sortBy: 'best' })
  const [sheet, setSheet] = useState(false)
  const [selected, setSelected] = useState<string | null>(null)

  // The 'empty' review state searches a medicine that is out everywhere nearby.
  const medicineIds = useMemo(
    () => (state === 'empty' ? ['m17'] : storeItems.map((i) => i.medicineId).filter((x): x is string => !!x)),
    [state, storeItems],
  )
  const forced: LoadState | null = state === 'loading' || state === 'error' || state === 'offline' ? state : null
  const res = useAsync(() => findPharmacies(medicineIds, location, filters), [medicineIds.join(), location, JSON.stringify(filters)], forced)
  const rows = res.data ?? []
  const title = medicineIds.length === 1 ? localizeBrand(storeItems.find((i) => i.medicineId === medicineIds[0])?.name ?? 'Moxikind-CV 625', useAppStore.getState().lang) : t('medicinesCount', { n: medicineIds.length })
  const firstMissing = medicineIds[0]
  const selectedMatch = rows.find((r) => r.pharmacy.id === selected) ?? null
  const activeCount = [filters.openNow, filters.hasAll, filters.radiusKm, filters.sortBy !== 'best'].filter(Boolean).length

  return (
    <AppShell title={`${t('results')} · ${title}`} onBack={onBack} tab={null} onNavigate={onNavigate}>
      {/* Controls */}
      <div className="sticky top-0 z-[500] space-y-3 bg-canvas px-4 pb-3 pt-3">
        <div role="tablist" aria-label={`${t('map')} / ${t('list')}`} className="grid grid-cols-2 rounded-2xl bg-soft p-1">
          {(['list', 'map'] as const).map((v) => (
            <button
              key={v}
              role="tab"
              aria-selected={view === v}
              onClick={() => setView(v)}
              className={`flex min-h-11 items-center justify-center gap-2 rounded-xl text-base font-semibold transition-[background-color,color] duration-150 ease-out ${
                view === v ? 'bg-surface text-ink shadow-sm' : 'text-muted'
              }`}
            >
              {v === 'list' ? <List className="size-5" aria-hidden /> : <MapIcon className="size-5" aria-hidden />}
              {t(v)}
            </button>
          ))}
        </div>
        <div className="-mx-4 flex gap-2 overflow-x-auto px-4 pb-0.5">
          <Chip on={!!filters.openNow} onClick={() => setFilters((f) => ({ ...f, openNow: !f.openNow }))}>
            {t('openNow')}
          </Chip>
          <Chip on={!!filters.hasAll} onClick={() => setFilters((f) => ({ ...f, hasAll: !f.hasAll }))}>
            {t('hasAll')}
          </Chip>
          <button
            onClick={() => setSheet(true)}
            className="flex min-h-11 shrink-0 items-center gap-2 rounded-full bg-surface px-4 text-base font-medium text-ink ring-1 ring-line hover:bg-soft"
          >
            <SlidersHorizontal className="size-4" aria-hidden />
            {t('filters')}
            {activeCount > 0 && (
              <span className="rounded-full bg-primary px-1.5 text-sm text-white">{activeCount}</span>
            )}
          </button>
        </div>
      </div>

      {res.state === 'loading' && (
        <div className="px-4">
          <LoadingList count={4} label={t('loading')} />
        </div>
      )}
      {(res.state === 'error' || res.state === 'offline') && <ErrorState kind={res.state} onRetry={res.reload} />}

      {res.state === 'ready' && rows.length === 0 && (
        <EmptyState icon={<SearchX className="size-7" aria-hidden />} title={t('notFound')} body={t('notFoundBody')}>
          <Button onClick={() => onNavigate?.('alerts', { create: firstMissing })}>
            <BellPlus className="size-5" aria-hidden />
            {t('notifyMe')}
          </Button>
          <Button variant="secondary" onClick={() => onNavigate?.('substitutes', { medicineId: firstMissing })}>
            {t('seeSubstitutes')}
          </Button>
        </EmptyState>
      )}

      {res.state === 'ready' && rows.length > 0 && view === 'list' && (
        <div className="space-y-3 px-4 pb-6">
          {medicineIds.length > 1 && (
            <button
              onClick={() => onNavigate?.('best')}
              className="flex min-h-14 w-full items-center gap-3 rounded-2xl bg-primary-soft px-4 text-left text-primary-strong"
            >
              <Award className="size-5 shrink-0" aria-hidden />
              <span className="flex-1 text-base font-semibold">{t('bestPharmacy')}</span>
              <ChevronRight className="size-5" aria-hidden />
            </button>
          )}
          <p className="text-sm text-muted" aria-live="polite">
            {t('resultsCount', { n: rows.length })}
          </p>
          {rows.map((m) => (
            <PharmacyCard key={m.pharmacy.id} match={m} onOpen={() => onNavigate?.('pharmacy', { id: m.pharmacy.id })} />
          ))}
          <p className="pt-2 text-sm leading-relaxed text-muted">{t('disclaimer')}</p>
        </div>
      )}

      {res.state === 'ready' && rows.length > 0 && view === 'map' && (
        <div className="h-[calc(100%-124px)] min-h-[420px]">
          <PharmacyMap center={location} matches={rows} selectedId={selected} onSelect={setSelected} />
        </div>
      )}

      {/* Map pin preview */}
      <BottomSheet open={view === 'map' && !!selectedMatch} onClose={() => setSelected(null)} title={selectedMatch?.pharmacy.name ?? ''} modal={false}>
        {selectedMatch && (
          <div className="space-y-3">
            <PharmacyCard match={selectedMatch} onOpen={() => onNavigate?.('pharmacy', { id: selectedMatch.pharmacy.id })} />
            <Button className="w-full" onClick={() => onNavigate?.('pharmacy', { id: selectedMatch.pharmacy.id })}>
              {t('viewDetails')}
            </Button>
          </div>
        )}
      </BottomSheet>

      {/* Distance + sort */}
      <BottomSheet open={sheet} onClose={() => setSheet(false)} title={t('filters')}>
        <fieldset className="mb-5">
          <legend className="mb-2 text-base font-semibold text-ink">{t('sortDistance')}</legend>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            {([null, 1, 3, 5] as const).map((km) => (
              <Radio key={String(km)} on={filters.radiusKm === km} onClick={() => setFilters((f) => ({ ...f, radiusKm: km }))}>
                {km ? `${km} km` : '—'}
              </Radio>
            ))}
          </div>
        </fieldset>
        <fieldset>
          <legend className="mb-2 text-base font-semibold text-ink">{t('sortBy')}</legend>
          <div className="grid gap-2">
            {(
              [
                ['best', t('sortBest')],
                ['distance', t('sortDistance')],
                ['confidence', t('sortConfidence')],
              ] as [SortBy, string][]
            ).map(([k, label]) => (
              <Radio key={k} on={filters.sortBy === k} onClick={() => setFilters((f) => ({ ...f, sortBy: k }))}>
                {label}
              </Radio>
            ))}
          </div>
        </fieldset>
        <Button className="mt-5 w-full" onClick={() => setSheet(false)}>
          {t('done')}
        </Button>
      </BottomSheet>
    </AppShell>
  )
}

export const args = {
  state: 'default',
  view: 'list',
}

export const argTypes = {
  state: { control: 'select', options: ['default', 'loading', 'empty', 'error', 'offline'] },
  view: { control: 'radio', options: ['list', 'map'] },
}

function Chip({ on, onClick, children }: { on: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      aria-pressed={on}
      onClick={onClick}
      className={`min-h-11 shrink-0 rounded-full px-4 text-base font-medium ring-1 transition-[background-color,color] duration-150 ease-out ${
        on ? 'bg-primary text-white ring-primary' : 'bg-surface text-ink ring-line hover:bg-soft'
      }`}
    >
      {children}
    </button>
  )
}

function Radio({ on, onClick, children }: { on: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button
      role="radio"
      aria-checked={on}
      onClick={onClick}
      className={`min-h-12 rounded-2xl border px-4 text-base font-medium ${
        on ? 'border-primary bg-primary-soft text-primary-strong' : 'border-line bg-surface text-ink hover:bg-soft'
      }`}
    >
      {children}
    </button>
  )
}
