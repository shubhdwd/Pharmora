import React, { useEffect, useMemo, useState } from 'react'
import { ArrowDown, ArrowUp, BarChart3, ChevronLeft, ChevronRight, Columns3, Package, Plus, ScanLine, Search, ShoppingCart, SlidersHorizontal } from 'lucide-react'

import { Shell } from '../shared/pharmacy/components/Shell'
import { Button, Card, Chip, ErrorState, EmptyState, MoverChip, PageHeader, SkeletonRows, StatusChip, cn, fmtDate, fmtNum, inputCls } from '../shared/pharmacy/components/ui'
import type { Navigate } from '../shared/pharmacy/nav'
import { CATEGORIES } from '../shared/pharmacy/mock/medicines'
import { daysUntil } from '../shared/pharmacy/services/inventory'
import { getInventory, reorderSync } from '../shared/pharmacy/services/api'
import { usePharmacyStore } from '../shared/pharmacy/store'
import type { InventoryRow, StockStatus } from '../shared/pharmacy/types'
import { useAsync } from '../shared/pharmacy/useAsync'
import { MedicineDrawer } from './components/MedicineDrawer'
import { AddStockModal } from './components/AddStockModal'
import { CsvSection } from './components/CsvSection'
import { ForecastPanel } from './components/ForecastPanel'
import { ReorderPanel } from './components/ReorderPanel'

type Props = Partial<typeof args> & { onNavigate?: Navigate; medicineId?: string; initialTab?: 'stock' | 'forecast' | 'reorder'; initialHorizon?: 7 | 30 }

