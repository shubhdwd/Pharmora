import React, { useEffect, useState } from 'react'
import { Loader2, ScanLine } from 'lucide-react'

import { Button, Field, Modal, inputCls } from '../../shared/pharmacy/components/ui'
import { MEDICINES, addStock, scanBarcode } from '../../shared/pharmacy/services/api'
import { usePharmacyStore } from '../../shared/pharmacy/store'

/** "Add stock manually" form; in scan mode it first simulates reading a barcode and pre-fills the form. */
export function AddStockModal({ mode, onClose }: { mode: null | 'manual' | 'scan'; onClose: () => void }) {
  const { bump, notify } = usePharmacyStore()
  const [medicineId, setMedicineId] = useState(MEDICINES[0].id)
  const [batchNo, setBatchNo] = useState('')
  const [quantity, setQuantity] = useState('')
  const [expiry, setExpiry] = useState('')
  const [scanning, setScanning] = useState(false)
  const [scanned, setScanned] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    if (!mode) return
    setBatchNo('')
    setQuantity('')
    setExpiry('')
    setScanned(null)
    if (mode === 'scan') {
      setScanning(true)
      scanBarcode().then((r) => {
        setScanning(false)
        setScanned(r.code)
        setMedicineId(r.medicine.id)
        setBatchNo(r.batchNo)
      })
    }
  }, [mode])

  const valid = batchNo.trim() && Number(quantity) > 0 && expiry
  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!valid) return
    setBusy(true)
    await addStock({ medicineId, batchNo: batchNo.trim().toUpperCase(), quantity: Number(quantity), expiry })
    setBusy(false)
    bump()
    notify(`Added ${quantity} units of ${MEDICINES.find((m) => m.id === medicineId)!.brand}`)
    onClose()
  }

  return (
    <Modal
      open={!!mode}
      onClose={onClose}
      title={mode === 'scan' ? 'Scan barcode' : 'Add stock manually'}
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
          <p className="text-sm text-muted">Point the camera at the pack's barcode…</p>
        </div>
      ) : (
        <form id="add-stock" onSubmit={submit} className="space-y-4">
          {scanned && <p className="rounded-xl bg-success-tint px-3 py-2 text-sm text-success">Read barcode {scanned}. Check the details, then add.</p>}
          <Field label="Medicine" htmlFor="as-med">
            <select id="as-med" value={medicineId} onChange={(e) => setMedicineId(e.target.value)} className={inputCls}>
              {MEDICINES.map((m) => (
                <option key={m.id} value={m.id}>
                  {m.brand} {m.strength} — {m.salt}
                </option>
              ))}
            </select>
          </Field>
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
        </form>
      )}
    </Modal>
  )
}
