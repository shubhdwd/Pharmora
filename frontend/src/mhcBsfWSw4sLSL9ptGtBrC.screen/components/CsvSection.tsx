import React, { useRef, useState } from 'react'
import { CheckCircle2, Download, FileSpreadsheet, Loader2, Upload, X } from 'lucide-react'

import { Button, Chip, cn, fmtDate } from '../../shared/pharmacy/components/ui'
import { MEDICINES, importCsvStock } from '../../shared/pharmacy/services/api'
import { usePharmacyStore } from '../../shared/pharmacy/store'
import type { InventoryRow, Medicine, StockBatch } from '../../shared/pharmacy/types'

interface ParsedCsvRow {
  line: number
  rawMedicine: string
  matched: Medicine | null
  batchNo: string
  quantity: number
  expiry: string
  reason: string | null
}

const SAMPLE_CSV = `brand,batchNo,quantity,expiry
Dolo 650,DL901,40,2027-06-30
Glycomet 500,GL412,30,2027-09-15
Telma 40,TM205,25,2027-08-20
Azithral 500,AZ318,20,2027-07-10`

function escapeCsv(val: unknown): string {
  const s = val == null ? '' : String(val)
  return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s
}

function parseCsvLine(line: string): string[] {
  const cells: string[] = []
  let cur = ''
  let inQuotes = false
  for (let i = 0; i < line.length; i++) {
    const ch = line[i]
    if (inQuotes) {
      if (ch === '"' && line[i + 1] === '"') {
        cur += '"'
        i++
      } else if (ch === '"') {
        inQuotes = false
      } else {
        cur += ch
      }
    } else if (ch === '"') {
      inQuotes = true
    } else if (ch === ',') {
      cells.push(cur.trim())
      cur = ''
    } else {
      cur += ch
    }
  }
  cells.push(cur.trim())
  return cells
}

function matchMedicine(raw: string): Medicine | null {
  const needle = raw.trim().toLowerCase()
  if (!needle) return null
  return (
    MEDICINES.find((m) => m.brand.toLowerCase() === needle) ??
    MEDICINES.find((m) => `${m.brand} ${m.strength}`.toLowerCase() === needle) ??
    MEDICINES.find((m) => m.brand.toLowerCase().includes(needle) || m.salt.toLowerCase() === needle) ??
    null
  )
}

function normalizeDate(raw: string): string {
  const t = raw.trim()
  if (/^\d{4}-\d{2}-\d{2}$/.test(t)) return t
  const d = new Date(t)
  if (!Number.isNaN(d.getTime())) return d.toISOString().slice(0, 10)
  return ''
}

function parseCsvText(text: string): ParsedCsvRow[] {
  const lines = text
    .split(/\r?\n/)
    .map((l) => l.trim())
    .filter(Boolean)
  if (lines.length === 0) return []

  const firstCells = parseCsvLine(lines[0]).map((c) => c.toLowerCase().replace(/[^a-z0-9]/g, ''))
  const hasHeader = firstCells.some((c) => ['brand', 'medicine', 'name', 'item', 'qty', 'quantity', 'batch', 'batchno', 'expiry', 'exp'].includes(c))

  const idxOf = (aliases: string[], fallback: number) => {
    if (!hasHeader) return fallback
    const found = firstCells.findIndex((c) => aliases.includes(c))
    return found >= 0 ? found : fallback
  }

  const colMed = idxOf(['brand', 'medicine', 'medicinename', 'name', 'item'], 0)
  const colBatch = idxOf(['batchno', 'batch', 'batchnumber', 'lot'], 1)
  const colQty = idxOf(['quantity', 'qty', 'stock', 'units'], 2)
  const colExp = idxOf(['expiry', 'expirydate', 'exp', 'expdate'], 3)

  const start = hasHeader ? 1 : 0
  return lines.slice(start).map((raw, i) => {
    const cells = parseCsvLine(raw)
    const rawMedicine = cells[colMed] ?? ''
    const matched = matchMedicine(rawMedicine)
    const batchNo = (cells[colBatch] ?? '').toUpperCase() || `CS${100 + i}`
    const quantity = Number(cells[colQty])
    const expiry = normalizeDate(cells[colExp] ?? '')

    let reason: string | null = null
    if (!matched) reason = 'Medicine not in catalog'
    else if (!Number.isFinite(quantity) || quantity <= 0) reason = 'Invalid quantity'
    else if (!expiry) reason = 'Invalid expiry date'

    return { line: i + start + 1, rawMedicine, matched, batchNo, quantity, expiry, reason }
  })
}

