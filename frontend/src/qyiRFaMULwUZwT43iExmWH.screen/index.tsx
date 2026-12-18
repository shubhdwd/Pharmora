import React, { useState } from 'react'
import { ArrowDownLeft, ArrowUpRight, Check, HandHeart, MapPin, Plus, Trash2, X } from 'lucide-react'

import { Shell } from '../shared/pharmacy/components/Shell'
import { Button, Card, CardHeader, Chip, EmptyState, ErrorState, Field, Modal, PageHeader, SkeletonRows, cn, fmtDate, fmtNum, fmtRs, inputCls, timeAgo } from '../shared/pharmacy/components/ui'
import type { Navigate } from '../shared/pharmacy/nav'
import { createListing, currentBatches, getSurplus, getSurplusMatches, MEDICINES, removeListing, requestListing, respondRequest, type SurplusShortageMatch } from '../shared/pharmacy/services/api'
import { usePharmacyStore } from '../shared/pharmacy/store'
import type { RequestStatus } from '../shared/pharmacy/types'
import { useAsync } from '../shared/pharmacy/useAsync'

type Props = Partial<typeof args> & { onNavigate?: Navigate }

export default function SurplusRequests(props: Props) {
  const { state, tab: initialTab, onNavigate } = { ...args, ...props }
  const { state: load, data, reload } = useAsync(getSurplus, [], state === 'default' ? null : state)
  const { bump, notify } = usePharmacyStore()
  const [tab, setTab] = useState<'nearby' | 'mine' | 'requests'>(initialTab as 'nearby')
  const [listing, setListing] = useState<null | { medicineId: string }>(null)
  const [requesting, setRequesting] = useState<null | { id: string; max: number; name: string }>(null)
  const [reqQty, setReqQty] = useState('')
  const [matchModal, setMatchModal] = useState<null | { name: string; matches: SurplusShortageMatch[] }>(null)

  const respond = async (id: string, s: RequestStatus, msg: string) => {
    await respondRequest(id, s)
    bump()
    notify(msg)
  }
  const incoming = data?.requests.filter((r) => r.direction === 'received' && r.status === 'requested').length ?? 0

  return (
    <Shell active="surplus" onNavigate={onNavigate}>
      <PageHeader
        title="Surplus & Requests"
        helper="Pass stock you won't sell before expiry to pharmacies nearby, and pick up what you're short of. At cost, between pharmacies only."
        actions={<Button variant="primary" icon={Plus} onClick={() => setListing({ medicineId: data?.suggestions[0]?.medicineId ?? MEDICINES[0].id })}>List surplus</Button>}
      />

      {load === 'error' ? (
        <Card className="mt-6"><ErrorState onRetry={reload} /></Card>
      ) : load === 'loading' || !data ? (
        <Card className="mt-6"><SkeletonRows rows={7} /></Card>
      ) : (
        <div className="mt-6 grid gap-6 xl:grid-cols-[minmax(0,1fr)_20rem]">
          <div className="min-w-0">
            <div className="flex gap-1 overflow-x-auto rounded-xl border border-border bg-surface p-1" role="tablist" aria-label="Surplus views">
              {([
                ['nearby', `Nearby surplus (${data.nearby.length})`],
                ['mine', `My listings (${data.mine.length})`],
                ['requests', `Requests${incoming ? ` (${incoming} new)` : ''}`],
              ] as const).map(([id, label]) => (
                <button key={id} type="button" role="tab" aria-selected={tab === id} onClick={() => setTab(id)} className={cn('h-8 flex-1 whitespace-nowrap rounded-lg px-3 text-sm font-medium transition-colors duration-150 sm:flex-none', tab === id ? 'bg-primary text-white' : 'text-muted hover:text-text')}>
                  {label}
                </button>
              ))}
            </div>

            <Card className="mt-4">
              {tab === 'nearby' && (
                <ul className="divide-y divide-border">
                  {data.nearby.map((l) => (
                    <li key={l.id} className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center">
                      <div className="min-w-0 flex-1">
                        <p className="text-[15px] font-medium">{l.medicine.brand} <span className="font-normal text-muted">{l.medicine.strength}</span></p>
                        <p className="mt-0.5 flex flex-wrap items-center gap-x-2 text-sm text-muted">
                          <span className="inline-flex items-center gap-1"><MapPin className="size-3.5" aria-hidden />{l.pharmacy.name} · {l.distanceKm} km</span>
                        </p>
                        <p className="mt-1 text-sm text-muted tabular">{fmtNum(l.quantity)} units · batch {l.batchNo} · expires {fmtDate(l.expiry)}{l.note ? ` · ${l.note}` : ''}</p>
                      </div>
                      <div className="flex items-center gap-2">
                        <Chip tone={l.price === 'at_cost' ? 'primary' : 'info'}>{l.price === 'at_cost' ? 'At cost' : 'Discounted'}</Chip>
                        {l.requested ? (
                          <Chip tone="success" icon={Check}>Requested</Chip>
                        ) : (
                          <Button size="sm" onClick={() => { setRequesting({ id: l.id, max: l.quantity, name: l.medicine.brand }); setReqQty(String(Math.min(10, l.quantity))) }}>Request</Button>
                        )}
                      </div>
                    </li>
                  ))}
                </ul>
              )}

              {tab === 'mine' &&
                (data.mine.length === 0 ? (
                  <EmptyState icon={HandHeart} title="You haven't listed anything" body="List batches you won't sell before expiry, so a pharmacy nearby can use them." />
                ) : (
                  <ul className="divide-y divide-border">
                    {data.mine.map((l) => (
                      <li key={l.id} className="flex items-center gap-3 px-5 py-4">
                        <div className="min-w-0 flex-1">
                          <p className="text-[15px] font-medium">{l.medicine.brand} <span className="font-normal text-muted">{l.medicine.strength}</span></p>
                          <p className="mt-0.5 text-sm text-muted tabular">{fmtNum(l.quantity)} units · batch {l.batchNo} · expires {fmtDate(l.expiry)} · listed {timeAgo(l.createdAt)}</p>
                        </div>
                        <Button
                          size="sm"
                          onClick={async () => {
                            const matches = await getSurplusMatches(l.id).catch(() => [])
                            setMatchModal({ name: l.medicine.brand, matches })
                          }}
                        >
                          Shortage matches
                        </Button>
                        <button type="button" aria-label={`Remove listing for ${l.medicine.brand}`} onClick={async () => { await removeListing(l.id); bump(); notify('Listing removed') }} className="rounded-lg p-2 text-muted hover:bg-bg hover:text-danger">
                          <Trash2 className="size-4" aria-hidden />
                        </button>
                      </li>
                    ))}
                  </ul>
                ))}

              {tab === 'requests' && (
                <ul className="divide-y divide-border">
                  {data.requests.map((r) => (
                    <li key={r.id} className="flex flex-col gap-3 px-5 py-4 sm:flex-row sm:items-center">
                      <span className={cn('flex size-9 shrink-0 items-center justify-center rounded-full', r.direction === 'received' ? 'bg-info-tint text-info' : 'bg-primary-tint text-primary-dark')} aria-hidden>
                        {r.direction === 'received' ? <ArrowDownLeft className="size-4" /> : <ArrowUpRight className="size-4" />}
                      </span>
                      <div className="min-w-0 flex-1">
                        <p className="text-[15px] font-medium">
                          {r.direction === 'received' ? `${r.pharmacy.name} wants` : `You asked ${r.pharmacy.name} for`} {r.quantity} × {r.medicine.brand}
                        </p>
                        <p className="mt-0.5 text-sm text-muted">{r.distanceKm} km away · {timeAgo(r.createdAt)}</p>
                      </div>
                      <div className="flex flex-wrap items-center gap-2">
                        <RequestChip status={r.status} />
                        {r.direction === 'received' && r.status === 'requested' && (
                          <>
                            <Button size="sm" variant="primary" icon={Check} onClick={() => respond(r.id, 'accepted', 'Request accepted')}>Accept</Button>
                            <Button size="sm" icon={X} onClick={() => respond(r.id, 'declined', 'Request declined')}>Decline</Button>
                          </>
                        )}
                        {r.direction === 'received' && r.status === 'accepted' && (
                          <Button size="sm" onClick={() => respond(r.id, 'handed_over', 'Marked as handed over')}>Mark handed over</Button>
                        )}
                        {r.direction === 'sent' && (r.status === 'requested' || r.status === 'accepted') && (
                          <Button size="sm" icon={X} onClick={() => respond(r.id, 'cancelled', 'Request cancelled')}>Cancel</Button>
                        )}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>

          {/* Side column */}
          <div className="space-y-6">
            <Card className="p-5">
              <p className="text-sm text-muted">Medicines saved from waste</p>
              <p className="mt-1 text-3xl font-semibold tabular">{fmtNum(data.impact.units)} <span className="text-base font-normal text-muted">units</span></p>
              <p className="mt-1 text-sm text-muted">worth {fmtRs(data.impact.valueRs)}, passed to pharmacies nearby since you joined.</p>
            </Card>
            <Card className="pb-2">
              <CardHeader title="Worth listing" helper="Batches likely to expire before they sell." />
              <ul className="mt-2">
                {data.suggestions.map((s) => (
                  <li key={s.id} className="flex items-center gap-3 px-5 py-2.5">
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-sm font-medium">{s.medicine.brand}</p>
                      <p className="text-xs text-muted">~{s.unitsAtRisk} units · {s.daysToExpiry} days left</p>
                    </div>
                    <Button size="sm" variant="ghost" onClick={() => setListing({ medicineId: s.medicineId })}>List</Button>
                  </li>
                ))}
              </ul>
            </Card>
          </div>
        </div>
      )}

      <ListModal value={listing} onClose={() => setListing(null)} onDone={() => { setListing(null); setTab('mine') }} />

      <Modal
        open={!!requesting}
        onClose={() => setRequesting(null)}
        title={`Request ${requesting?.name ?? ''}`}
        footer={
          <>
            <Button onClick={() => setRequesting(null)}>Cancel</Button>
            <Button
              variant="primary"
              disabled={!requesting || Number(reqQty) < 1 || Number(reqQty) > requesting.max}
              onClick={async () => {
                if (!requesting) return
                await requestListing(requesting.id, Number(reqQty))
                setRequesting(null)
                bump()
                notify('Request sent — they will confirm shortly')
              }}
            >
              Send request
            </Button>
          </>
        }
      >
        <Field label="Quantity" hint={`Up to ${requesting?.max ?? 0} units available.`} htmlFor="req-qty">
          <input id="req-qty" type="number" min={1} max={requesting?.max} value={reqQty} onChange={(e) => setReqQty(e.target.value)} className={inputCls} />
        </Field>
      </Modal>

      <Modal
        open={!!matchModal}
        onClose={() => setMatchModal(null)}
        title={`Nearby shortage matches · ${matchModal?.name ?? ''}`}
        footer={<Button onClick={() => setMatchModal(null)}>Close</Button>}
      >
        {matchModal && matchModal.matches.length === 0 ? (
          <p className="text-sm text-muted">No pharmacies within 5 km currently have an open shortage alert for this medicine.</p>
        ) : (
          <ul className="divide-y divide-border">
            {matchModal?.matches.map((m) => (
              <li key={m.pharmacy_id} className="flex items-start justify-between gap-3 py-3">
                <div className="min-w-0">
                  <p className="text-sm font-semibold text-text">{m.pharmacy_name}</p>
                  <p className="text-xs text-muted">{m.distance_km ?? 0} km away · {m.reason}</p>
                </div>
                <Chip tone={m.shortage_risk === 'high' ? 'danger' : 'warning'}>{m.shortage_risk} risk</Chip>
              </li>
            ))}
          </ul>
        )}
      </Modal>
    </Shell>
  )
}

export const args = {
  state: 'default',
  tab: 'nearby',
}

export const argTypes = {
  state: { control: 'select', options: ['default', 'loading', 'error'] },
  tab: { control: 'radio', options: ['nearby', 'mine', 'requests'] },
}

function RequestChip({ status }: { status: RequestStatus }) {
  if (status === 'requested') return <Chip tone="info">Waiting</Chip>
  if (status === 'accepted') return <Chip tone="primary" icon={Check}>Accepted</Chip>
  if (status === 'declined') return <Chip tone="neutral" icon={X}>Declined</Chip>
  if (status === 'cancelled') return <Chip tone="neutral" icon={X}>Cancelled</Chip>
  return <Chip tone="success" icon={HandHeart}>Handed over</Chip>
}

function ListModal({ value, onClose, onDone }: { value: null | { medicineId: string }; onClose: () => void; onDone: () => void }) {
  const { bump, notify } = usePharmacyStore()
  const [medicineId, setMedicineId] = useState('')
  const [batchId, setBatchId] = useState('')
  const [quantity, setQuantity] = useState('')
  const [price, setPrice] = useState<'at_cost' | 'discounted'>('at_cost')
  const [note, setNote] = useState('')
  const med = medicineId || value?.medicineId || ''
  const batches = med ? currentBatches(med) : []
  const batch = batches.find((b) => b.id === batchId) ?? batches[0]

  React.useEffect(() => {
    if (value) {
      setMedicineId(value.medicineId)
      setBatchId('')
      setQuantity('')
      setNote('')
    }
  }, [value])

  return (
    <Modal
      open={!!value}
      onClose={onClose}
      title="List surplus"
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button
            variant="primary"
            disabled={!batch || Number(quantity) < 1 || Number(quantity) > (batch?.quantity ?? 0)}
            onClick={async () => {
              if (!batch) return
              await createListing({ medicineId: med, batchNo: batch.batchNo, quantity: Number(quantity), expiry: batch.expiry, price, note: note || undefined })
              bump()
              notify('Listed — pharmacies within 3 km can now see it')
              onDone()
            }}
          >
            List it
          </Button>
        </>
      }
    >
      <div className="space-y-4">
        <Field label="Medicine" htmlFor="ls-med">
          <select id="ls-med" value={med} onChange={(e) => { setMedicineId(e.target.value); setBatchId('') }} className={inputCls}>
            {MEDICINES.map((m) => (
              <option key={m.id} value={m.id}>{m.brand} {m.strength}</option>
            ))}
          </select>
        </Field>
        <Field label="Batch" htmlFor="ls-batch">
          <select id="ls-batch" value={batch?.id ?? ''} onChange={(e) => setBatchId(e.target.value)} className={inputCls} disabled={!batches.length}>
            {batches.length === 0 && <option>No stock on hand</option>}
            {batches.map((b) => (
              <option key={b.id} value={b.id}>{b.batchNo} — {b.quantity} units, expires {fmtDate(b.expiry)}</option>
            ))}
          </select>
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Quantity" htmlFor="ls-qty">
            <input id="ls-qty" type="number" min={1} max={batch?.quantity} value={quantity} onChange={(e) => setQuantity(e.target.value)} placeholder={batch ? `max ${batch.quantity}` : ''} className={inputCls} />
          </Field>
          <Field label="Price" htmlFor="ls-price">
            <select id="ls-price" value={price} onChange={(e) => setPrice(e.target.value as 'at_cost')} className={inputCls}>
              <option value="at_cost">At cost</option>
              <option value="discounted">Discounted</option>
            </select>
          </Field>
        </div>
        <Field label="Note (optional)" htmlFor="ls-note">
          <input id="ls-note" value={note} onChange={(e) => setNote(e.target.value)} placeholder="e.g. cold chain maintained" className={inputCls} />
        </Field>
      </div>
    </Modal>
  )
}