export default function Inventory(props: Props) {
  const { state, statusFilter, criticalOnly, openMedicineId, onNavigate, medicineId, initialTab, initialHorizon } = { ...args, ...props }
  const { state: load, data, reload } = useAsync(getInventory, [], state === 'default' ? null : state)
  const version = usePharmacyStore((s) => s.version)
  const pendingReorder = useMemo(() => reorderSync().filter((r) => !r.ordered).length, [version])

  const [tab, setTab] = useState<'stock' | 'forecast' | 'reorder'>(initialTab ?? 'stock')
  useEffect(() => {
    if (initialTab) setTab(initialTab)
  }, [initialTab])
  const [q, setQ] = useState('')
  const [status, setStatus] = useState<'all' | StockStatus>(statusFilter as 'all' | StockStatus)
  const [expiry, setExpiry] = useState<'all' | '30' | '90' | '180'>('all')
  const [category, setCategory] = useState('all')
  const [critical, setCritical] = useState(criticalOnly)
  const [sort, setSort] = useState<{ key: SortKey; dir: 1 | -1 }>({ key: 'cover', dir: 1 })
  const [page, setPage] = useState(0)
  const [cols, setCols] = useState<Record<ColKey, boolean>>({ strength: true, form: true, qty: true, batches: true, expiry: true, cover: true, sales: true, mover: true })
  const [colMenu, setColMenu] = useState(false)
  const [showFilters, setShowFilters] = useState(false)
  const [open, setOpen] = useState<string | null>(medicineId ?? (openMedicineId || null))
  const [adding, setAdding] = useState<null | 'manual' | 'scan'>(null)

  useEffect(() => {
    if (medicineId) setOpen(medicineId)
  }, [medicineId])

  const rows = useMemo(() => {
    if (!data) return []
    const s = q.trim().toLowerCase()
    return data
      .filter((r) => !s || r.medicine.brand.toLowerCase().includes(s) || r.medicine.salt.toLowerCase().includes(s))
      .filter((r) => status === 'all' || r.status === status)
      .filter((r) => category === 'all' || r.medicine.category === category)
      .filter((r) => !critical || r.medicine.critical)
      .filter((r) => expiry === 'all' || (r.nearestExpiry != null && daysUntil(r.nearestExpiry) <= Number(expiry)))
      .sort((a, b) => sort.dir * compare(a, b, sort.key))
  }, [data, q, status, category, critical, expiry, sort])

  useEffect(() => setPage(0), [q, status, category, critical, expiry])
  const pages = Math.max(1, Math.ceil(rows.length / PAGE))
  const visible = rows.slice(page * PAGE, page * PAGE + PAGE)
  const filterCount = [status !== 'all', expiry !== 'all', category !== 'all', critical].filter(Boolean).length

  const header = (key: SortKey, label: string, align: 'left' | 'right' = 'left') => (
    <th scope="col" className={cn('whitespace-nowrap px-4 py-3 font-medium', align === 'right' && 'text-right')} aria-sort={sort.key === key ? (sort.dir === 1 ? 'ascending' : 'descending') : 'none'}>
      <button type="button" onClick={() => setSort((s) => ({ key, dir: s.key === key ? ((-s.dir) as 1 | -1) : 1 }))} className={cn('inline-flex items-center gap-1 hover:text-text', align === 'right' && 'flex-row-reverse')}>
        {label}
        {sort.key === key && (sort.dir === 1 ? <ArrowUp className="size-3.5" aria-hidden /> : <ArrowDown className="size-3.5" aria-hidden />)}
      </button>
    </th>
  )

  return (
    <Shell active="inventory" onNavigate={onNavigate}>
      <PageHeader
        title="Inventory"
        helper="Manage stock batches, CSV imports, demand forecasts, and supplier reorders."
        actions={
          <>
            <Button icon={ScanLine} onClick={() => setAdding('scan')}>Scan barcode</Button>
            <Button variant="primary" icon={Plus} onClick={() => setAdding('manual')}>Add stock</Button>
          </>
        }
      />

      <div className="mt-5 inline-flex flex-wrap gap-1 rounded-xl border border-border bg-surface p-1" role="tablist" aria-label="Inventory sections">
        <button
          type="button"
          role="tab"
          aria-selected={tab === 'stock'}
          onClick={() => setTab('stock')}
          className={cn(
            'inline-flex h-9 items-center gap-2 rounded-lg px-4 text-sm font-medium transition-colors',
            tab === 'stock' ? 'bg-primary text-white' : 'text-muted hover:text-text',
          )}
        >
          <Package className="size-4" aria-hidden />
          All stock{data ? ` (${data.length})` : ''}
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === 'forecast'}
          onClick={() => setTab('forecast')}
          className={cn(
            'inline-flex h-9 items-center gap-2 rounded-lg px-4 text-sm font-medium transition-colors',
            tab === 'forecast' ? 'bg-primary text-white' : 'text-muted hover:text-text',
          )}
        >
          <BarChart3 className="size-4" aria-hidden />
          Forecast
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === 'reorder'}
          onClick={() => setTab('reorder')}
          className={cn(
            'inline-flex h-9 items-center gap-2 rounded-lg px-4 text-sm font-medium transition-colors',
            tab === 'reorder' ? 'bg-primary text-white' : 'text-muted hover:text-text',
          )}
        >
          <ShoppingCart className="size-4" aria-hidden />
          Reorder list
          {pendingReorder > 0 && (
            <span className={cn('rounded-full px-1.5 py-0.5 text-xs font-semibold tabular', tab === 'reorder' ? 'bg-white/20 text-white' : 'bg-primary-tint text-primary-dark')}>
              {pendingReorder}
            </span>
          )}
        </button>
      </div>

      {tab === 'forecast' ? (
        <ForecastPanel forcedState={state} initialHorizon={initialHorizon} />
      ) : tab === 'reorder' ? (
        <ReorderPanel forcedState={state} onOpenMedicine={setOpen} />
      ) : (
        <>
          <CsvSection rows={rows} />

          <Card className="mt-6">
        {/* Toolbar */}
        <div className="flex flex-wrap items-center gap-2 border-b border-border p-4">
          <div className="relative min-w-0 flex-1 basis-56">
            <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" aria-hidden />
            <input type="search" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search brand or salt" aria-label="Search inventory" className={inputCls + ' pl-9'} />
          </div>
          <div className="hidden flex-wrap items-center gap-2 lg:flex">
            <Filters {...{ status, setStatus, expiry, setExpiry, category, setCategory, critical, setCritical }} />
          </div>
          <Button className="lg:hidden" icon={SlidersHorizontal} onClick={() => setShowFilters((v) => !v)} aria-expanded={showFilters}>
            Filters{filterCount ? ` (${filterCount})` : ''}
          </Button>
          <div className="relative">
            <Button icon={Columns3} onClick={() => setColMenu((v) => !v)} aria-expanded={colMenu} aria-label="Choose columns">
              <span className="hidden sm:inline">Columns</span>
            </Button>
            {colMenu && (
              <div className="absolute right-0 top-12 z-10 w-52 rounded-xl border border-border bg-surface p-2 shadow-lg">
                {(Object.keys(COL_LABEL) as ColKey[]).map((k) => (
                  <label key={k} className="flex cursor-pointer items-center gap-2 rounded-lg px-2 py-1.5 text-sm hover:bg-bg">
                    <input type="checkbox" checked={cols[k]} onChange={() => setCols((c) => ({ ...c, [k]: !c[k] }))} className="size-4 accent-[#0F766E]" />
                    {COL_LABEL[k]}
                  </label>
                ))}
              </div>
            )}
          </div>
          {showFilters && (
            <div className="flex w-full flex-wrap gap-2 lg:hidden">
              <Filters {...{ status, setStatus, expiry, setExpiry, category, setCategory, critical, setCritical }} />
            </div>
          )}
        </div>

        {load === 'error' ? (
          <ErrorState onRetry={reload} />
        ) : load === 'loading' || !data ? (
          <SkeletonRows rows={8} />
        ) : rows.length === 0 ? (
          <EmptyState icon={Search} title="No medicines match" body="Try a different name, or clear the filters." />
        ) : (
          <>
            {/* Table, md and up */}
            <div className="hidden overflow-x-auto md:block">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-border bg-bg text-muted">
                  <tr>
                    {header('name', 'Medicine')}
                    {cols.strength && <th scope="col" className="px-4 py-3 font-medium">Strength</th>}
                    {cols.form && <th scope="col" className="px-4 py-3 font-medium">Form</th>}
                    {cols.qty && header('qty', 'Qty', 'right')}
                    {cols.batches && <th scope="col" className="px-4 py-3 text-right font-medium">Batches</th>}
                    {cols.expiry && header('expiry', 'Nearest expiry')}
                    {cols.cover && header('cover', 'Days of cover', 'right')}
                    <th scope="col" className="px-4 py-3 font-medium">Status</th>
                    {cols.sales && header('sales', '30-day sales', 'right')}
                    {cols.mover && <th scope="col" className="px-4 py-3 font-medium">Mover</th>}
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {visible.map((r) => (
                    <tr key={r.medicine.id} tabIndex={0} onClick={() => setOpen(r.medicine.id)} onKeyDown={(e) => e.key === 'Enter' && setOpen(r.medicine.id)} className="cursor-pointer hover:bg-bg focus-visible:bg-bg">
                      <td className="px-4 py-3">
                        <p className="font-medium text-text">
                          {r.medicine.brand}
                          {r.medicine.critical && <Chip tone="danger" className="ml-2 align-middle">Critical</Chip>}
                        </p>
                        <p className="text-muted">{r.medicine.salt}</p>
                      </td>
                      {cols.strength && <td className="whitespace-nowrap px-4 py-3">{r.medicine.strength}</td>}
                      {cols.form && <td className="whitespace-nowrap px-4 py-3">{r.medicine.form}</td>}
                      {cols.qty && <td className="px-4 py-3 text-right tabular">{fmtNum(r.totalQty)}</td>}
                      {cols.batches && <td className="px-4 py-3 text-right tabular">{r.batches.length}</td>}
                      {cols.expiry && <td className="whitespace-nowrap px-4 py-3"><ExpiryCell iso={r.nearestExpiry} /></td>}
                      {cols.cover && <td className="px-4 py-3 text-right tabular">{r.daysOfCover == null ? '—' : `${Math.round(r.daysOfCover)} d`}</td>}
                      <td className="px-4 py-3"><StatusChip status={r.status} /></td>
                      {cols.sales && <td className="px-4 py-3 text-right tabular">{fmtNum(r.sales30)}</td>}
                      {cols.mover && <td className="px-4 py-3"><MoverChip mover={r.mover} /></td>}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* List, phone */}
            <ul className="divide-y divide-border md:hidden">
              {visible.map((r) => (
                <li key={r.medicine.id}>
                  <button type="button" onClick={() => setOpen(r.medicine.id)} className="flex w-full items-start gap-3 px-4 py-3 text-left">
                    <div className="min-w-0 flex-1">
                      <p className="truncate text-[15px] font-medium">{r.medicine.brand} <span className="font-normal text-muted">{r.medicine.strength}</span></p>
                      <p className="truncate text-sm text-muted">{r.medicine.salt}</p>
                      <p className="mt-1 text-sm text-muted tabular">{fmtNum(r.totalQty)} units · {r.daysOfCover == null ? 'no recent sales' : `${Math.round(r.daysOfCover)} days cover`}</p>
                    </div>
                    <StatusChip status={r.status} />
                  </button>
                </li>
              ))}
            </ul>

            {/* Pagination */}
            <div className="flex items-center justify-between gap-3 border-t border-border px-4 py-3 text-sm text-muted">
              <span className="tabular">
                {page * PAGE + 1}–{Math.min(rows.length, (page + 1) * PAGE)} of {rows.length}
              </span>
              <div className="flex items-center gap-1">
                <Button size="sm" icon={ChevronLeft} disabled={page === 0} onClick={() => setPage((p) => p - 1)} aria-label="Previous page" />
                <span className="px-2 tabular">Page {page + 1} of {pages}</span>
                <Button size="sm" icon={ChevronRight} disabled={page >= pages - 1} onClick={() => setPage((p) => p + 1)} aria-label="Next page" />
              </div>
            </div>
          </>
        )}
          </Card>
        </>
      )}

      <MedicineDrawer medicineId={open} onClose={() => setOpen(null)} onNavigate={onNavigate} />
      <AddStockModal
        mode={adding}
        onClose={() => setAdding(null)}
        onAdded={(medId) => {
          reload()
          setOpen(medId)
        }}
      />
    </Shell>
  )
}