function downloadCsv(filename: string, content: string) {
  const blob = new Blob([content], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}

/** CSV session bar inside Inventory: upload/validate/import batches & export current stock. */
export function CsvSection({ rows }: { rows: InventoryRow[] }) {
  const { bump, notify } = usePharmacyStore()
  const inputRef = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)
  const [fileName, setFileName] = useState<string | null>(null)
  const [parsed, setParsed] = useState<ParsedCsvRow[] | null>(null)
  const [busy, setBusy] = useState(false)
  const [lastSession, setLastSession] = useState<{ fileName: string; count: number; at: string } | null>(null)

  const loadCsvContent = (name: string, text: string) => {
    const items = parseCsvText(text)
    if (items.length === 0) {
      notify('CSV file appears empty — expected brand, batchNo, quantity, expiry columns.', 'danger')
      return
    }
    setFileName(name)
    setParsed(items)
  }

  const onFilePick = async (file: File | undefined) => {
    if (!file) return
    const text = await file.text()
    loadCsvContent(file.name, text)
    if (inputRef.current) inputRef.current.value = ''
  }

  const readyBatches: Omit<StockBatch, 'id'>[] = (parsed ?? [])
    .filter((r) => !r.reason && r.matched)
    .map((r) => ({
      medicineId: r.matched!.id,
      batchNo: r.batchNo,
      quantity: Math.round(r.quantity),
      expiry: r.expiry,
    }))

  const invalidCount = (parsed ?? []).filter((r) => !!r.reason).length

  const handleImport = async () => {
    if (readyBatches.length === 0) return
    setBusy(true)
    await importCsvStock(readyBatches)
    setBusy(false)
    bump()
    notify(`Imported ${readyBatches.length} batches from ${fileName ?? 'CSV'}`)
    setLastSession({ fileName: fileName ?? 'inventory.csv', count: readyBatches.length, at: new Date().toISOString() })
    setFileName(null)
    setParsed(null)
  }

  const handleExport = () => {
    const headers = ['Brand', 'Salt', 'Strength', 'Form', 'Category', 'Qty', 'Batches', 'Nearest Expiry', 'Days of Cover', 'Status', '30-day Sales', 'Mover']
    const body = rows.map((r) =>
      [
        r.medicine.brand,
        r.medicine.salt,
        r.medicine.strength,
        r.medicine.form,
        r.medicine.category,
        r.totalQty,
        r.batches.length,
        r.nearestExpiry ?? '',
        r.daysOfCover == null ? '' : Math.round(r.daysOfCover),
        r.status,
        r.sales30,
        r.mover,
      ]
        .map(escapeCsv)
        .join(','),
    )
    downloadCsv('pharmora-inventory.csv', [headers.join(','), ...body].join('\n'))
    notify(`Exported ${rows.length} medicines to CSV`)
  }

  return (
    <section aria-label="CSV stock session" className="mt-6 rounded-2xl border border-border bg-surface p-5 shadow-xs">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="flex items-start gap-3">
          <span className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-primary-tint text-primary">
            <FileSpreadsheet className="size-5" aria-hidden />
          </span>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-base font-semibold text-text">CSV session</h2>
              {lastSession && (
                <Chip tone="success" icon={CheckCircle2}>
                  Last import: {lastSession.fileName} · {lastSession.count} batches
                </Chip>
              )}
            </div>
            <p className="mt-0.5 text-sm text-muted">
              Import billing stock batches from CSV (<code className="font-mono text-xs text-text">brand, batchNo, quantity, expiry</code>) or export the current inventory table.
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button size="sm" icon={Download} onClick={handleExport} disabled={rows.length === 0}>
            Export CSV
          </Button>
          <Button size="sm" variant="primary" icon={Upload} onClick={() => inputRef.current?.click()}>
            Upload CSV
          </Button>
          <input
            ref={inputRef}
            type="file"
            accept=".csv,text/csv"
            className="hidden"
            onChange={(e) => onFilePick(e.target.files?.[0])}
          />
        </div>
      </div>

      {!parsed ? (
        <div
          onDragOver={(e) => {
            e.preventDefault()
            setDragging(true)
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault()
            setDragging(false)
            onFilePick(e.dataTransfer.files?.[0])
          }}
          className={cn(
            'mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-dashed px-4 py-3 text-sm transition-colors',
            dragging ? 'border-primary bg-primary-tint/50' : 'border-border bg-bg/70',
          )}
        >
          <span className="text-muted">
            Drop a <code className="font-mono text-xs text-text">.csv</code> stock sheet here or click{' '}
            <button type="button" onClick={() => inputRef.current?.click()} className="font-medium text-primary hover:underline">
              browse files
            </button>
            .
          </span>
          <button
            type="button"
            onClick={() => loadCsvContent('sample-stock.csv', SAMPLE_CSV)}
            className="text-xs font-semibold text-primary hover:underline"
          >
            Load sample CSV
          </button>
        </div>
      ) : (
        <div className="mt-4 overflow-hidden rounded-xl border border-border">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border bg-bg px-4 py-2.5">
            <div className="flex flex-wrap items-center gap-2 text-sm">
              <span className="font-medium text-text">{fileName}</span>
              <Chip tone="success">{readyBatches.length} ready</Chip>
              {invalidCount > 0 && <Chip tone="warning">{invalidCount} skipped</Chip>}
            </div>
            <div className="flex items-center gap-2">
              <Button size="sm" icon={X} onClick={() => { setParsed(null); setFileName(null) }} disabled={busy}>
                Clear
              </Button>
              <Button size="sm" variant="primary" onClick={handleImport} disabled={readyBatches.length === 0 || busy}>
                {busy && <Loader2 className="size-3.5 animate-spin" aria-hidden />}
                Import {readyBatches.length} batches
              </Button>
            </div>
          </div>

          <div className="max-h-56 overflow-x-auto overflow-y-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-border bg-surface text-muted">
                <tr>
                  <th className="px-3 py-2 font-medium">CSV Medicine</th>
                  <th className="px-3 py-2 font-medium">Matched Item</th>
                  <th className="px-3 py-2 font-medium">Batch</th>
                  <th className="px-3 py-2 text-right font-medium">Qty</th>
                  <th className="px-3 py-2 font-medium">Expiry</th>
                  <th className="px-3 py-2 font-medium">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border bg-surface">
                {parsed.map((r) => (
                  <tr key={`${r.line}-${r.rawMedicine}`}>
                    <td className="px-3 py-2 font-medium text-text">{r.rawMedicine || '—'}</td>
                    <td className="px-3 py-2 text-muted">{r.matched ? `${r.matched.brand} (${r.matched.strength})` : '—'}</td>
                    <td className="px-3 py-2 tabular">{r.batchNo}</td>
                    <td className="px-3 py-2 text-right tabular">{Number.isFinite(r.quantity) ? r.quantity : '—'}</td>
                    <td className="px-3 py-2 tabular">{r.expiry ? fmtDate(r.expiry) : '—'}</td>
                    <td className="px-3 py-2">
                      {r.reason ? <Chip tone="warning">{r.reason}</Chip> : <Chip tone="success">Ready</Chip>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </section>
  )
}
