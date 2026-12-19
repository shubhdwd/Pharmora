import React, { useEffect, useRef, useState } from 'react'
import { AlertCircle, FileUp, Info, Plus, QrCode, Search } from 'lucide-react'

import { AppShell } from '../shared/medifind/components/AppShell'
import { Button } from '../shared/medifind/components/Button'
import { ErrorState } from '../shared/medifind/components/EmptyState'
import { MedicineCard } from '../shared/medifind/components/MedicineCard'
import { Skeleton } from '../shared/medifind/components/Skeleton'
import { useT } from '../shared/medifind/i18n/useT'
import type { Navigate } from '../shared/medifind/nav'
import { ApiError, loadPrescription, searchMedicines, suggestMedicines } from '../shared/medifind/services/api'
import { PRESCRIPTIONS } from '../shared/medifind/mock/prescriptions'
import { useAppStore } from '../shared/medifind/store/useAppStore'
import type { Prescription, PrescriptionItem } from '../shared/medifind/types'

type Props = Partial<typeof args> & { onNavigate?: Navigate; onBack?: () => void }

export default function PrescriptionScreen(props: Props) {
  const { state, onNavigate, onBack } = { ...args, ...props }
  const t = useT()
  const setItems = useAppStore((s) => s.setItems)
  const remember = useAppStore((s) => s.rememberPrescription)
  const fileRef = useRef<HTMLInputElement>(null)
  const [status, setStatus] = useState<'input' | 'loading' | 'loaded' | 'error' | 'offline'>(state as 'input')
  const [errorMsg, setErrorMsg] = useState<string | null>(null)
  const [rx, setRx] = useState<Prescription | null>(state === 'loaded' ? PRESCRIPTIONS[0] : null)
  const [items, setLocalItems] = useState<PrescriptionItem[]>(rx?.items ?? [])
  const [rxId, setRxId] = useState('')
  const [qr, setQr] = useState('')
  const [showQr, setShowQr] = useState(false)
  const [finding, setFinding] = useState(false)

  useEffect(() => {
    setStatus(state as 'input')
    if (state === 'loaded') {
      setRx(PRESCRIPTIONS[0])
      setLocalItems(PRESCRIPTIONS[0].items)
    }
  }, [state])

  const load = async (input: { id?: string; file?: File; fileName?: string; qr?: string }) => {
    setStatus('loading')
    setErrorMsg(null)
    try {
      const p = await loadPrescription(input)
      setRx(p)
      setLocalItems(p.items)
      setStatus('loaded')
    } catch (e) {
      setErrorMsg(e instanceof Error ? e.message : null)
      setStatus(e instanceof ApiError && e.kind === 'offline' ? 'offline' : 'error')
    }
  }

  const findPharmacies = async () => {
    if (finding) return
    setFinding(true)
    setErrorMsg(null)
    try {
      const active = items.filter((i) => i.name.trim())
      const resolved = await Promise.all(
        active.map(async (i) => {
          if (i.medicineId) return i
          const backendHits = await searchMedicines(i.name).catch(() => [])
          const hit = backendHits[0] ?? suggestMedicines(i.name)[0] ?? null
          return hit ? { ...i, medicineId: hit.id, name: hit.brand } : i
        }),
      )
      setLocalItems(resolved)
      if (!resolved.some((i) => i.medicineId)) {
        setErrorMsg('None of the prescription medicines matched our catalog yet. Edit the medicine name to match a brand/salt.')
        return
      }
      setItems(resolved)
      if (rx) remember(rx.id, rx.issuedBy)
      onNavigate?.('results')
    } finally {
      setFinding(false)
    }
  }

  return (
    <AppShell
      title={t('rxTitle')}
      onBack={onBack}
      tab={null}
      onNavigate={onNavigate}
      bottomBar={
        status === 'loaded' && (
          <Button className="w-full" disabled={finding || !items.some((i) => i.name.trim())} onClick={findPharmacies}>
            <Search className="size-5" aria-hidden />
            {finding ? t('loading') + '…' : t('findPharmacies')}
          </Button>
        )
      }
    >
      {status === 'input' && (
        <div className="space-y-4 px-4 pb-6 pt-4">
          <p className="text-base leading-relaxed text-muted">{t('rxIntro')}</p>

          <input
            ref={fileRef}
            type="file"
            accept=".pdf,.json,.csv,.tsv,.txt,.html,.xml,.docx,.xlsx,application/pdf,application/json,text/csv,text/plain,image/*"
            className="sr-only"
            aria-label={t('uploadPdf')}
            onChange={(e) => {
              const f = e.target.files?.[0]
              e.target.value = ''
              if (f) load({ file: f, fileName: f.name })
            }}
          />
          <button
            onClick={() => fileRef.current?.click()}
            className="flex min-h-24 w-full flex-col items-center justify-center gap-2 rounded-2xl border-2 border-dashed border-primary/40 bg-primary-soft/60 px-4 py-5 text-primary-strong hover:bg-primary-soft"
          >
            <FileUp className="size-7" aria-hidden />
            <span className="text-base font-semibold">{t('uploadPdf')}</span>
          </button>

          <div className="rounded-2xl bg-surface p-4 ring-1 ring-line/70">
            <button onClick={() => setShowQr((s) => !s)} aria-expanded={showQr} className="flex min-h-11 w-full items-center gap-3 text-left">
              <QrCode className="size-6 text-primary" aria-hidden />
              <span className="text-base font-semibold text-ink">{t('scanQr')}</span>
            </button>
            {showQr && (
              <form
                className="mt-3 flex gap-2"
                onSubmit={(e) => {
                  e.preventDefault()
                  load({ qr: qr || 'scanned-qr' })
                }}
              >
                <label htmlFor="qr" className="sr-only">
                  {t('scanQr')}
                </label>
                <input
                  id="qr"
                  value={qr}
                  onChange={(e) => setQr(e.target.value)}
                  placeholder={t('qrPlaceholder')}
                  className="min-h-12 min-w-0 flex-1 rounded-xl border border-line px-3 text-base focus:border-primary focus:outline-none"
                />
                <Button type="submit" variant="secondary">
                  {t('load')}
                </Button>
              </form>
            )}
          </div>

          <form
            className="rounded-2xl bg-surface p-4 ring-1 ring-line/70"
            onSubmit={(e) => {
              e.preventDefault()
              rxId.trim() && load({ id: rxId })
            }}
          >
            <label htmlFor="rxid" className="text-base font-semibold text-ink">
              {t('enterRxId')}
            </label>
            <div className="mt-2 flex gap-2">
              <input
                id="rxid"
                value={rxId}
                onChange={(e) => setRxId(e.target.value)}
                placeholder={t('rxIdPlaceholder')}
                className="min-h-12 min-w-0 flex-1 rounded-xl border border-line px-3 text-base uppercase focus:border-primary focus:outline-none"
              />
              <Button type="submit" variant="secondary" disabled={!rxId.trim()}>
                {t('load')}
              </Button>
            </div>
          </form>

          <p className="flex gap-2 text-sm leading-relaxed text-muted">
            <Info className="mt-0.5 size-4 shrink-0" aria-hidden />
            {t('privacyNote')}
          </p>
        </div>
      )}

      {status === 'loading' && (
        <div role="status" aria-live="polite" className="space-y-3 px-4 pt-4">
          <p className="text-base font-medium text-muted">{t('reading')}</p>
          {[0, 1, 2].map((i) => (
            <Skeleton key={i} className="h-44 w-full rounded-2xl" />
          ))}
        </div>
      )}

      {(status === 'error' || status === 'offline') && (
        <div className="space-y-2">
          <ErrorState kind={status} onRetry={() => setStatus('input')} />
          {errorMsg && status === 'error' && (
            <p className="mx-4 rounded-xl bg-out-soft px-4 py-3 text-sm text-out">{errorMsg}</p>
          )}
        </div>
      )}

      {status === 'loaded' && (
        <div className="space-y-3 px-4 pb-6 pt-4">
          {rx && (
            <div className="rounded-2xl bg-surface p-4 ring-1 ring-line/70">
              <p className="text-sm text-muted">{rx.id}</p>
              <p className="text-base font-semibold text-ink">{rx.issuedBy}</p>
              <p className="text-sm text-muted">
                {rx.clinic} · {rx.issuedOn}
              </p>
            </div>
          )}
          {errorMsg && status === 'loaded' && (
            <p className="rounded-xl bg-out-soft px-4 py-3 text-sm text-out">{errorMsg}</p>
          )}
          <p role="note" className="flex gap-2 rounded-2xl bg-low-soft p-3 text-base font-medium text-low">
            <AlertCircle className="mt-0.5 size-5 shrink-0" aria-hidden />
            {t('checkMatches')}
          </p>
          {items.length === 0 && <p className="py-6 text-center text-base text-muted">{t('noItems')}</p>}
          {items.map((item, idx) => (
            <MedicineCard
              key={item.id}
              item={item}
              onChange={(next) => setLocalItems((list) => list.map((x, i) => (i === idx ? next : x)))}
              onRemove={() => setLocalItems((list) => list.filter((_, i) => i !== idx))}
            />
          ))}
          <Button
            variant="secondary"
            className="w-full"
            onClick={() =>
              setLocalItems((list) => [
                ...list,
                { id: `new-${Date.now()}`, medicineId: null, name: '', strength: '', form: 'Tablet', quantity: '', duration: '' },
              ])
            }
          >
            <Plus className="size-5" aria-hidden />
            {t('addMedicine')}
          </Button>
        </div>
      )}
    </AppShell>
  )
}

export const args = {
  state: 'input',
}

export const argTypes = {
  state: { control: 'select', options: ['input', 'loading', 'loaded', 'error', 'offline'] },
}
