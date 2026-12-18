import React, { useEffect, useState } from 'react'
import { Info, Search } from 'lucide-react'
import { Area, CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

import { Card, CardHeader, ConfidenceChip, ErrorState, SkeletonRows, StatusChip, cn, inputCls } from '../../shared/pharmacy/components/ui'
import { getForecastDetail, getForecastList } from '../../shared/pharmacy/services/api'
import { useAsync } from '../../shared/pharmacy/useAsync'

/** Demand forecast view (7/30-day predicted demand, accuracy backtest, and stock cover). */
export function ForecastPanel({
  forcedState,
  initialHorizon = 7,
}: {
  forcedState?: string | null
  initialHorizon?: 7 | 30
}) {
  const [horizon, setHorizon] = useState<7 | 30>(initialHorizon)
  const [q, setQ] = useState('')
  const list = useAsync(() => getForecastList(horizon), [horizon], forcedState === 'default' ? null : forcedState)
  const [selected, setSelected] = useState<string | null>(null)

  useEffect(() => {
    if (!selected && list.data?.length) setSelected(list.data[0].row.medicine.id)
  }, [list.data, selected])

  const detail = useAsync(() => (selected ? getForecastDetail(selected, horizon) : Promise.resolve(null)), [selected, horizon], forcedState === 'default' ? null : forcedState)
  const d = detail.data && detail.data.row.medicine.id === selected ? detail.data : null
  const rows = (list.data ?? []).filter((r) => !q || r.row.medicine.brand.toLowerCase().includes(q.toLowerCase()) || r.row.medicine.salt.toLowerCase().includes(q.toLowerCase()))

  return (
    <div className="mt-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-muted">
          Expected demand from your sales history, the season, and local searches. Shortest stock cover first.
        </p>
        <div className="inline-flex rounded-xl border border-border bg-surface p-1" role="radiogroup" aria-label="Forecast horizon">
          {([7, 30] as const).map((h) => (
            <button
              key={h}
              type="button"
              role="radio"
              aria-checked={horizon === h}
              onClick={() => setHorizon(h)}
              className={cn('h-8 rounded-lg px-3 text-sm font-medium transition-colors duration-150', horizon === h ? 'bg-primary text-white' : 'text-muted hover:text-text')}
            >
              Next {h} days
            </button>
          ))}
        </div>
      </div>

      <div className="mt-4 grid gap-6 lg:grid-cols-[minmax(0,22rem)_minmax(0,1fr)]">
        {/* Medicine list */}
        <Card className="flex max-h-[44rem] flex-col">
          <div className="border-b border-border p-3">
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" aria-hidden />
              <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Find a medicine" aria-label="Find a medicine" className={inputCls + ' pl-9'} />
            </div>
          </div>
          {list.state === 'error' ? (
            <ErrorState onRetry={list.reload} />
          ) : list.state === 'loading' || !list.data ? (
            <SkeletonRows rows={8} />
          ) : (
            <ul className="min-h-0 flex-1 divide-y divide-border overflow-y-auto" role="listbox" aria-label="Medicines">
              {rows.map(({ row, forecast }) => {
                const on = row.medicine.id === selected
                return (
                  <li key={row.medicine.id} role="option" aria-selected={on}>
                    <button type="button" onClick={() => setSelected(row.medicine.id)} className={cn('flex w-full items-center gap-3 px-4 py-3 text-left', on ? 'bg-primary-tint/60' : 'hover:bg-bg')}>
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm font-medium">{row.medicine.brand} <span className="font-normal text-muted">{row.medicine.strength}</span></p>
                        <p className="text-sm text-muted tabular">
                          {forecast.expected} expected · {forecast.daysOfCover == null ? '—' : `${Math.round(forecast.daysOfCover)} d cover`}
                        </p>
                      </div>
                      <StatusChip status={row.status} />
                    </button>
                  </li>
                )
              })}
            </ul>
          )}
        </Card>

        {/* Detail */}
        <div className="min-w-0 space-y-6">
          {detail.state === 'error' ? (
            <Card><ErrorState onRetry={detail.reload} /></Card>
          ) : !d ? (
            <Card><SkeletonRows rows={7} /></Card>
          ) : (
            <>
              <Card>
                <div className="flex flex-wrap items-start justify-between gap-3 px-5 pt-4">
                  <div>
                    <h2 className="text-lg font-semibold">{d.row.medicine.brand} {d.row.medicine.strength}</h2>
                    <p className="text-sm text-muted">{d.row.medicine.salt}</p>
                  </div>
                  <ConfidenceChip confidence={d.forecast.confidence} />
                </div>
                <dl className="mt-4 grid grid-cols-2 gap-4 px-5 sm:grid-cols-4">
                  <Big label={`Expected, ${horizon} days`} value={String(d.forecast.expected)} sub={`range ${d.forecast.lower}–${d.forecast.upper}`} />
                  <Big label="In stock" value={String(d.row.totalQty)} sub={`${d.row.batches.length} batches`} />
                  <Big label="Days of cover" value={d.forecast.daysOfCover == null ? '—' : String(Math.round(d.forecast.daysOfCover))} sub="at forecast rate" />
                  <Big label="Reorder point" value={String(d.forecast.reorderPoint)} sub="order when stock falls below" />
                </dl>
                <div className="h-72 px-2 pb-4 pt-5">
                  <ResponsiveContainer width="100%" height="100%">
                    <ComposedChart data={d.series} margin={{ top: 4, right: 16, left: -8, bottom: 0 }}>
                      <CartesianGrid stroke="#E2E8F0" vertical={false} />
                      <XAxis dataKey="date" tick={{ fontSize: 12, fill: '#475569' }} axisLine={false} tickLine={false} interval={6} />
                      <YAxis tick={{ fontSize: 12, fill: '#475569' }} axisLine={false} tickLine={false} width={40} />
                      <Tooltip contentStyle={{ borderRadius: 12, border: '1px solid #E2E8F0', fontSize: 13 }} />
                      <Legend wrapperStyle={{ fontSize: 13, paddingTop: 8 }} />
                      <Area dataKey="range" name="Likely range" fill="#CCFBF1" stroke="none" isAnimationActive={false} />
                      <Line dataKey="actual" name="Sold" stroke="#0B2E3B" strokeWidth={2} dot={false} isAnimationActive={false} />
                      <Line dataKey="forecast" name="Forecast" stroke="#0F766E" strokeWidth={2} strokeDasharray="6 3" dot={false} isAnimationActive={false} />
                    </ComposedChart>
                  </ResponsiveContainer>
                </div>
              </Card>

              <div className="grid gap-6 xl:grid-cols-2">
                <Card className="pb-4">
                  <CardHeader title="Why this forecast" />
                  <ul className="mt-3 space-y-2.5 px-5">
                    {d.forecast.reasons.map((r) => (
                      <li key={r} className="flex gap-2 text-sm">
                        <Info className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden /> {r}
                      </li>
                    ))}
                  </ul>
                </Card>
                <Card className="pb-4">
                  <CardHeader title="How accurate has it been?" helper="Last 30 days, forecast made 30 days ago vs. what sold." />
                  <dl className="mt-4 grid grid-cols-2 gap-4 px-5">
                    <Big label="Our error (weekly)" value={`${Math.round(d.backtest.mape)}%`} sub="mean absolute % error" />
                    <Big label="Simple average" value={`${Math.round(d.backtest.baselineMape)}%`} sub="28-day average, for comparison" />
                  </dl>
                  <p className="mt-3 px-5 text-sm text-muted">
                    {d.backtest.mape < d.backtest.baselineMape
                      ? `About ${Math.round(d.backtest.baselineMape - d.backtest.mape)} points more accurate than a plain average.`
                      : 'Close to a plain average for this medicine — sales are steady.'}
                  </p>
                </Card>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  )
}

function Big({ label, value, sub }: { label: string; value: string; sub: string }) {
  return (
    <div>
      <dt className="text-xs text-muted">{label}</dt>
      <dd className="mt-1 text-2xl font-semibold tabular">{value}</dd>
      <dd className="text-xs text-muted">{sub}</dd>
    </div>
  )
}
