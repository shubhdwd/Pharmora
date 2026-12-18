import React, { useMemo, useState } from 'react'
import { CheckCircle2, Copy, Phone, ShoppingCart, Trash2, Truck } from 'lucide-react'

import { Button, Card, Chip, EmptyState, ErrorState, SkeletonRows, fmtDate, fmtNum, fmtRs } from '../../shared/pharmacy/components/ui'
import { getReorder, markOrdered, medicineById, removeFromReorder, setReorderQty } from '../../shared/pharmacy/services/api'
import { usePharmacyStore } from '../../shared/pharmacy/store'
import { useAsync } from '../../shared/pharmacy/useAsync'

/** Supplier-grouped reorder list with editable order quantities, order copy, and mark-ordered workflow. */
export function ReorderPanel({
  forcedState,
  onOpenMedicine,
}: {
  forcedState?: string | null
  onOpenMedicine?: (medicineId: string) => void
}) {
  const { state: load, data, reload } = useAsync(getReorder, [], forcedState === 'default' ? null : forcedState)
  const { bump, notify } = usePharmacyStore()
  const [qty, setQty] = useState<Record<string, number>>({})
  const [picked, setPicked] = useState<Record<string, boolean>>({})

  const groups = useMemo(() => {
    if (!data) return []
    return data.suppliers
      .map((s) => ({ supplier: s, items: data.items.filter((i) => i.supplierId === s.id) }))
      .filter((g) => g.items.length)
  }, [data])

  const q = (id: string, fallback: number) => qty[id] ?? fallback
  const pending = (data?.items ?? []).filter((i) => !i.ordered)
  const selected = pending.filter((i) => picked[i.medicineId] ?? true)
  const total = selected.reduce((n, i) => n + q(i.medicineId, i.suggestedQty) * i.unitCost, 0)

  const order = async (items: typeof selected) => {
    await markOrdered(items.map((i) => ({ medicineId: i.medicineId, qty: q(i.medicineId, i.suggestedQty) })))
    bump()
    notify(`${items.length} item${items.length === 1 ? '' : 's'} marked as ordered`)
  }

  const copyOrder = (supplierName: string, items: typeof selected) => {
    const text =
      `Order from Shree Medico for ${supplierName}:\n` +
      items.map((i) => `• ${medicineById(i.medicineId).brand} ${medicineById(i.medicineId).strength} × ${q(i.medicineId, i.suggestedQty)}`).join('\n')
    navigator.clipboard?.writeText(text).catch(() => {})
    notify('Order copied — paste it into WhatsApp or SMS', 'info')
  }

  if (load === 'error') {
    return <Card className="mt-6"><ErrorState onRetry={reload} /></Card>
  }
  if (load === 'loading' || !data) {
    return <Card className="mt-6"><SkeletonRows rows={8} /></Card>
  }
  if (data.items.length === 0) {
    return <Card className="mt-6"><EmptyState title="Nothing to reorder" body="Add medicines from All stock or an alert, and they'll appear here." /></Card>
  }

  return (
    <div className="mt-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-muted">
          Suggested quantities cover supplier lead time plus two weeks of forecast demand and a safety buffer.{' '}
          <span className="font-medium text-text tabular">{selected.length}</span> selected · estimated purchase{' '}
          <span className="font-medium text-text tabular">{fmtRs(total)}</span>
        </p>
        <Button variant="primary" icon={ShoppingCart} disabled={!selected.length} onClick={() => order(selected)}>
          Mark {selected.length} as ordered
        </Button>
      </div>

      <div className="mt-4 space-y-6">
        {groups.map(({ supplier, items }) => {
          const open = items.filter((i) => !i.ordered && (picked[i.medicineId] ?? true))
          return (
            <Card key={supplier.id}>
              <div className="flex flex-wrap items-center justify-between gap-3 px-5 py-4">
                <div className="min-w-0">
                  <h2 className="text-base font-semibold">{supplier.name}</h2>
                  <p className="flex flex-wrap items-center gap-x-3 text-sm text-muted">
                    <span className="inline-flex items-center gap-1"><Truck className="size-3.5" aria-hidden /> Delivers in {supplier.leadDays} days</span>
                    <a href={`tel:${supplier.phone.replace(/\s/g, '')}`} className="inline-flex items-center gap-1 hover:text-primary"><Phone className="size-3.5" aria-hidden /> {supplier.phone}</a>
                  </p>
                </div>
                <Button size="sm" icon={Copy} disabled={!open.length} onClick={() => copyOrder(supplier.name, open)}>Copy order</Button>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full min-w-[720px] text-left text-sm">
                  <thead className="border-y border-border bg-bg text-muted">
                    <tr>
                      <th scope="col" className="w-10 px-4 py-2.5"><span className="sr-only">Select</span></th>
                      <th scope="col" className="px-4 py-2.5 font-medium">Medicine</th>
                      <th scope="col" className="px-4 py-2.5 text-right font-medium">In stock</th>
                      <th scope="col" className="px-4 py-2.5 text-right font-medium">Forecast 7 d / 30 d</th>
                      <th scope="col" className="px-4 py-2.5 text-right font-medium">Safety</th>
                      <th scope="col" className="px-4 py-2.5 text-right font-medium">Order qty</th>
                      <th scope="col" className="px-4 py-2.5 text-right font-medium">Cost</th>
                      <th scope="col" className="px-4 py-2.5"><span className="sr-only">Actions</span></th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border">
                    {items.map((i) => {
                      const m = medicineById(i.medicineId)
                      const value = q(i.medicineId, i.suggestedQty)
                      return (
                        <tr key={i.medicineId}>
                          <td className="px-4 py-3">
                            {!i.ordered && (
                              <input
                                type="checkbox"
                                aria-label={`Select ${m.brand}`}
                                checked={picked[i.medicineId] ?? true}
                                onChange={(e) => setPicked((p) => ({ ...p, [i.medicineId]: e.target.checked }))}
                                className="size-4 accent-[#0F766E]"
                              />
                            )}
                          </td>
                          <td className="px-4 py-3">
                            {onOpenMedicine ? (
                              <button type="button" onClick={() => onOpenMedicine(i.medicineId)} className="text-left font-medium hover:text-primary hover:underline">
                                {m.brand} <span className="font-normal text-muted">{m.strength}</span>
                              </button>
                            ) : (
                              <p className="font-medium">{m.brand} <span className="font-normal text-muted">{m.strength}</span></p>
                            )}
                            {m.critical && <Chip tone="danger" className="mt-1">Critical</Chip>}
                          </td>
                          <td className="px-4 py-3 text-right tabular">{fmtNum(i.stock)}</td>
                          <td className="px-4 py-3 text-right tabular">{i.forecast7} / {i.forecast30}</td>
                          <td className="px-4 py-3 text-right tabular">{i.safetyStock}</td>
                          <td className="px-4 py-3 text-right">
                            {i.ordered ? (
                              <span className="tabular">{i.ordered.qty}</span>
                            ) : (
                              <>
                                <label className="sr-only" htmlFor={`rq-${i.medicineId}`}>Order quantity for {m.brand}</label>
                                <input
                                  id={`rq-${i.medicineId}`}
                                  type="number"
                                  min={0}
                                  value={value}
                                  onChange={(e) => {
                                    const n = Math.max(0, Number(e.target.value))
                                    setQty((s) => ({ ...s, [i.medicineId]: n }))
                                    setReorderQty(i.medicineId, n)
                                  }}
                                  className="h-9 w-20 rounded-lg border border-border px-2 text-right text-sm tabular focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
                                />
                              </>
                            )}
                          </td>
                          <td className="px-4 py-3 text-right tabular">{fmtRs(value * i.unitCost)}</td>
                          <td className="px-4 py-3 text-right">
                            {i.ordered ? (
                              <Chip tone="success" icon={CheckCircle2}>Ordered · arrives {fmtDate(i.ordered.expectedDelivery).replace(/ \d{4}$/, '')}</Chip>
                            ) : (
                              <div className="flex justify-end gap-1">
                                <Button size="sm" onClick={() => order([i])}>Ordered</Button>
                                <button
                                  type="button"
                                  aria-label={`Remove ${m.brand}`}
                                  onClick={async () => { await removeFromReorder(i.medicineId); bump() }}
                                  className="rounded-lg p-2 text-muted hover:bg-bg hover:text-danger"
                                >
                                  <Trash2 className="size-4" aria-hidden />
                                </button>
                              </div>
                            )}
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            </Card>
          )
        })}
      </div>
    </div>
  )
}
