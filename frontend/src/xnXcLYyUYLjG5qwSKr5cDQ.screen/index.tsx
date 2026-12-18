import React, { useEffect, useState } from 'react'
import { Check, CheckCircle2, ClipboardList, Download, FileSpreadsheet, FolderOpen, Loader2, Plug, ShieldCheck, XCircle } from 'lucide-react'

import { Button, Card, Field, cn, fmtNum, inputCls } from '../shared/pharmacy/components/ui'
import { DEFAULT_SETTINGS } from '../shared/pharmacy/mock/seed'
import { FIRST_SYNC_SUMMARY, completeOnboarding } from '../shared/pharmacy/services/api'
import type { BillingSoftware, ConnectMethod } from '../shared/pharmacy/types'

type Props = Partial<typeof args> & { onFinish?: () => void }

export default function Onboarding(props: Props) {
  const { step: initialStep, onFinish } = { ...args, ...props }
  const [step, setStep] = useState(Number(initialStep))
  const [form, setForm] = useState({
    pharmacyName: DEFAULT_SETTINGS.pharmacyName,
    address: DEFAULT_SETTINGS.address,
    licence: '',
    opensAt: DEFAULT_SETTINGS.opensAt,
    closesAt: DEFAULT_SETTINGS.closesAt,
    software: 'Marg-style ERP' as BillingSoftware,
    method: 'folder' as ConnectMethod,
    folder: '',
    fileName: '',
  })
  const [consent, setConsent] = useState(false)
  const set = (patch: Partial<typeof form>) => setForm((f) => ({ ...f, ...patch }))

  const canNext =
    step === 1 ? form.pharmacyName.trim() && form.address.trim() :
    step === 2 ? !!form.software :
    step === 3 ? (form.method === 'folder' ? !!form.folder : form.method === 'upload' ? !!form.fileName : false) :
    step === 4 ? consent : true

  return (
    <main className="min-h-screen w-full bg-bg px-4 py-8 sm:py-12">
      <div className="mx-auto w-full max-w-2xl">
        <div className="mb-8 flex items-center gap-2.5">
          <span className="flex size-9 items-center justify-center rounded-xl bg-primary text-white">
            <ClipboardList className="size-5" aria-hidden />
          </span>
          <span className="text-lg font-semibold">Set up Pharmora Pharmacy</span>
        </div>

        {step <= 4 && (
          <ol className="mb-6 grid grid-cols-2 gap-2 sm:grid-cols-4" aria-label="Setup steps">
            {STEPS.map((label, i) => {
              const n = i + 1
              const done = n < step
              const on = n === step
              return (
                <li key={label} aria-current={on ? 'step' : undefined} className="min-w-0">
                  <div className={cn('h-1.5 rounded-full', done || on ? 'bg-primary' : 'bg-border')} />
                  <p className={cn('mt-2 flex items-center gap-1 truncate text-sm', on ? 'font-medium text-text' : 'text-muted')}>
                    {done && <Check className="size-3.5 shrink-0 text-primary" aria-hidden />}
                    <span className="truncate">{label}</span>
                  </p>
                </li>
              )
            })}
          </ol>
        )}

        <Card className="p-6 sm:p-8">
          {step === 1 && (
            <section className="space-y-5">
              <Heading title="Your pharmacy" body="Shown to patients nearby when they search. You can change it later in Settings." />
              <Field label="Pharmacy name" htmlFor="ob-name">
                <input id="ob-name" value={form.pharmacyName} onChange={(e) => set({ pharmacyName: e.target.value })} className={inputCls} />
              </Field>
              <Field label="Address" htmlFor="ob-addr">
                <input id="ob-addr" value={form.address} onChange={(e) => set({ address: e.target.value })} className={inputCls} />
              </Field>
              <Field label="Drug licence number" hint="Form 20/21. Used only to verify your pharmacy, never shown to patients." htmlFor="ob-lic">
                <input id="ob-lic" value={form.licence} onChange={(e) => set({ licence: e.target.value })} placeholder="MH-THN-XXXXXX" className={inputCls} />
              </Field>
              <div className="grid grid-cols-2 gap-4">
                <Field label="Opens at" htmlFor="ob-open">
                  <input id="ob-open" type="time" value={form.opensAt} onChange={(e) => set({ opensAt: e.target.value })} className={inputCls} />
                </Field>
                <Field label="Closes at" htmlFor="ob-close">
                  <input id="ob-close" type="time" value={form.closesAt} onChange={(e) => set({ closesAt: e.target.value })} className={inputCls} />
                </Field>
              </div>
            </section>
          )}

          {step === 2 && (
            <section className="space-y-5">
              <Heading title="Your billing software" body="We read stock and daily sales from it, so you never type stock twice." />
              <Field label="Billing software" htmlFor="ob-sw">
                <select id="ob-sw" value={form.software} onChange={(e) => set({ software: e.target.value as BillingSoftware })} className={inputCls}>
                  {SOFTWARE.map((s) => (
                    <option key={s}>{s}</option>
                  ))}
                </select>
              </Field>
              <p className="rounded-xl bg-info-tint px-4 py-3 text-sm text-info">
                {form.software === 'Other / Excel'
                  ? 'No problem — export stock as a CSV or Excel file and upload it, or point us at a folder where you save it.'
                  : `${form.software} can save a stock report to a folder automatically. We'll show you how in the next step.`}
              </p>
            </section>
          )}

          {step === 3 && (
            <section className="space-y-5">
              <Heading title="Connect your stock" body="Choose how stock gets from your billing PC to Pharmora." />
              <div className="grid gap-3 sm:grid-cols-3" role="radiogroup" aria-label="Connection method">
                {METHODS.map((m) => {
                  const on = form.method === m.id
                  return (
                    <button
                      key={m.id}
                      type="button"
                      role="radio"
                      aria-checked={on}
                      disabled={m.id === 'api'}
                      onClick={() => set({ method: m.id })}
                      className={cn('flex flex-col items-start gap-2 rounded-2xl border p-4 text-left transition-colors duration-150 disabled:cursor-not-allowed disabled:opacity-60', on ? 'border-primary bg-primary-tint/40 ring-1 ring-primary' : 'border-border hover:border-primary/40')}
                    >
                      <m.icon className="size-5 text-primary" aria-hidden />
                      <span className="text-sm font-medium">{m.label}</span>
                      <span className="text-xs text-muted">{m.body}</span>
                    </button>
                  )
                })}
              </div>
              {form.method === 'folder' && (
                <Field label="Export folder" hint={`In ${form.software}, set the stock report to save here every hour.`}>
                  <div className="flex gap-2">
                    <input readOnly value={form.folder} placeholder="No folder chosen" aria-label="Export folder" className={inputCls} />
                    <Button icon={FolderOpen} onClick={() => set({ folder: 'D:\\Marg\\Export\\Stock' })}>Choose</Button>
                  </div>
                </Field>
              )}
              {form.method === 'upload' && (
                <Field label="Stock file" hint="CSV or Excel, one row per batch.">
                  <div className="flex gap-2">
                    <input readOnly value={form.fileName} placeholder="No file chosen" aria-label="Stock file" className={inputCls} />
                    <Button icon={FileSpreadsheet} onClick={() => set({ fileName: 'stock_export_today.xlsx' })}>Browse</Button>
                  </div>
                </Field>
              )}
              <a
                href={`data:text/csv;charset=utf-8,${encodeURIComponent('medicine,salt,strength,form,batch,quantity,expiry,daily_units_sold\nDolo 650,Paracetamol,650 mg,Tablet,DL4471,70,2026-09-30,18\n')}`}
                download="medifind_sample_stock.csv"
                className="inline-flex items-center gap-1.5 text-sm font-medium text-primary hover:underline"
              >
                <Download className="size-4" aria-hidden /> Download sample file format
              </a>
            </section>
          )}

          {step === 4 && (
            <section className="space-y-5">
              <Heading title="What we share" body="Only these fields leave your shop. Nothing else is read." />
              <ul className="grid gap-2 sm:grid-cols-2">
                {SHARED_FIELDS.map((f) => (
                  <li key={f} className="flex items-center gap-2 text-sm">
                    <CheckCircle2 className="size-4 shrink-0 text-success" aria-hidden /> {f}
                  </li>
                ))}
              </ul>
              <div className="flex items-start gap-3 rounded-xl bg-success-tint p-4">
                <ShieldCheck className="mt-0.5 size-5 shrink-0 text-success" aria-hidden />
                <div>
                  <p className="text-sm font-semibold text-text">No patient names, bills or customer prices are shared.</p>
                  <ul className="mt-2 space-y-1 text-sm text-muted">
                    {NOT_SHARED.map((f) => (
                      <li key={f} className="flex items-center gap-2"><XCircle className="size-3.5 text-danger" aria-hidden /> {f}</li>
                    ))}
                  </ul>
                </div>
              </div>
              <label className="flex cursor-pointer items-start gap-3 text-sm">
                <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} className="mt-0.5 size-4 accent-[#0F766E]" />
                I agree to share these stock fields with Pharmora. I can stop sharing at any time in Settings.
              </label>
            </section>
          )}

          {step === 5 && <FirstSync onDone={onFinish} />}

          {step <= 4 && (
            <div className="mt-8 flex items-center justify-between gap-3 border-t border-border pt-5">
              <Button variant="ghost" onClick={() => setStep((s) => s - 1)} disabled={step === 1}>Back</Button>
              <Button
                variant="primary"
                disabled={!canNext}
                onClick={() => {
                  if (step === 4) completeOnboarding({ pharmacyName: form.pharmacyName, address: form.address, licence: form.licence || DEFAULT_SETTINGS.licence, opensAt: form.opensAt, closesAt: form.closesAt, software: form.software, method: form.method, folder: form.folder || DEFAULT_SETTINGS.folder })
                  setStep((s) => s + 1)
                }}
              >
                {step === 4 ? 'Finish and sync' : 'Continue'}
              </Button>
            </div>
          )}
        </Card>
      </div>
    </main>
  )
}

