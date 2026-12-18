import React, { useState } from 'react'
import { BellOff, CheckCircle2, Clock, Package, RotateCcw, ShoppingCart, X } from 'lucide-react'

import { Shell } from '../shared/pharmacy/components/Shell'
import { Button, Card, Chip, ConfidenceChip, EmptyState, ErrorState, PageHeader, RiskChip, SkeletonRows, cn, timeAgo } from '../shared/pharmacy/components/ui'
import type { Navigate } from '../shared/pharmacy/nav'
import { addToReorder, getAlerts, setAlertState } from '../shared/pharmacy/services/api'
import { usePharmacyStore } from '../shared/pharmacy/store'
import type { AlertState } from '../shared/pharmacy/types'
import { useAsync } from '../shared/pharmacy/useAsync'

type Props = Partial<typeof args> & { onNavigate?: Navigate }

export default function Alerts(props: Props) {
  const { state, tab: initialTab, kind: initialKind, onNavigate } = { ...args, ...props }
  const { state: load, data, reload } = useAsync(getAlerts, [], state === 'default' ? null : state)
  const { bump, notify } = usePharmacyStore()
  const [tab, setTab] = useState<AlertState>(initialTab as AlertState)
  const [kind, setKind] = useState<'all' | 'shortage' | 'expiry'>(initialKind as 'all')
  const [criticalOnly, setCriticalOnly] = useState(false)

  const counts = (s: AlertState) => (data ?? []).filter((a) => a.state === s).length
  const list = (data ?? []).filter((a) => a.state === tab && (kind === 'all' || a.kind === kind) && (!criticalOnly || a.critical))

  const change = async (id: string, s: AlertState, msg: string, also?: () => Promise<unknown>) => {
    await Promise.all([setAlertState(id, s), also?.()])
    bump()
    notify(msg)
  }

  return (
    <Shell active="alerts" onNavigate={onNavigate}>
      <PageHeader title="Alerts" helper="Medicines likely to run out before your supplier can deliver, and batches likely to expire unsold. Highest risk first." />

      <div className="mt-6 flex flex-wrap items-center justify-between gap-3">
        <div className="flex gap-1 overflow-x-auto rounded-xl border border-border bg-surface p-1" role="tablist" aria-label="Alert status">
          {TABS.map((t) => (
            <button key={t.id} type="button" role="tab" aria-selected={tab === t.id} onClick={() => setTab(t.id)} className={cn('h-8 whitespace-nowrap rounded-lg px-3 text-sm font-medium transition-colors duration-150', tab === t.id ? 'bg-primary text-white' : 'text-muted hover:text-text')}>
              {t.label} <span className="tabular opacity-80">{data ? counts(t.id) : ''}</span>
            </button>
          ))}
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select aria-label="Alert type" value={kind} onChange={(e) => setKind(e.target.value as 'all')} className="h-10 rounded-xl border border-border bg-surface px-3 text-sm">
            <option value="all">Shortage and expiry</option>
            <option value="shortage">Shortage only</option>
            <option value="expiry">Expiry only</option>
          </select>
          <label className="inline-flex h-10 cursor-pointer items-center gap-2 rounded-xl border border-border bg-surface px-3 text-sm">
            <input type="checkbox" checked={criticalOnly} onChange={(e) => setCriticalOnly(e.target.checked)} className="size-4 accent-[#0F766E]" /> Critical only
          </label>
        </div>
      </div>

      <Card className="mt-4">
        {load === 'error' ? (
          <ErrorState onRetry={reload} />
        ) : load === 'loading' || !data ? (
          <SkeletonRows rows={6} />
        ) : list.length === 0 ? (
          <EmptyState title={tab === 'open' ? 'No open alerts' : `Nothing ${tab}`} body={tab === 'open' ? 'Stock looks healthy for the next week.' : undefined} />
        ) : (
          <ul className="divide-y divide-border">
            {list.map((a) => (
              <li key={a.id} className="flex flex-col gap-3 px-5 py-4 lg:flex-row lg:items-start lg:gap-6">
                <div className="flex shrink-0 items-center gap-2 lg:w-36 lg:flex-col lg:items-start">
                  <RiskChip risk={a.risk} />
                  <span className="text-xs text-muted">{a.kind === 'shortage' ? 'Shortage' : 'Expiry'}</span>
                </div>
                <div className="min-w-0 flex-1">
                  <button type="button" onClick={() => onNavigate?.('inventory', { medicineId: a.medicineId })} className="text-left text-[15px] font-medium text-text hover:underline">
                    {a.medicine.brand} <span className="font-normal text-muted">{a.medicine.strength}</span>
                  </button>
                  {a.critical && <Chip tone="danger" className="ml-2 align-middle">Critical</Chip>}
                  <p className="mt-1 text-sm text-muted">{a.reason}</p>
                  <p className="mt-1 text-sm font-medium text-primary-dark">Suggested: {a.action}</p>
                  <div className="mt-2 flex flex-wrap items-center gap-3">
                    <ConfidenceChip confidence={a.confidence} />
                    <span className="text-xs text-muted">Updated {timeAgo(a.updatedAt)}</span>
                  </div>
                </div>
                <div className="flex flex-wrap gap-2 lg:justify-end">
                  {tab === 'open' ? (
                    <>
                      {a.kind === 'shortage' ? (
                        <Button size="sm" variant="primary" icon={ShoppingCart} onClick={() => change(a.id, 'ordered', `${a.medicine.brand} marked as ordered`, () => addToReorder(a.medicineId))}>Mark ordered</Button>
                      ) : (
                        <Button size="sm" variant="primary" icon={Package} onClick={() => onNavigate?.('inventory', { medicineId: a.medicineId })}>Review batches</Button>
                      )}
                      <Button size="sm" icon={Clock} onClick={() => change(a.id, 'snoozed', 'Snoozed for 3 days')}>Snooze</Button>
                      <Button size="sm" variant="ghost" icon={X} onClick={() => change(a.id, 'dismissed', 'Alert dismissed')}>Dismiss</Button>
                    </>
                  ) : (
                    <Button size="sm" icon={RotateCcw} onClick={() => change(a.id, 'open', 'Alert reopened')}>Reopen</Button>
                  )}
                </div>
              </li>
            ))}
          </ul>
        )}
      </Card>
    </Shell>
  )
}

export const args = {
  state: 'default',
  tab: 'open',
  kind: 'all',
}

export const argTypes = {
  state: { control: 'select', options: ['default', 'loading', 'error'] },
  tab: { control: 'radio', options: ['open', 'ordered', 'snoozed', 'dismissed'] },
  kind: { control: 'radio', options: ['all', 'shortage', 'expiry'] },
}

const TABS: { id: AlertState; label: string; icon: typeof BellOff }[] = [
  { id: 'open', label: 'Open', icon: BellOff },
  { id: 'ordered', label: 'Ordered', icon: CheckCircle2 },
  { id: 'snoozed', label: 'Snoozed', icon: Clock },
  { id: 'dismissed', label: 'Dismissed', icon: X },
]
