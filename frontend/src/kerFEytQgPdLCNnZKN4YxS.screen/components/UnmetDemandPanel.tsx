import React from 'react'
import { Plus, SearchX, TrendingUp } from 'lucide-react'

import { Button, Card, CardHeader, Chip, EmptyState, ErrorState, SkeletonRows, StatusChip, fmtNum } from '../../shared/pharmacy/components/ui'
import { addToReorder, getUnmetDemand } from '../../shared/pharmacy/services/api'
import { usePharmacyStore } from '../../shared/pharmacy/store'
import { useAsync } from '../../shared/pharmacy/useAsync'

/** Local 3 km unmet patient searches panel inside Area & Demand. */
export function UnmetDemandPanel({ forcedState }: { forcedState?: string | null }) {
  const { state: load, data, reload } = useAsync(getUnmetDemand, [], forcedState === 'default' ? null : forcedState)
  const { bump, notify } = usePharmacyStore()

  const add = async (medicineId: string, name: string) => {
    await addToReorder(medicineId)
    bump()
    notify(`${name} added to reorder list`)
  }

  if (load === 'error') {
    return <Card className="mt-6"><ErrorState onRetry={reload} /></Card>
  }
  if (load === 'loading' || !data) {
    return <Card className="mt-6"><SkeletonRows rows={6} /></Card>
  }

  return (
    <div className="mt-6">
      <div className="grid gap-3 sm:grid-cols-3">
        <Card className="p-4">
          <p className="text-sm text-muted">Search radius</p>
          <p className="mt-1 text-2xl font-semibold tabular">{data.radiusKm} km</p>
        </Card>
        <Card className="p-4">
          <p className="text-sm text-muted">Medicines missed nearby</p>
          <p className="mt-1 text-2xl font-semibold tabular">{data.items.length}</p>
        </Card>
        <Card className="p-4">
          <p className="text-sm text-muted">Patient visit feedback (yes)</p>
          <p className="mt-1 text-2xl font-semibold tabular">{fmtNum(data.feedback.yes)} / {fmtNum(data.feedback.yes + data.feedback.no + data.feedback.partly)}</p>
        </Card>
      </div>

      <Card className="mt-6 overflow-hidden">
        <CardHeader title="Most requested unavailable medicines" helper="Anonymous searches from patients within 3 km who couldn't find these in stock." />
        {data.items.length === 0 ? (
          <EmptyState icon={SearchX} title="No unmet searches yet" body="Searches that find zero stock nearby will show here." />
        ) : (
          <div className="mt-3 overflow-x-auto">
            <table className="w-full min-w-[680px] text-left text-sm">
              <thead className="border-y border-border bg-bg text-xs uppercase text-muted">
                <tr>
                  <th className="px-5 py-3 font-medium">Medicine</th>
                  <th className="px-4 py-3 font-medium">Missed searches (30d)</th>
                  <th className="px-4 py-3 font-medium">Trend</th>
                  <th className="px-4 py-3 font-medium">Your stock</th>
                  <th className="px-4 py-3 font-medium">Est. monthly demand</th>
                  <th className="px-5 py-3 text-right font-medium">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {data.items.map((item) => (
                  <tr key={item.medicine.id} className="hover:bg-bg/60">
                    <td className="px-5 py-3.5">
                      <p className="font-medium text-text">{item.medicine.brand} <span className="font-normal text-muted">{item.medicine.strength}</span></p>
                      <p className="text-xs text-muted">{item.medicine.salt}</p>
                    </td>
                    <td className="px-4 py-3.5 font-semibold tabular">{item.last30}</td>
                    <td className="px-4 py-3.5">
                      <Chip tone={item.trendPct > 0 ? 'warning' : 'neutral'} icon={TrendingUp}>
                        {item.trendPct > 0 ? `+${item.trendPct}%` : `${item.trendPct}%`}
                      </Chip>
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="flex items-center gap-2">
                        <StatusChip status={item.status} />
                        <span className="text-xs tabular text-muted">{item.stockHere}</span>
                      </div>
                    </td>
                    <td className="px-4 py-3.5 tabular">{item.estUnitsPerMonth} units</td>
                    <td className="px-5 py-3.5 text-right">
                      <Button size="sm" icon={Plus} onClick={() => add(item.medicine.id, item.medicine.brand)}>
                        Add to reorder
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  )
}