export const args = {
  step: 1,
}

export const argTypes = {
  step: { control: 'select', options: [1, 2, 3, 4, 5] },
}

const STEPS = ['Pharmacy', 'Software', 'Connect', 'Consent']
const SOFTWARE: BillingSoftware[] = ['Marg-style ERP', 'Pharmarack', 'Busy', 'Tally', 'GoFrugal', 'eVitalRx', 'Other / Excel']
const METHODS: { id: ConnectMethod; label: string; body: string; icon: typeof Plug }[] = [
  { id: 'folder', label: 'Auto-export folder', body: 'Syncs every hour by itself. Recommended.', icon: FolderOpen },
  { id: 'upload', label: 'Upload CSV/Excel', body: 'Upload a file whenever you like.', icon: FileSpreadsheet },
  { id: 'api', label: 'API (coming soon)', body: 'Direct connection for supported software.', icon: Plug },
]
const SHARED_FIELDS = ['Medicine name', 'Salt', 'Strength', 'Form', 'Batch number', 'Quantity', 'Expiry date', 'Daily units sold']
const NOT_SHARED = ['Patient or customer names', 'Bills and invoices', 'Selling prices to customers']

function Heading({ title, body }: { title: string; body: string }) {
  return (
    <div>
      <h1 className="text-xl font-semibold tracking-tight">{title}</h1>
      <p className="mt-1 text-sm text-muted">{body}</p>
    </div>
  )
}

