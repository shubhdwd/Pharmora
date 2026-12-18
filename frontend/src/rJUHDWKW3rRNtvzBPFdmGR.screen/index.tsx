import React from 'react'
import { ArrowRight, CalendarClock, CheckCircle2, Clock, Database, PackageCheck, PackageX, ShieldCheck, TrendingUp } from 'lucide-react'
import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

import { Shell } from '../shared/pharmacy/components/Shell'
import { Card, CardHeader, Chip, ConfidenceChip, ErrorState, PageHeader, RiskChip, Skeleton, StatusChip, cn, fmtNum, fmtRs, timeAgo } from '../shared/pharmacy/components/ui'
import type { Navigate } from '../shared/pharmacy/nav'
import { getOverview } from '../shared/pharmacy/services/api'
import { useAsync } from '../shared/pharmacy/useAsync'

type Props = Partial<typeof args> & { onNavigate?: Navigate }

export default function Overview(props: Props) {
  const { state, onNavigate } = { ...args, ...props }
  const { state: load, data, reload } = useAsync(getOverview, [], state === 'default' ? null : state)
  const go: Navigate = (r, p) => onNavigate?.(r, p)

  return (
    <Shell active="overview" onNavigate={onNavigate}>
      <PageHeader title="Good morning, Rajesh" helper="What needs your attention today, based on this morning's stock and the last 8 weeks of sales." />

      {load === 'error' ? (
        <Card className="mt-6">
          <ErrorState onRetry={reload} />
        </Card>
      ) : load === 'loading' || !data ? (
        <OverviewSkeleton />
      ) : (
        <>
          {/* KPIs: shortages lead, because they cost sales and patients */}
          <section aria-label="Key numbers" className="mt-6 grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
            <button type="button" onClick={() => go('alerts')} className="col-span-2 flex flex-col rounded-2xl bg-danger-tint p-5 text-left transition-transform duration-150 ease-out active:scale-[0.99] md:col-span-1">
              <span className="flex items-center gap-1.5 text-sm font-medium text-danger">
                <PackageX className="size-4" aria-hidden /> Predicted shortages, next 7 days
              </span>
              <span className="mt-2 text-4xl font-semibold tabular text-text">{data.kpis.shortages}</span>
              <span className="mt-1 text-sm text-text">{data.kpis.criticalShortages} critical medicine{data.kpis.criticalShortages === 1 ? '' : 's'}</span>
            </button>
            <Kpi icon={PackageCheck} label="Items in stock" value={fmtNum(data.kpis.inStock)} sub={`of ${data.kpis.totalItems} you carry`} onClick={() => go('inventory')} />
            <Kpi icon={Clock} label="Batches at expiry risk" value={String(data.kpis.expiryBatches)} sub={`${fmtRs(data.kpis.expiryValue)} may go unsold`} onClick={() => go('alerts')} />
            <Kpi icon={CalendarClock} label="Pending reservations" value={String(data.kpis.pendingReservations)} sub="waiting for your reply" onClick={() => go('reservations')} />
            <Kpi icon={ShieldCheck} label="Wastage avoided" value={fmtRs(data.kpis.wastageAvoidedRs)} sub="this month (estimate)" />
          </section>

          <div className="mt-6 grid gap-6 xl:grid-cols-3">
            {/* Priority alerts: the primary panel */}
            <Card className="xl:col-span-2">
              <CardHeader
                title="Today's priority alerts"
                helper="Ranked by risk, then critical medicines first."
                action={
                  <button type="button" onClick={() => go('alerts')} className="inline-flex shrink-0 items-center gap-1 rounded-lg px-2 py-1 text-sm font-medium text-primary hover:bg-primary-tint">
                    View all <ArrowRight className="size-4" aria-hidden />
                  </button>
                }
              />
              <ul className="mt-3 divide-y divide-border">
                {data.alerts.map((a) => (
                  <li key={a.id}>
                    <button type="button" onClick={() => go('inventory', { medicineId: a.medicineId })} className="flex w-full flex-col gap-2 px-5 py-3.5 text-left hover:bg-bg sm:flex-row sm:items-start sm:gap-4">
                      <div className="w-28 shrink-0">
                        <RiskChip risk={a.risk} />
                      </div>
                      <div className="min-w-0 flex-1">
                        <p className="text-[15px] font-medium text-text">
                          {a.medicine.brand} <span className="font-normal text-muted">{a.medicine.strength}</span>
                          {a.critical && <Chip tone="danger" className="ml-2 align-middle">Critical</Chip>}
                        </p>
                        <p className="mt-0.5 text-sm text-muted">{a.reason}</p>
                        <p className="mt-1 text-sm font-medium text-primary-dark">{a.action}</p>
                      </div>
                      <span className="shrink-0 text-xs text-muted">{a.kind === 'shortage' ? 'Shortage' : 'Expiry'}</span>
                    </button>
                  </li>
                ))}
                {data.alerts.length === 0 && (
                  <li className="flex items-center gap-2 px-5 py-6 text-sm text-muted">
                    <CheckCircle2 className="size-4 text-success" aria-hidden /> Nothing urgent today.
                  </li>
                )}
              </ul>
            </Card>

            {/* Sync status */}
            <Card className="flex flex-col">
              <CardHeader title="Data sync" helper="Stock comes from your billing software automatically." />
              <dl className="mt-4 grid grid-cols-2 gap-x-4 gap-y-4 px-5">
                <Stat label="Last sync" value={timeAgo(data.sync.lastSync)} />
                <Stat label="Next sync" value={new Date(data.sync.nextSync).toLocaleTimeString('en-IN', { hour: 'numeric', minute: '2-digit' })} />
                <div>
                  <dt className="text-xs text-muted">Health</dt>
                  <dd className="mt-1">
                    {data.sync.health === 'healthy' ? <Chip tone="success" icon={CheckCircle2}>Healthy</Chip> : <Chip tone="warning" icon={Clock}>Needs a look</Chip>}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs text-muted">Data confidence</dt>
                  <dd className="mt-1.5">
                    <ConfidenceChip confidence={data.sync.confidence} />
                  </dd>
                </div>
              </dl>
              <p className="mt-4 px-5 text-sm text-muted">{fmtNum(data.sync.records)} records in the last sync.</p>
              <div className="mt-auto px-5 pb-4 pt-4">
                <button type="button" onClick={() => go('settings', { tab: 'sync' })} className="inline-flex items-center gap-1.5 text-sm font-medium text-primary hover:underline">
                  <Database className="size-4" aria-hidden /> Open Data Sync
                </button>
              </div>
            </Card>

            {/* Forecast chart */}
            <Card className="xl:col-span-2">
              <CardHeader title="Next 7 days: top 5 fast movers" helper="Expected units sold per day." action={<button type="button" onClick={() => go('inventory', { tab: 'forecast' })} className="shrink-0 rounded-lg px-2 py-1 text-sm font-medium text-primary hover:bg-primary-tint">Forecast</button>} />
              <div className="h-64 px-2 pb-3 pt-4">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.forecastSeries} margin={{ top: 4, right: 16, left: -8, bottom: 0 }}>
                    <CartesianGrid stroke="#E2E8F0" vertical={false} />
                    <XAxis dataKey="day" tick={{ fontSize: 12, fill: '#475569' }} axisLine={false} tickLine={false} />
                    <YAxis tick={{ fontSize: 12, fill: '#475569' }} axisLine={false} tickLine={false} width={40} />
                    <Tooltip contentStyle={{ borderRadius: 12, border: '1px solid #E2E8F0', fontSize: 13 }} />
                    <Legend iconType="plainline" wrapperStyle={{ fontSize: 13, paddingTop: 8 }} />
                    {data.fastMovers.map((name, i) => (
                      <Line key={name} type="monotone" dataKey={name} stroke={SERIES[i]} strokeWidth={2} strokeDasharray={DASH[i]} dot={false} isAnimationActive={false} />
                    ))}
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </Card>

            {/* Unmet demand */}
            <Card>
              <CardHeader title="Unmet demand near you" helper="Patients within 3 km searched and found nothing, last 30 days." />
              <ul className="mt-3 divide-y divide-border">
                {data.unmet.map((u) => (
                  <li key={u.medicine.id} className="flex items-center gap-3 px-5 py-3">
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-medium">{u.medicine.brand}</p>
                      <div className="mt-1"><StatusChip status={u.status} /></div>
                    </div>
                    <div className="text-right">
                      <p className="text-lg font-semibold tabular">{u.last30}</p>
                      <p className={cn('inline-flex items-center gap-0.5 text-xs', u.trendPct > 0 ? 'text-danger' : 'text-muted')}>
                        {u.trendPct > 0 && <TrendingUp className="size-3" aria-hidden />}
                        {u.trendPct > 0 ? '+' : ''}{u.trendPct}%
                      </p>
                    </div>
                  </li>
                ))}
              </ul>
              <div className="px-5 pb-4 pt-2">
                <button type="button" onClick={() => go('map', { tab: 'unmet' })} className="inline-flex items-center gap-1 text-sm font-medium text-primary hover:underline">
                  See all unmet demand <ArrowRight className="size-4" aria-hidden />
                </button>
              </div>
            </Card>
          </div>
        </>
      )}
    </Shell>
  )
}