export const args = {
  state: 'default',
  statusFilter: 'all',
  criticalOnly: false,
  openMedicineId: '',
}

export const argTypes = {
  state: { control: 'select', options: ['default', 'loading', 'error'] },
  statusFilter: { control: 'select', options: ['all', 'in_stock', 'low', 'out'] },
  criticalOnly: { control: 'boolean' },
  openMedicineId: { control: 'select', options: ['', 'm26', 'm01', 'm40', 'm110'] },
}

const PAGE = 12
type SortKey = 'name' | 'qty' | 'expiry' | 'cover' | 'sales'
type ColKey = 'strength' | 'form' | 'qty' | 'batches' | 'expiry' | 'cover' | 'sales' | 'mover'
const COL_LABEL: Record<ColKey, string> = { strength: 'Strength', form: 'Form', qty: 'Quantity', batches: 'Batches', expiry: 'Nearest expiry', cover: 'Days of cover', sales: '30-day sales', mover: 'Mover type' }

function compare(a: InventoryRow, b: InventoryRow, k: SortKey) {
  if (k === 'name') return a.medicine.brand.localeCompare(b.medicine.brand)
  if (k === 'qty') return a.totalQty - b.totalQty
  if (k === 'sales') return a.sales30 - b.sales30
  if (k === 'expiry') return (a.nearestExpiry ?? '9999').localeCompare(b.nearestExpiry ?? '9999')
  return (a.daysOfCover ?? 9999) - (b.daysOfCover ?? 9999)
}

