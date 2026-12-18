import React, { useState } from 'react'
import { AlertTriangle, CheckCircle2, CircleSlash, Clock, PackageCheck, Smartphone, UserCheck, X } from 'lucide-react'

import { Shell } from '../shared/pharmacy/components/Shell'
import { Button, Card, Chip, EmptyState, ErrorState, Modal, PageHeader, SkeletonRows, cn, timeAgo } from '../shared/pharmacy/components/ui'
import type { Navigate } from '../shared/pharmacy/nav'
import { decideReservation, getReservations } from '../shared/pharmacy/services/api'
import { usePharmacyStore } from '../shared/pharmacy/store'
import type { ReservationState } from '../shared/pharmacy/types'
import { useAsync } from '../shared/pharmacy/useAsync'

type Props = Partial<typeof args> & { onNavigate?: Navigate }

export default function Reservations(props: Props) {
  const { state, tab: initialTab, onNavigate } = { ...args, ...props }
  const { state: load, data, reload } = useAsync(getReservations, [], state === 'default' ? null : state)
  const { bump, notify } = usePharmacyStore()
  const [tab, setTab] = useState<TabId>(initialTab as TabId)
  const [declining, setDeclining] = useState<string | null>(null)
  const [reason, setReason] = useState(REASONS[0])

  const list = (data ?? []).filter((r) => TAB_STATES[tab].includes(r.status))
  const decide = async (id: string, s: ReservationState, msg: string, why?: string) => {
    await decideReservation(id, s, why)
    bump()
    notify(msg)
  }

  return (
    <Shell active="reservations" onNavigate={onNavigate}>
      <PageHeader title="Reservations" helper="Patients ask you to hold medicines through the Pharmora app. Reply quickly — they see your answer straight away. Patients stay anonymous." />

      <div className="mt-6 flex gap-1 overflow-x-auto rounded-xl border border-border bg-surface p-1 sm:inline-flex" role="tablist" aria-label="Reservation status">
        {TABS.map((t) => {
          const n = (data ?? []).filter((r) => TAB_STATES[t.id].includes(r.status)).length
          return (
            <button key={t.id} type="button" role="tab" aria-selected={tab === t.id} onClick={() => setTab(t.id)} className={cn('h-8 flex-1 whitespace-nowrap rounded-lg px-3 text-sm font-medium transition-colors duration-150 sm:flex-none', tab === t.id ? 'bg-primary text-white' : 'text-muted hover:text-text')}>
              {t.label} <span className="tabular opacity-80">{data ? n : ''}</span>
            </button>
          )
        })}
      </div>

      <div className="mt-4">
        {load === 'error' ? (
          <Card><ErrorState onRetry={reload} /></Card>
        ) : load === 'loading' || !data ? (
          <Card><SkeletonRows rows={5} /></Card>
        ) : list.length === 0 ? (
          <Card><EmptyState icon={PackageCheck} title={tab === 'new' ? 'No new requests' : 'Nothing here'} body={tab === 'new' ? 'New holds from the patient app will appear here.' : undefined} /></Card>
        ) : (
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
            {list.map((r) => {
              const missing = r.lines.filter((l) => !l.inStock)
              return (
                <Card key={r.id} className="flex flex-col p-5">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <p className="text-[15px] font-semibold">{r.patientCode}</p>
                      <p className="mt-0.5 flex items-center gap-1 text-sm text-muted">
                        <Clock className="size-3.5" aria-hidden /> {timeAgo(r.createdAt)} · hold for {r.pickupWindowMins >= 60 ? `${r.pickupWindowMins / 60} h` : `${r.pickupWindowMins} min`}
                      </p>
                    </div>
                    <StateChip status={r.status} />
                  </div>
                  <ul className="mt-4 space-y-2">
                    {r.lines.map((l) => (
                      <li key={l.medicineId} className="flex items-center justify-between gap-3 text-sm">
                        <span className="min-w-0 truncate">{l.name}{l.qty ? ` × ${l.qty}` : ''}</span>
                        {l.inStock ? (
                          <span className="inline-flex shrink-0 items-center gap-1 text-success"><CheckCircle2 className="size-3.5" aria-hidden /> {l.qtyOnHand} on hand</span>
                        ) : (
                          <span className="inline-flex shrink-0 items-center gap-1 text-danger"><CircleSlash className="size-3.5" aria-hidden /> Out</span>
                        )}
                      </li>
                    ))}
                  </ul>
                  {r.source === 'patient_app' && (
                    <p className="mt-3 inline-flex items-center gap-1 text-xs text-muted"><Smartphone className="size-3.5" aria-hidden /> Placed just now in the Pharmora app</p>
                  )}
                  {r.status === 'requested' && missing.length > 0 && (
                    <p className="mt-3 flex items-start gap-1.5 rounded-lg bg-warning-tint px-3 py-2 text-sm text-warning">
                      <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden /> {missing.map((m) => m.name).join(', ')} out of stock here.
                    </p>
                  )}
                  {r.declineReason && <p className="mt-3 text-sm text-muted">Declined: {r.declineReason}</p>}

                  <div className="mt-auto flex flex-wrap gap-2 pt-4">
                    {r.status === 'requested' && (
                      <>
                        <Button size="sm" variant="primary" icon={CheckCircle2} onClick={() => decide(r.id, 'confirmed', `${r.patientCode} confirmed`)}>Confirm</Button>
                        <Button size="sm" icon={X} onClick={() => { setDeclining(r.id); setReason(missing.length ? 'Out of stock' : REASONS[0]) }}>Decline</Button>
                      </>
                    )}
                    {r.status === 'confirmed' && <Button size="sm" variant="primary" icon={PackageCheck} onClick={() => decide(r.id, 'ready', 'Marked ready — patient notified')}>Mark ready</Button>}
                    {r.status === 'ready' && (
                      <>
                        <Button size="sm" variant="primary" icon={UserCheck} onClick={() => decide(r.id, 'picked_up', 'Marked picked up')}>Picked up</Button>
                        <Button size="sm" onClick={() => decide(r.id, 'expired', 'Marked as not collected')}>Not collected</Button>
                      </>
                    )}
                  </div>
                </Card>
              )
            })}
          </div>
        )}
      </div>

      <Modal
        open={!!declining}
        onClose={() => setDeclining(null)}
        title="Decline reservation"
        footer={
          <>
            <Button onClick={() => setDeclining(null)}>Cancel</Button>
            <Button variant="danger" onClick={() => { if (declining) decide(declining, 'declined', 'Reservation declined — patient notified', reason); setDeclining(null) }}>Decline</Button>
          </>
        }
      >
        <fieldset>
          <legend className="mb-3 text-sm text-muted">The patient sees this reason and is shown other pharmacies nearby.</legend>
          <div className="space-y-2">
            {REASONS.map((r) => (
              <label key={r} className="flex cursor-pointer items-center gap-2 text-sm">
                <input type="radio" name="reason" checked={reason === r} onChange={() => setReason(r)} className="size-4 accent-[#0F766E]" /> {r}
              </label>
            ))}
          </div>
        </fieldset>
      </Modal>
    </Shell>
  )
}

