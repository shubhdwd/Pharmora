import React, { useEffect, useMemo, useState } from 'react'
import { Loader2, ScanLine, Search } from 'lucide-react'

import { Button, Field, Modal, cn, inputCls } from '../../shared/pharmacy/components/ui'
import { CATEGORIES } from '../../shared/pharmacy/mock/medicines'
import { MEDICINES, addStock, createMedicineAndAddStock, scanBarcode } from '../../shared/pharmacy/services/api'
import { usePharmacyStore } from '../../shared/pharmacy/store'
import type { Category, Medicine } from '../../shared/pharmacy/types'

const FORMS: Medicine['form'][] = [
  'Tablet',
  'Capsule',
  'Syrup',
  'Injection',
  'Inhaler',
  'Insulin pen',
  'Respule',
  'Cream',
  'Gel',
  'Drops',
  'Powder',
  'Sachet',
]

/** "Add stock manually" form with Existing-medicine search + New-medicine creation; in scan mode simulates barcode scan. */
export function AddStockModal({
  mode,
  onClose,
  onAdded,
}: {
  mode: null | 'manual' | 'scan'
  onClose: () => void
  onAdded?: (medicineId: string, brand: string) => void
}) {
  const { bump, notify } = usePharmacyStore()
  const [medTab, setMedTab] = useState<'existing' | 'new'>('existing')
  const [filterText, setFilterText] = useState('')
  const [medicineId, setMedicineId] = useState(MEDICINES[0]?.id ?? 'm01')

  // New-medicine fields
  const [brand, setBrand] = useState('')
  const [salt, setSalt] = useState('')
  const [strength, setStrength] = useState('')
  const [formType, setFormType] = useState<Medicine['form']>('Tablet')
  const [category, setCategory] = useState<Category>('Fever & pain')
  const [manufacturer, setManufacturer] = useState('')
  const [critical, setCritical] = useState(false)

  // Batch fields
  const [batchNo, setBatchNo] = useState('')
  const [quantity, setQuantity] = useState('')
  const [expiry, setExpiry] = useState('')
  const [scanning, setScanning] = useState(false)
  const [scanned, setScanned] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!mode) return
    setMedTab('existing')
    setFilterText('')
    setBrand('')
    setSalt('')
    setStrength('')
    setFormType('Tablet')
    setCategory('Fever & pain')
    setManufacturer('')
    setCritical(false)
    setBatchNo('')
    setQuantity('')
    setExpiry('')
    setScanned(null)
    setError('')
    if (mode === 'scan') {
      setScanning(true)
      scanBarcode()
        .then((r) => {
          setScanning(false)
          setScanned(r.code)
          setMedicineId(r.medicine.id)
          setBatchNo(r.batchNo)
        })
        .catch(() => setScanning(false))
    }
  }, [mode])

  const filteredMeds = useMemo(() => {
    const q = filterText.trim().toLowerCase()
    if (!q) return MEDICINES
    return MEDICINES.filter(
      (m) =>
        m.brand.toLowerCase().includes(q) ||
        m.salt.toLowerCase().includes(q) ||
        m.strength.toLowerCase().includes(q),
    )
  }, [filterText])

  useEffect(() => {
    if (filteredMeds.length > 0 && !filteredMeds.some((m) => m.id === medicineId)) {
      setMedicineId(filteredMeds[0].id)
    }
  }, [filteredMeds, medicineId])

  const batchValid = batchNo.trim().length > 0 && Number(quantity) > 0 && Boolean(expiry)
  const newMedValid = brand.trim().length >= 2 && salt.trim().length >= 2 && strength.trim().length >= 1
  const valid = batchValid && (medTab === 'existing' ? Boolean(medicineId) : newMedValid)

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!valid) return
    setError('')
    setBusy(true)
    try {
      const cleanBatch = batchNo.trim().toUpperCase()
      const qtyNum = Number(quantity)
      if (medTab === 'new') {
        const res = await createMedicineAndAddStock({
          brand,
          salt,
          strength,
          form: formType,
          category,
          manufacturer,
          critical,
          batchNo: cleanBatch,
          quantity: qtyNum,
          expiry,
        })
        setBusy(false)
        bump()
        notify(`Added ${qtyNum} units of new medicine ${res.medicine.brand}`)
        onAdded?.(res.medicine.id, res.medicine.brand)
        onClose()
      } else {
        await addStock({ medicineId, batchNo: cleanBatch, quantity: qtyNum, expiry })
        const medBrand = MEDICINES.find((m) => m.id === medicineId)?.brand ?? 'medicine'
        setBusy(false)
        bump()
        notify(`Added ${qtyNum} units of ${medBrand} (batch ${cleanBatch})`)
        onAdded?.(medicineId, medBrand)
        onClose()
      }
    } catch (err) {
      setBusy(false)
      setError(err instanceof Error ? err.message : 'Could not save stock batch.')
    }
  }

  return (
    <Modal
      open={!!mode}
      onClose={onClose}
      title={mode === 'scan' ? 'Scan barcode' : 'Add stock'}
      footer={
        <>
          <Button onClick={onClose}>Cancel</Button>
          <Button variant="primary" type="submit" form="add-stock" disabled={!valid || busy || scanning}>
            {busy && <Loader2 className="size-4 animate-spin" aria-hidden />} Add stock
          </Button>
        </>
      }
    >
      {scanning ? (
        <div className="flex flex-col items-center gap-3 py-8 text-center" role="status">
          <div className="relative flex h-28 w-48 items-center justify-center overflow-hidden rounded-xl border-2 border-dashed border-primary/50 bg-bg">
            <ScanLine className="size-10 text-primary" aria-hidden />
            <span className="absolute inset-x-3 top-1/2 h-0.5 animate-pulse bg-danger" aria-hidden />
          </div>
          <p className="text-sm text-muted">Point the camera at the pack&apos;s barcode…</p>
        </div>
      ) : (
        <form id="add-stock" onSubmit={submit} className="space-y-4">
          {scanned && (
            <p className="rounded-xl bg-success-tint px-3 py-2 text-sm text-success">
              Read barcode {scanned}. Check the details, then add.
            </p>
          )}

          {mode === 'manual' && (
            <div className="inline-flex w-full gap-1 rounded-xl border border-border bg-bg p-1" role="tablist">
              <button
                type="button"
                role="tab"
                aria-selected={medTab === 'existing'}
                onClick={() => setMedTab('existing')}
                className={cn(
                  'h-9 flex-1 rounded-lg text-sm font-medium transition-colors',
                  medTab === 'existing' ? 'bg-surface text-text shadow-xs' : 'text-muted hover:text-text',
                )}
              >
                Existing medicine
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={medTab === 'new'}
                onClick={() => setMedTab('new')}
                className={cn(
                  'h-9 flex-1 rounded-lg text-sm font-medium transition-colors',
                  medTab === 'new' ? 'bg-surface text-text shadow-xs' : 'text-muted hover:text-text',
                )}
              >
                + New medicine
              </button>
            </div>
          )}

          {medTab === 'existing' ? (
            <div className="space-y-2">
              {mode === 'manual' && (
                <div className="relative">
                  <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" aria-hidden />
                  <input
                    type="search"
                    value={filterText}
                    onChange={(e) => setFilterText(e.target.value)}
                    placeholder="Filter medicine by brand or salt…"
                    aria-label="Filter medicine list"
                    className={inputCls + ' pl-9'}
                  />
                </div>
              )}
              <Field label="Medicine" htmlFor="as-med">
                <select id="as-med" value={medicineId} onChange={(e) => setMedicineId(e.target.value)} className={inputCls}>
                  {filteredMeds.length === 0 ? (
                    <option value="">No matching medicine — switch to "+ New medicine"</option>
                  ) : (
                    filteredMeds.map((m) => (
                      <option key={m.id} value={m.id}>
                        {m.brand} {m.strength} — {m.salt}
                      </option>
                    ))
                  )}
                </select>
              </Field>
            </div>
          ) : (
            <div className="space-y-3 rounded-xl border border-border bg-bg/50 p-3">
              <div className="grid grid-cols-2 gap-3">
                <Field label="Brand name" htmlFor="as-new-brand">
                  <input
                    id="as-new-brand"
                    value={brand}
                    onChange={(e) => setBrand(e.target.value)}
                    placeholder="Dolo 1000"
                    className={inputCls}
                  />
                </Field>
                <Field label="Salt composition" htmlFor="as-new-salt">
                  <input
                    id="as-new-salt"
                    value={salt}
                    onChange={(e) => setSalt(e.target.value)}
                    placeholder="Paracetamol"
                    className={inputCls}
                  />
                </Field>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <Field label="Strength" htmlFor="as-new-str">
                  <input
                    id="as-new-str"
                    value={strength}
                    onChange={(e) => setStrength(e.target.value)}
                    placeholder="1000 mg"
                    className={inputCls}
                  />
                </Field>
                <Field label="Form" htmlFor="as-new-form">
                  <select
                    id="as-new-form"
                    value={formType}
                    onChange={(e) => setFormType(e.target.value as Medicine['form'])}
                    className={inputCls}
                  >
                    {FORMS.map((f) => (
                      <option key={f} value={f}>{f}</option>
                    ))}
                  </select>
                </Field>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <Field label="Category" htmlFor="as-new-cat">
                  <select
                    id="as-new-cat"
                    value={category}
                    onChange={(e) => setCategory(e.target.value as Category)}
                    className={inputCls}
                  >
                    {CATEGORIES.map((c) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>
                </Field>
                <Field label="Manufacturer (optional)" htmlFor="as-new-mfr">
                  <input
                    id="as-new-mfr"
                    value={manufacturer}
                    onChange={(e) => setManufacturer(e.target.value)}
                    placeholder="Micro Labs"
                    className={inputCls}
                  />
                </Field>
              </div>
              <label className="inline-flex cursor-pointer items-center gap-2 text-sm text-text">
                <input
                  type="checkbox"
                  checked={critical}
                  onChange={(e) => setCritical(e.target.checked)}
                  className="size-4 accent-[#0F766E]"
                />
                Critical / life-saving medicine
              </label>
            </div>
          )}

          <div className="grid grid-cols-2 gap-3">
            <Field label="Batch number" htmlFor="as-batch">
              <input id="as-batch" value={batchNo} onChange={(e) => setBatchNo(e.target.value)} placeholder="AB1234" className={inputCls} />
            </Field>
            <Field label="Quantity" htmlFor="as-qty">
              <input id="as-qty" type="number" min={1} value={quantity} onChange={(e) => setQuantity(e.target.value)} placeholder="20" className={inputCls} />
            </Field>
          </div>
          <Field label="Expiry date" htmlFor="as-exp">
            <input id="as-exp" type="date" value={expiry} onChange={(e) => setExpiry(e.target.value)} className={inputCls} />
          </Field>

          {error && <p role="alert" className="text-sm font-medium text-danger">{error}</p>}
        </form>
      )}
    </Modal>
  )
}