export const args = {
  state: 'default',
}

export const argTypes = {
  state: { control: 'select', options: ['default', 'loading', 'error'] },
}

const SERIES = ['#0F766E', '#1D4ED8', '#B45309', '#0B2E3B', '#B91C1C']
const DASH = ['0', '6 3', '0', '2 3', '8 3 2 3']

function Kpi({ icon: Icon, label, value, sub, onClick }: { icon: typeof Clock; label: string; value: string; sub: string; onClick?: () => void }) {
  const inner = (
    <>
      <span className="flex items-center gap-1.5 text-sm text-muted">
        <Icon className="size-4" aria-hidden /> {label}
      </span>
      <span className="mt-2 text-2xl font-semibold tabular text-text">{value}</span>
      <span className="mt-1 text-sm text-muted">{sub}</span>
    </>
  )
  const cls = 'flex flex-col rounded-2xl border border-border bg-surface p-5 text-left shadow-[var(--shadow-card)]'
  return onClick ? (
    <button type="button" onClick={onClick} className={cn(cls, 'transition-[border-color] duration-150 hover:border-primary/40')}>
      {inner}
    </button>
  ) : (
    <div className={cls}>{inner}</div>
  )
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-xs text-muted">{label}</dt>
      <dd className="mt-1 text-sm font-medium text-text">{value}</dd>
    </div>
  )
}

function OverviewSkeleton() {
  return (
    <div className="mt-6 space-y-6" role="status" aria-label="Loading overview">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
        {Array.from({ length: 5 }, (_, i) => (
          <Skeleton key={i} className={cn('h-32 rounded-2xl', i === 0 && 'col-span-2 md:col-span-1')} />
        ))}
      </div>
      <div className="grid gap-6 xl:grid-cols-3">
        <Skeleton className="h-80 rounded-2xl xl:col-span-2" />
        <Skeleton className="h-80 rounded-2xl" />
      </div>
    </div>
  )
}