function FirstSync({ onDone }: { onDone?: () => void }) {
  const [pct, setPct] = useState(0)
  const [summary, setSummary] = useState(FIRST_SYNC_SUMMARY)
  useEffect(() => {
    const t = setInterval(() => setPct((p) => (p >= 100 ? 100 : p + 8)), 80)
    import('../shared/pharmacy/services/api')
      .then((m) => Promise.all([m.getInventory().catch(() => []), m.getSyncPage().catch(() => null)]))
      .then(([inv, syncPage]) => {
        const meds = inv.length
        const batches = inv.reduce((sum, r) => sum + r.batches.length, 0)
        const needReview = syncPage ? syncPage.matches.filter((m) => m.status === 'pending').length : 0
        const autoMatched = syncPage ? syncPage.matches.filter((m) => m.status === 'confirmed').length : meds
        if (meds > 0 || syncPage) {
          setSummary({ medicines: meds, batches, autoMatched, needReview })
        }
      })
      .catch(() => {})
    return () => clearInterval(t)
  }, [])
  const done = pct >= 100
  const stage = pct < 35 ? 'Reading your export…' : pct < 70 ? 'Matching medicine names…' : pct < 100 ? 'Building forecasts…' : 'Done'
  const s = summary
  return (
    <section aria-live="polite">
      <h1 className="text-xl font-semibold tracking-tight">{done ? 'Your first sync is done' : 'Running your first sync'}</h1>
      <p className="mt-1 text-sm text-muted">{done ? 'Stock is in. Forecasts and alerts are ready.' : 'This usually takes under a minute.'}</p>
      <div className="mt-6">
        <div className="flex items-center justify-between text-sm">
          <span className="flex items-center gap-2">
            {done ? <CheckCircle2 className="size-4 text-success" aria-hidden /> : <Loader2 className="size-4 animate-spin text-primary" aria-hidden />}
            {stage}
          </span>
          <span className="tabular text-muted">{pct}%</span>
        </div>
        <div className="mt-2 h-2 overflow-hidden rounded-full bg-border" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100} aria-label="Sync progress">
          <div className="h-full rounded-full bg-primary transition-[width] duration-100 ease-linear" style={{ width: `${pct}%` }} />
        </div>
      </div>
      {done && (
        <>
          <dl className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-4">
            <SummaryStat label="Medicines" value={fmtNum(s.medicines)} />
            <SummaryStat label="Batches imported" value={fmtNum(s.batches)} />
            <SummaryStat label="Names auto-matched" value={String(s.autoMatched)} />
            <SummaryStat label="Need your review" value={String(s.needReview)} tone="warning" />
          </dl>
          <p className="mt-4 text-sm text-muted">Review the {s.needReview} unmatched names any time on Data Sync.</p>
          <div className="mt-8 flex justify-end border-t border-border pt-5">
            <Button variant="primary" onClick={onDone}>Go to dashboard</Button>
          </div>
        </>
      )}
    </section>
  )
}

function SummaryStat({ label, value, tone }: { label: string; value: string; tone?: 'warning' }) {
  return (
    <div className={cn('rounded-xl p-3', tone === 'warning' ? 'bg-warning-tint' : 'bg-bg')}>
      <dt className={cn('text-xs', tone === 'warning' ? 'text-warning' : 'text-muted')}>{label}</dt>
      <dd className="mt-1 text-xl font-semibold tabular">{value}</dd>
    </div>
  )
}