export const args = {
  state: 'default',
  tab: 'new',
}

export const argTypes = {
  state: { control: 'select', options: ['default', 'loading', 'error'] },
  tab: { control: 'radio', options: ['new', 'confirmed', 'ready', 'history'] },
}

type TabId = 'new' | 'confirmed' | 'ready' | 'history'
const TABS: { id: TabId; label: string }[] = [
  { id: 'new', label: 'New' },
  { id: 'confirmed', label: 'Confirmed' },
  { id: 'ready', label: 'Ready for pickup' },
  { id: 'history', label: 'History' },
]
const TAB_STATES: Record<TabId, ReservationState[]> = {
  new: ['requested'],
  confirmed: ['confirmed'],
  ready: ['ready'],
  history: ['picked_up', 'declined', 'expired', 'cancelled'],
}
const REASONS = ['Out of stock', 'Not enough quantity', 'Prescription needed in person', 'Closing soon']

function StateChip({ status }: { status: ReservationState }) {
  switch (status) {
    case 'requested': return <Chip tone="info" icon={Clock}>New</Chip>
    case 'confirmed': return <Chip tone="primary" icon={CheckCircle2}>Confirmed</Chip>
    case 'ready': return <Chip tone="success" icon={PackageCheck}>Ready</Chip>
    case 'picked_up': return <Chip tone="success" icon={UserCheck}>Picked up</Chip>
    case 'declined': return <Chip tone="neutral" icon={X}>Declined</Chip>
    case 'expired': return <Chip tone="warning" icon={Clock}>Not collected</Chip>
    default: return <Chip tone="neutral" icon={CircleSlash}>Cancelled by patient</Chip>
  }
}