function ExpiryCell({ iso }: { iso: string | null }) {
  if (!iso) return <span className="text-muted">—</span>
  const d = daysUntil(iso)
  return (
    <span className={cn('tabular', d <= 30 ? 'font-medium text-danger' : d <= 90 ? 'text-warning' : 'text-text')}>
      {fmtDate(iso)}
      {d <= 90 && <span className="ml-1 text-xs">({d} d)</span>}
    </span>
  )
}

function Filters(p: {
  status: string
  setStatus: (v: 'all' | StockStatus) => void
  expiry: string
  setExpiry: (v: 'all' | '30' | '90' | '180') => void
  category: string
  setCategory: (v: string) => void
  critical: boolean
  setCritical: (v: boolean) => void
}) {
  const sel = 'h-10 rounded-xl border border-border bg-surface px-3 text-sm text-text'
  return (
    <>
      <select aria-label="Status" value={p.status} onChange={(e) => p.setStatus(e.target.value as 'all' | StockStatus)} className={sel}>
        <option value="all">All statuses</option>
        <option value="in_stock">In stock</option>
        <option value="low">Low</option>
        <option value="out">Out</option>
      </select>
      <select aria-label="Expiry window" value={p.expiry} onChange={(e) => p.setExpiry(e.target.value as 'all')} className={sel}>
        <option value="all">Any expiry</option>
        <option value="30">Expires in 30 days</option>
        <option value="90">Expires in 90 days</option>
        <option value="180">Expires in 6 months</option>
      </select>
      <select aria-label="Category" value={p.category} onChange={(e) => p.setCategory(e.target.value)} className={sel}>
        <option value="all">All categories</option>
        {CATEGORIES.map((c) => (
          <option key={c} value={c}>{c}</option>
        ))}
      </select>
      <label className="inline-flex h-10 cursor-pointer items-center gap-2 rounded-xl border border-border px-3 text-sm">
        <input type="checkbox" checked={p.critical} onChange={(e) => p.setCritical(e.target.checked)} className="size-4 accent-[#0F766E]" />
        Critical only
      </label>
    </>
  )
}
