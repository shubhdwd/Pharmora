import React, { useState } from 'react'
import { Ban, CheckCircle2, HeartHandshake, PackageCheck, Pencil, ShoppingCart } from 'lucide-react'
import { Area, AreaChart, ResponsiveContainer, Tooltip, XAxis } from 'recharts'

import { Button, Chip, ConfidenceChip, Drawer, ErrorState, MoverChip, SkeletonRows, StatusChip, cn, fmtDate, fmtNum, inputCls } from '../../shared/pharmacy/components/ui'
import type { Navigate } from '../../shared/pharmacy/nav'
import { addToReorder, adjustQuantity, createListing, getMedicineDetail, setAvailability } from '../../shared/pharmacy/services/api'
import { usePharmacyStore } from '../../shared/pharmacy/store'
import { useAsync } from '../../shared/pharmacy/useAsync'

export function MedicineDrawer({ medicineId, onClose, onNavigate }: { medicineId: string | null; onClose: () => void; onNavigate?: Navigate }) {
  const { data, state, reload } = useAsync(() => (medicineId ? getMedicineDetail(medicineId) : Promise.resolve(null)), [medicineId])
  const { bump, notify } = usePharmacyStore()
  const [editing, setEditing] = useState<string | null>(null)
  const [qty, setQty] = useState('')
  const [busy, setBusy] = useState(false)
  const d = data && data.row.medicine.id === medicineId ? data : null

  const act = async (fn: () => Promise<unknown>, msg: string) => {
    setBusy(true)
    await fn()
    setBusy(false)
    bump()
    notify(msg)
  }

  return (
    <Drawer
      open={!!medicineId}
      onClose={onClose}
      title={d ? `${d.row.medicine.brand} ${d.row.medicine.strength}` : 'Medicine'}
      footer={
        d && (
          <div className="flex flex-wrap gap-2">
            {d.row.markedOut || d.row.totalQty === 0 ? (
              <Button variant="primary" icon={PackageCheck} disabled={busy} onClick={() => act(() => setAvailability(d.row.medicine.id, false), `${d.row.medicine.brand} marked back in stock`)}>Back in stock</Button>
            ) : (
              <Button variant="danger" icon={Ban} disabled={busy} onClick={() => act(() => setAvailability(d.row.medicine.id, true), `${d.row.medicine.brand} marked out of stock`)}>Mark out of stock</Button>
            )}
            <Button icon={d.inReorder ? CheckCircle2 : ShoppingCart} disabled={busy || d.inReorder} onClick={() => act(() => addToReorder(d.row.medicine.id), 'Added to reorder list')}>
              {d.inReorder ? 'On reorder list' : 'Add to reorder'}
            </Button>
            <Button
              icon={HeartHandshake}
              disabled={busy || !d.row.batches.length}
              onClick={() => {
                const b = d.row.batches[0]
                act(() => createListing({ medicineId: d.row.medicine.id, batchNo: b.batchNo, quantity: Math.min(b.quantity, 20), expiry: b.expiry, price: 'at_cost' }), 'Listed as surplus for nearby pharmacies').then(() => onNavigate?.('surplus'))
              }}
            >
              List as surplus
            </Button>
          </div>
        )
      }
    >
      {state === 'error' ? (
        <ErrorState onRetry={reload} />
      ) : !d ? (
        <SkeletonRows rows={6} />
      ) : (
        <div className="space-y-6 p-5">
          <div>
            <p className="text-sm text-muted">{d.row.medicine.salt} · {d.row.medicine.form} · {d.row.medicine.manufacturer}</p>
            <div className="mt-2 flex flex-wrap gap-2">
              <StatusChip status={d.row.status} />
              <MoverChip mover={d.row.mover} />
              {d.row.medicine.critical && <Chip tone="danger">Critical</Chip>}
              {d.row.markedOut && <Chip tone="neutral" icon={Ban}>Marked out by you</Chip>}
            </div>
          </div>

          {/* Forecast summary */}
          <section className="rounded-2xl bg-bg p-4">
            <div className="flex items-center justify-between gap-2">
              <h3 className="text-sm font-semibold">Forecast</h3>
              <ConfidenceChip confidence={d.forecast7.confidence} />
            </div>
            <dl className="mt-3 grid grid-cols-3 gap-3">
              <div>
                <dt className="text-xs text-muted">Next 7 days</dt>
                <dd className="text-lg font-semibold tabular">{d.forecast7.expected}</dd>
                <dd className="text-xs text-muted tabular">{d.forecast7.lower}–{d.forecast7.upper}</dd>
              </div>
              <div>
                <dt className="text-xs text-muted">Next 30 days</dt>
                <dd className="text-lg font-semibold tabular">{d.forecast30.expected}</dd>
                <dd className="text-xs text-muted tabular">{d.forecast30.lower}–{d.forecast30.upper}</dd>
              </div>
              <div>
                <dt className="text-xs text-muted">Runs out in</dt>
                <dd className={cn('text-lg font-semibold tabular', d.forecast7.stockOutInDays != null && d.forecast7.stockOutInDays <= d.supplier.leadDays + 2 && 'text-danger')}>
                  {d.forecast7.stockOutInDays == null ? '—' : `${d.forecast7.stockOutInDays} d`}
                </dd>
                <dd className="text-xs text-muted">{d.supplier.name.split(' ')[0]} delivers in {d.supplier.leadDays} d</dd>
              </div>
            </dl>
            <p className="mt-3 text-sm text-muted">{d.forecast7.reasons[0]}</p>
          </section>

          {/* Batches, FEFO */}
          <section>
            <h3 className="text-sm font-semibold">Batches</h3>
            <p className="text-xs text-muted">First-expiry-first-out: sell the highlighted batch first.</p>
            <ul className="mt-3 divide-y divide-border rounded-2xl border border-border">
              {d.expiry.map(({ batch, daysToExpiry, unitsAtRisk }, i) => (
                <li key={batch.id} className={cn('flex flex-wrap items-center gap-3 px-4 py-3', i === 0 && 'bg-primary-tint/50')}>
                  <div className="min-w-0 flex-1">
                    <p className="text-sm font-medium">
                      {batch.batchNo} {i === 0 && <Chip tone="primary" className="ml-1">Sell first</Chip>}
                    </p>
                    <p className="text-sm text-muted">
                      Expires {fmtDate(batch.expiry)} ({daysToExpiry} d)
                      {unitsAtRisk > 0 && <span className="text-danger"> · ~{unitsAtRisk} may not sell</span>}
                    </p>
                  </div>
                  {editing === batch.id ? (
                    <form
                      className="flex items-center gap-2"
                      onSubmit={(e) => {
                        e.preventDefault()
                        setEditing(null)
                        act(() => adjustQuantity(batch.id, Number(qty)), `Batch ${batch.batchNo} set to ${qty} units`)
                      }}
                    >
                      <label className="sr-only" htmlFor={`q-${batch.id}`}>New quantity</label>
                      <input id={`q-${batch.id}`} type="number" min={0} value={qty} onChange={(e) => setQty(e.target.value)} className={inputCls + ' h-8 w-20'} autoFocus />
                      <Button size="sm" variant="primary" type="submit">Save</Button>
                    </form>
                  ) : (
                    <>
                      <span className="text-sm font-semibold tabular">{fmtNum(batch.quantity)}</span>
                      <button type="button" aria-label={`Adjust quantity of batch ${batch.batchNo}`} onClick={() => { setEditing(batch.id); setQty(String(batch.quantity)) }} className="rounded-lg p-1.5 text-muted hover:bg-bg hover:text-text">
                        <Pencil className="size-4" aria-hidden />
                      </button>
                    </>
                  )}
                </li>
              ))}
              {d.expiry.length === 0 && <li className="px-4 py-4 text-sm text-muted">No stock on hand.</li>}
            </ul>
          </section>

          {/* Sales trend */}
          <section>
            <h3 className="text-sm font-semibold">Sales, last 30 days</h3>
            <p className="text-xs text-muted">{fmtNum(d.row.sales30)} units sold.</p>
            <div className="mt-2 h-32">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={d.sales} margin={{ top: 4, right: 4, left: 4, bottom: 0 }}>
                  <XAxis dataKey="date" tick={{ fontSize: 11, fill: '#475569' }} axisLine={false} tickLine={false} interval={6} />
                  <Tooltip contentStyle={{ borderRadius: 12, border: '1px solid #E2E8F0', fontSize: 13 }} />
                  <Area type="monotone" dataKey="units" stroke="#0F766E" fill="#CCFBF1" strokeWidth={2} isAnimationActive={false} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </section>
        </div>
      )}
    </Drawer>
  )
}
