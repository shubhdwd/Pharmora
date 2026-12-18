import React, { useState } from 'react'
import { AlertTriangle, CheckCircle2, RefreshCw } from 'lucide-react'

import { Button, Card, CardHeader, Chip, ConfidenceChip, ErrorState, SkeletonRows, fmtNum, timeAgo } from '../../shared/pharmacy/components/ui'
import { confirmMatch, getSyncPage, runSync } from '../../shared/pharmacy/services/api'
import { usePharmacyStore } from '../../shared/pharmacy/store'
import { useAsync } from '../../shared/pharmacy/useAsync'

/** Billing software sync status, unmatched medicine confirmation, and error log panel. */
export function DataSyncPanel({ forcedState }: { forcedState?: string | null }) {
  const { state: load, data, reload } = useAsync(getSyncPage, [], forcedState === 'default' ? null : forcedState)
  const { bump, notify } = usePharmacyStore()
  const [syncing, setSyncing] = useState(false)

  const doSync = async () => {
    setSyncing(true)
    await runSync()
    setSyncing(false)
    bump()
    notify('Sync complete — stock updated from your billing software')
  }

  const doConfirm = async (id: string) => {
    await confirmMatch(id)
    bump()
    notify('Medicine name matched')
  }

  if (load === 'error') {
    return <Card className="mt-6"><ErrorState onRetry={reload} /></Card>
  }
  if (load === 'loading' || !data) {
    return <Card className="mt-6"><SkeletonRows rows={6} /></Card>
  }

  return (
    <div className="mt-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-muted">Live stock imports automatically from your connected billing software.</p>
        <Button variant="primary" icon={RefreshCw} disabled={syncing} onClick={doSync}>
          {syncing ? 'Syncing…' : 'Sync now'}
        </Button>
      </div>

      <div className="grid gap-3 sm:grid-cols-4">
        <Card className="p-4">
          <p className="text-sm text-muted">Last sync</p>
          <p className="mt-1 text-xl font-semibold">{timeAgo(data.status.lastSync)}</p>
        </Card>
        <Card className="p-4">
          <p className="text-sm text-muted">Health</p>
          <div className="mt-1.5">
            {data.status.health === 'healthy' ? <Chip tone="success" icon={CheckCircle2}>Healthy</Chip> : <Chip tone="warning" icon={AlertTriangle}>Needs a look</Chip>}
          </div>
        </Card>
        <Card className="p-4">
          <p className="text-sm text-muted">Data confidence</p>
          <div className="mt-2"><ConfidenceChip confidence={data.status.confidence} /></div>
        </Card>
        <Card className="p-4">
          <p className="text-sm text-muted">Records synced</p>
          <p className="mt-1 text-xl font-semibold tabular">{fmtNum(data.status.records)}</p>
        </Card>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader title="Unmatched medicine names" helper="Confirm suggested matches so patients see accurate stock." />
          <ul className="mt-3 divide-y divide-border">
            {data.matches.map((m) => (
              <li key={m.id} className="flex items-center justify-between gap-3 px-5 py-3.5">
                <div className="min-w-0">
                  <p className="font-medium text-text">{m.localName}</p>
                  <p className="text-xs text-muted">Suggested: {m.medicine.brand} ({m.medicine.strength}) · {Math.round(m.score * 100)}% match</p>
                </div>
                {m.status === 'confirmed' ? (
                  <Chip tone="success" icon={CheckCircle2}>Matched</Chip>
                ) : (
                  <Button size="sm" variant="primary" onClick={() => doConfirm(m.id)}>Confirm</Button>
                )}
              </li>
            ))}
          </ul>
        </Card>

        <Card>
          <CardHeader title="Sync issues" helper="Rows skipped during recent imports." />
          <ul className="mt-3 divide-y divide-border">
            {data.errors.map((e) => (
              <li key={e.id} className="px-5 py-3.5">
                <p className="text-sm font-medium text-danger">Row {e.row}: {e.message}</p>
                <p className="mt-1 text-xs text-muted">{e.hint}</p>
              </li>
            ))}
          </ul>
        </Card>
      </div>
    </div>
  )
}
