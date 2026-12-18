import React, { useEffect, useState } from 'react'
import { AlertTriangle, Flame, Layers, Map as MapIcon, MapPin, SearchX } from 'lucide-react'

import { Shell } from '../shared/pharmacy/components/Shell'
import { Card, CardHeader, Chip, ErrorState, PageHeader, SkeletonRows, StatusChip, cn, inputCls } from '../shared/pharmacy/components/ui'
import type { Navigate } from '../shared/pharmacy/nav'
import { MEDICINES, getAreaMap } from '../shared/pharmacy/services/api'
import { useAsync } from '../shared/pharmacy/useAsync'
import { AreaHeatMap, type HeatMode } from './components/AreaHeatMap'
import { UnmetDemandPanel } from './components/UnmetDemandPanel'

type Props = Partial<typeof args> & { onNavigate?: Navigate; initialTab?: 'map' | 'unmet' }

export default function AreaMap(props: Props) {
  const { state, onNavigate, initialTab } = { ...args, ...props }
  const [tab, setTab] = useState<'map' | 'unmet'>(initialTab ?? 'map')
  const [medicineId, setMedicineId] = useState<string>(MEDICINES[0]?.id ?? 'm01')
  const [heatMode, setHeatMode] = useState<HeatMode>('shortage')
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const { state: load, data, reload } = useAsync(() => getAreaMap(medicineId || null), [medicineId], state === 'default' ? null : state)

  useEffect(() => {
    if (initialTab) setTab(initialTab)
  }, [initialTab])

  return (
    <Shell active="map" onNavigate={onNavigate}>
      <PageHeader
        title="Area & demand"
        helper="Check neighbourhood heat map coverage, shortages, and unmet local searches within 3 km."
        actions={
          tab === 'map' ? (
            <select
              aria-label="Filter by medicine"
              value={medicineId}
              onChange={(e) => setMedicineId(e.target.value)}
              className={inputCls + ' w-full sm:w-64'}
            >
              <option value="">All pharmacies</option>
              {MEDICINES.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.brand} ({m.strength})
                </option>
              ))}
            </select>
          ) : undefined
        }
      />

      <div className="mt-5 inline-flex gap-1 rounded-xl border border-border bg-surface p-1" role="tablist" aria-label="Area views">
        <button
          type="button"
          role="tab"
          aria-selected={tab === 'map'}
          onClick={() => setTab('map')}
          className={cn(
            'inline-flex h-9 items-center gap-2 rounded-lg px-4 text-sm font-medium transition-colors',
            tab === 'map' ? 'bg-primary text-white' : 'text-muted hover:text-text',
          )}
        >
          <MapIcon className="size-4" aria-hidden />
          Heat map
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === 'unmet'}
          onClick={() => setTab('unmet')}
          className={cn(
            'inline-flex h-9 items-center gap-2 rounded-lg px-4 text-sm font-medium transition-colors',
            tab === 'unmet' ? 'bg-primary text-white' : 'text-muted hover:text-text',
          )}
        >
          <SearchX className="size-4" aria-hidden />
          Unmet demand
        </button>
      </div>

      {tab === 'unmet' ? (
        <UnmetDemandPanel forcedState={state} />
      ) : load === 'error' ? (
        <Card className="mt-6"><ErrorState onRetry={reload} /></Card>
      ) : load === 'loading' || !data ? (
        <Card className="mt-6"><SkeletonRows rows={6} /></Card>
      ) : (
        <div className="mt-6 space-y-6">
          <Card className="overflow-hidden">
            <CardHeader
              title="Neighbourhood heat map"
              helper={
                medicineId
                  ? `Showing ${heatMode === 'shortage' ? 'shortage intensity' : 'stock availability'} around ${data.self.area}${data.unmetSearches > 0 ? ` · ${data.unmetSearches} unmet searches (30 d)` : ''}`
                  : `Showing ${heatMode === 'shortage' ? 'critical medicine outages' : 'overall stock coverage'} across ${data.pharmacies.length + 1} pharmacies`
              }
              action={
                <div className="inline-flex rounded-xl border border-border bg-bg p-1" role="group" aria-label="Heat map mode">
                  <button
                    type="button"
                    onClick={() => setHeatMode('shortage')}
                    className={cn(
                      'inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors',
                      heatMode === 'shortage' ? 'bg-surface text-text shadow-xs' : 'text-muted hover:text-text',
                    )}
                  >
                    <Flame className="size-3.5 text-danger" aria-hidden />
                    Shortage heat
                  </button>
                  <button
                    type="button"
                    onClick={() => setHeatMode('coverage')}
                    className={cn(
                      'inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors',
                      heatMode === 'coverage' ? 'bg-surface text-text shadow-xs' : 'text-muted hover:text-text',
                    )}
                  >
                    <Layers className="size-3.5 text-primary" aria-hidden />
                    Stock coverage
                  </button>
                </div>
              }
            />
            <div className="mt-4">
              <AreaHeatMap
                self={data.self}
                selfStatus={data.selfStatus}
                selfCriticalOut={data.selfCriticalOut}
                pharmacies={data.pharmacies}
                mode={heatMode}
                selectedId={selectedId}
                onSelect={setSelectedId}
              />
            </div>
          </Card>

          <div className="grid gap-6 lg:grid-cols-3">
            <Card className="lg:col-span-2">
              <CardHeader
                title="Nearby pharmacies"
                helper={`Centred at ${data.self.name} (${data.self.area})`}
                action={data.selfStatus ? <StatusChip status={data.selfStatus} /> : undefined}
              />
              <ul className="mt-3 divide-y divide-border">
                {data.pharmacies.map((p) => {
                  const selected = selectedId === p.pharmacy.id
                  return (
                    <li
                      key={p.pharmacy.id}
                      onClick={() => setSelectedId(p.pharmacy.id)}
                      className={cn(
                        'flex cursor-pointer flex-wrap items-center justify-between gap-3 px-5 py-3.5 transition-colors hover:bg-bg',
                        selected && 'bg-primary-tint/40',
                      )}
                    >
                      <div className="min-w-0">
                        <p className="flex items-center gap-2 font-medium text-text">
                          <MapPin className="size-4 shrink-0 text-primary" aria-hidden />
                          {p.pharmacy.name}
                        </p>
                        <p className="text-sm text-muted">
                          {p.pharmacy.area} · {p.distanceKm} km away · {p.pharmacy.open24h ? 'Open 24h' : `${p.pharmacy.opensAt} – ${p.pharmacy.closesAt}`}
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        {p.listings > 0 && <Chip tone="info">{p.listings} surplus</Chip>}
                        {p.status ? (
                          <StatusChip status={p.status} />
                        ) : (
                          p.criticalOut > 0 && <Chip tone="warning">{p.criticalOut} out</Chip>
                        )}
                      </div>
                    </li>
                  )
                })}
              </ul>
            </Card>

            <Card>
              <CardHeader title="Critical area shortages" helper="Critical medicines out at 3+ nearby pharmacies." />
              <ul className="mt-3 divide-y divide-border">
                {data.shortages.length === 0 ? (
                  <li className="px-5 py-6 text-sm text-muted">No widespread critical shortages detected.</li>
                ) : (
                  data.shortages.map((s) => (
                    <li key={s.medicine.id} className="flex items-center justify-between gap-3 px-5 py-3.5">
                      <div className="min-w-0">
                        <p className="truncate font-medium text-text">{s.medicine.brand}</p>
                        <p className="truncate text-xs text-muted">{s.medicine.salt}</p>
                      </div>
                      <Chip tone="danger" icon={AlertTriangle}>Out at {s.outAt}</Chip>
                    </li>
                  ))
                )}
              </ul>
            </Card>
          </div>
        </div>
      )}
    </Shell>
  )
}

export const args = {
  state: 'default',
}
