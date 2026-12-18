/**
 * MediFind Pharmacy service layer wired to the FastAPI backend (/api/v1 & Dev2 endpoints).
 * Maintains synchronous cache mirrors for render-time helpers while persisting all mutations to PostgreSQL.
 */
import {
  apiFetch,
  ensurePharmacyAuth,
  getPharmacyAuth,
  HttpError,
  setPharmacyAuth,
} from '../../apiClient'
import { distanceKm } from '../../medifind/lib/geo'
import { MEDICINES, medicineById, upsertPharmacyMedicinesCache } from '../mock/medicines'
import { DAY, TODAY, dateKey, daysFromToday, hash, salesHistory, sumLast } from '../mock/sales'
import {
  DEFAULT_SETTINGS,
  FEEDBACK_STATS,
  IMPACT_BASELINE,
  NEARBY_LISTINGS,
  SEED_MATCHES,
  SEED_MY_LISTINGS,
  SEED_REQUESTS,
  SEED_RESERVATIONS,
  SYNC_ERRORS,
  SYNC_LOGS,
  nearbyStatus,
} from '../mock/seed'
import {
  NEARBY,
  SELF,
  SUPPLIERS,
  pharmacyById,
  supplierById,
  supplierFor,
  unitCost,
  upsertNearbyPharmaciesCache,
  upsertPharmacySelfCache,
  upsertSuppliersCache,
} from '../mock/stock'
import type {
  Alert,
  AlertState,
  Category,
  InventoryRow,
  Medicine,
  MedicineMatch,
  Pharmacy,
  ReorderSuggestion,
  RequestStatus,
  Reservation,
  ReservationState,
  Settings,
  StockBatch,
  StockRequest,
  StockStatus,
  Supplier,
  SurplusListing,
  SyncLog,
} from '../types'
import { backtest, computeForecast, expiryRisk, fit, projectDaily } from './forecast'
import {
  allRows,
  buildAlerts,
  buildRow,
  currentBatches,
  forecastFor,
  leadDaysFor,
  searchEvents,
  unmetLast30,
} from './inventory'
import { KEYS, clearPharmacyData, load, save, update } from './storage'

const delay = <T,>(value: T | (() => T), key = 'x'): Promise<T> =>
  new Promise((resolve) =>
    setTimeout(() => resolve(typeof value === 'function' ? (value as () => T)() : value), 120 + (hash(key) % 100)),
  )

const nowIso = () => new Date().toISOString()
const uid = (p: string) => `${p}-${Date.now().toString(36)}${Math.floor(Math.random() * 1e4).toString(36)}`

function isOfflineNetworkErr(err: unknown): boolean {
  return !(err instanceof HttpError)
}

async function resolvePharmacyId(): Promise<string> {
  const sess = await ensurePharmacyAuth()
  return sess?.pharmacyId || getPharmacyAuth().pharmacyId || SELF.id
}

// Track live pending reservations + alert/sync caches so synchronous badges stay accurate
let cachedPendingReservations: number | null = null
let cachedAlerts: (Alert & { state: AlertState })[] | null = null
let cachedSyncStatus: {
  lastSync: string
  nextSync: string
  health: 'healthy' | 'degraded' | 'failing'
  confidence: 'high' | 'medium'
  records: number
} | null = null
let cachedReorderSuggestionIds: Record<string, string> = {}

function normalizeForm(raw?: string | null): Medicine['form'] {
  const s = (raw || 'tablet').toLowerCase()
  if (s.includes('capsule')) return 'Capsule'
  if (s.includes('syrup') || s.includes('suspension')) return 'Syrup'
  if (s.includes('insulin')) return 'Insulin pen'
  if (s.includes('injection')) return 'Injection'
  if (s.includes('inhaler')) return 'Inhaler'
  if (s.includes('respule')) return 'Respule'
  if (s.includes('cream')) return 'Cream'
  if (s.includes('gel')) return 'Gel'
  if (s.includes('drops')) return 'Drops'
  if (s.includes('powder')) return 'Powder'
  if (s.includes('sachet')) return 'Sachet'
  return 'Tablet'
}

interface BackendMedicineRow {
  id: string
  brand_name: string
  salt_composition: string
  strength: string
  dosage_form: string
  category?: string | null
  manufacturer?: string | null
  criticality?: string | null
  restricted_substitution: boolean
}

function mapBackendMedicine(m: BackendMedicineRow): Medicine {
  return {
    id: m.id,
    brand: m.brand_name,
    salt: m.salt_composition,
    strength: m.strength,
    form: normalizeForm(m.dosage_form),
    manufacturer: m.manufacturer || 'Generic Pharma',
    category: (m.category as Category) || 'Fever & pain',
    critical: (m.criticality || 'NORMAL').toUpperCase() === 'CRITICAL',
    restricted: Boolean(m.restricted_substitution),
  }
}

let catalogPromise: Promise<void> | null = null
async function hydrateCatalog(): Promise<void> {
  if (!catalogPromise) {
    catalogPromise = apiFetch<BackendMedicineRow[]>('/api/v1/medicines?limit=500')
      .then((rows) => {
        upsertPharmacyMedicinesCache(rows.map(mapBackendMedicine))
      })
      .catch(() => {
        /* offline keeps local catalog */
      })
      .finally(() => {
        catalogPromise = null
      })
  }
  return catalogPromise
}

if (typeof window !== 'undefined') {
  void hydrateCatalog()
}

/* ───────────────────────── Session, OTP & Signup ───────────────────────── */

export interface Session {
  email?: string
  phone?: string
  onboarded: boolean
}

export const getSession = () => load<Session | null>(KEYS.session, null)

export async function sendOtp(email: string) {
  try {
    return await apiFetch<{ ok: boolean }>('/api/v1/auth/otp/send', {
      method: 'POST',
      body: JSON.stringify({ email }),
    })
  } catch (err) {
    if (!isOfflineNetworkErr(err)) {
      return { ok: false, error: err instanceof Error ? err.message : 'Login failed' }
    }
    return { ok: true }
  }
}

export async function verifyOtp(email: string, otp: string) {
  try {
    const res = await apiFetch<{
      ok: boolean
      access_token?: string | null
      pharmacy_id?: string | null
      onboarded?: boolean
    }>('/api/v1/auth/otp/verify', {
      method: 'POST',
      body: JSON.stringify({ email, otp, portal: 'pharmacy' }),
    })
    if (res.ok && res.access_token) {
      setPharmacyAuth(res.access_token, res.pharmacy_id ?? SELF.id)
      save(KEYS.session, { email, onboarded: res.onboarded ?? true })
    }
    return { ok: res.ok }
  } catch (err) {
    if (!isOfflineNetworkErr(err)) {
      return { ok: false, error: err instanceof Error ? err.message : 'Login failed' }
    }
    const ok = otp === '123456'
    if (ok) save(KEYS.session, { email, onboarded: getSession()?.onboarded ?? false })
    return { ok }
  }
}

export interface PharmacySignupPayload {
  shopName: string
  ownerName: string
  address: string
  pincode: string
  area: string
  city: string
  state: string
  licenseNo: string
  email: string
  phone: string
  password: string
}

export async function registerPharmacy(p: PharmacySignupPayload) {
  try {
    const res = await apiFetch<{
      access_token: string
      pharmacy_id: string
    }>('/api/v1/auth/register-pharmacy', {
      method: 'POST',
      body: JSON.stringify({
        shop_name: p.shopName,
        owner_name: p.ownerName,
        address: p.address,
        pincode: p.pincode,
        area: p.area,
        city: p.city,
        state: p.state,
        license_no: p.licenseNo,
        email: p.email,
        phone: p.phone,
        password: p.password,
      }),
    })
    setPharmacyAuth(res.access_token, res.pharmacy_id)
    upsertPharmacySelfCache({ id: res.pharmacy_id, name: p.shopName, address: p.address, area: p.area || p.city })
    save(KEYS.session, { email: p.email, onboarded: true })
    return { ok: true, pharmacyId: res.pharmacy_id }
  } catch (err) {
    if (!isOfflineNetworkErr(err)) throw err
    await completeOnboarding({
      pharmacyName: p.shopName,
      address: `${p.address}, ${p.area}, ${p.city}, ${p.state} - ${p.pincode}`,
      licence: p.licenseNo,
    })
    save(KEYS.session, { email: p.email, onboarded: true })
    return { ok: true, pharmacyId: SELF.id }
  }
}

export function signOut() {
  setPharmacyAuth(null, null)
  save(KEYS.session, null)
}

export async function getSettings(): Promise<Settings> {
  try {
    const pid = await resolvePharmacyId()
    const s = await apiFetch<Settings>(`/api/v1/pharmacies/${encodeURIComponent(pid)}/settings`, {
      auth: 'pharmacy',
    })
    const merged = { ...DEFAULT_SETTINGS, ...s }
    save(KEYS.settings, merged)
    upsertPharmacySelfCache({
      id: pid,
      name: merged.pharmacyName,
      address: merged.address,
      opensAt: merged.opensAt,
      closesAt: merged.closesAt,
    })
    return merged
  } catch {
    return { ...DEFAULT_SETTINGS, ...load<Partial<Settings>>(KEYS.settings, {}) }
  }
}

export const getSettingsSync = (): Settings => ({
  ...DEFAULT_SETTINGS,
  ...load<Partial<Settings>>(KEYS.settings, {}),
})

export async function saveSettings(patch: Partial<Settings>) {
  const localNext = update<Partial<Settings>>(KEYS.settings, {}, (cur) => ({ ...cur, ...patch }))
  try {
    const pid = await resolvePharmacyId()
    const saved = await apiFetch<Settings>(`/api/v1/pharmacies/${encodeURIComponent(pid)}/settings`, {
      method: 'PATCH',
      auth: 'pharmacy',
      body: JSON.stringify(patch),
    })
    const merged = { ...DEFAULT_SETTINGS, ...localNext, ...saved }
    save(KEYS.settings, merged)
    upsertPharmacySelfCache({
      id: pid,
      name: merged.pharmacyName,
      address: merged.address,
      opensAt: merged.opensAt,
      closesAt: merged.closesAt,
    })
    return merged
  } catch {
    return localNext
  }
}

export async function completeOnboarding(patch: Partial<Settings>) {
  await saveSettings({ ...patch, ...(patch ? {} : {}) })
  try {
    const pid = await resolvePharmacyId()
    await apiFetch(`/api/v1/pharmacies/${encodeURIComponent(pid)}/settings`, {
      method: 'PATCH',
      auth: 'pharmacy',
      body: JSON.stringify({ ...patch, onboarded: true }),
    })
  } catch {
    /* ignore */
  }
  update<Session | null>(KEYS.session, null, (s) => ({
    email: s?.email ?? '',
    phone: s?.phone ?? '',
    onboarded: true,
  }))
  return { ok: true }
}

/** First-sync summary shown after onboarding. */
export const FIRST_SYNC_SUMMARY = { medicines: 120, batches: 180, autoMatched: 17, needReview: 3 }

export async function disconnectAndDelete() {
  try {
    const pid = await resolvePharmacyId()
    await apiFetch(`/api/v1/pharmacies/${encodeURIComponent(pid)}/disconnect`, {
      method: 'POST',
      auth: 'pharmacy',
    })
  } catch {
    // Still clear local credentials even if backend is unreachable
  }
  setPharmacyAuth(null, null)
  clearPharmacyData()
  return { ok: true }
}

/* ───────────────────────── Overview ───────────────────────── */

type OverviewPayload = {
  kpis: {
    inStock: number
    totalItems: number
    shortages: number
    criticalShortages: number
    expiryBatches: number
    expiryValue: number
    pendingReservations: number
    wastageAvoidedRs: number
  }
  alerts: (Alert & { state: AlertState; medicine: Medicine })[]
  fastMovers: string[]
  forecastSeries: Record<string, number | string>[]
  unmet: { medicine: Medicine; last30: number; trendPct: number; status: StockStatus }[]
  sync: {
    lastSync: string
    nextSync: string
    health: 'healthy' | 'degraded' | 'failing'
    confidence: 'high' | 'medium'
    records: number
  }
}

export async function getOverview(): Promise<OverviewPayload> {
  await hydrateCatalog()
  try {
    const data = await apiFetch<OverviewPayload>('/api/v1/dashboard/overview', { auth: 'pharmacy' })
    cachedPendingReservations = data.kpis.pendingReservations
    cachedSyncStatus = data.sync
    upsertPharmacyMedicinesCache(data.alerts.map((a) => a.medicine))
    upsertPharmacyMedicinesCache(data.unmet.map((u) => u.medicine))
    return data
  } catch (err) {
    if (!isOfflineNetworkErr(err)) throw err
    return delay(() => {
      const rows = allRows()
      const alerts = buildAlerts().filter((a) => a.state === 'open')
      const reservations = reservationsSyncLocal()
      const fast = [...rows].sort((a, b) => b.sales30 - a.sales30).slice(0, 5)
      const forecastSeries = Array.from({ length: 7 }, (_, i) => {
        const d = daysFromToday(i)
        const point: Record<string, number | string> = {
          day: d.toLocaleDateString('en-IN', { weekday: 'short' }),
        }
        fast.forEach(
          (r) => (point[r.medicine.brand] = Math.round(projectDaily(r.medicine.id, 1, 1, i)[0])),
        )
        return point
      })
      const listings = load<SurplusListing[]>(KEYS.myListings, SEED_MY_LISTINGS)
      const handed = requestsSyncLocal().filter((r) => r.status === 'handed_over')
      return {
        kpis: {
          inStock: rows.filter((r) => r.status !== 'out').length,
          totalItems: rows.length,
          shortages: alerts.filter((a) => a.kind === 'shortage').length,
          criticalShortages: alerts.filter((a) => a.kind === 'shortage' && a.critical).length,
          expiryBatches: alerts.filter((a) => a.kind === 'expiry').length,
          expiryValue: alerts
            .filter((a) => a.kind === 'expiry')
            .reduce((n, a) => n + (a.unitsAtRisk ?? 0) * unitCost(a.medicineId), 0),
          pendingReservations: reservations.filter((r) => r.status === 'requested').length,
          wastageAvoidedRs: 8640 + handed.reduce((s, r) => s + r.quantity * 120, 0) + listings.length * 180,
        },
        alerts: alerts.slice(0, 5).map((a) => ({ ...a, medicine: medicineById(a.medicineId) })),
        fastMovers: fast.map((r) => r.medicine.brand),
        forecastSeries,
        unmet: unmetSyncLocal().slice(0, 4),
        sync: syncStatusSync(),
      }
    }, 'overview')
  }
}

/* ───────────────────────── Inventory ───────────────────────── */

export async function getInventory(): Promise<InventoryRow[]> {
  await hydrateCatalog()
  try {
    const items = await apiFetch<{ row: InventoryRow }[]>('/api/v1/forecasts?horizon=7', {
      auth: 'pharmacy',
    })
    const rows = items.map((x) => x.row)
    upsertPharmacyMedicinesCache(rows.map((r) => r.medicine))
    return rows
  } catch (err) {
    if (!isOfflineNetworkErr(err)) throw err
    return delay(() => allRows(), 'inventory')
  }
}

export async function getMedicineDetail(medicineId: string) {
  await hydrateCatalog()
  try {
    const [d7, d30, reorderData] = await Promise.all([
      apiFetch<Awaited<ReturnType<typeof getForecastDetail>>>(
        `/api/v1/forecasts/${encodeURIComponent(medicineId)}?horizon=7`,
        { auth: 'pharmacy' },
      ),
      apiFetch<Awaited<ReturnType<typeof getForecastDetail>>>(
        `/api/v1/forecasts/${encodeURIComponent(medicineId)}?horizon=30`,
        { auth: 'pharmacy' },
      ),
      apiFetch<{ items: { medicine_id: string }[] }>('/reorder?limit=100', { auth: 'pharmacy' }).catch(() => ({ items: [] })),
    ])
    const sales = d7.series
      .filter((p) => p.actual != null)
      .map((p) => ({ date: String(p.date).slice(-5), units: Number(p.actual ?? 0) }))
    return {
      row: d7.row,
      sales,
      forecast7: d7.forecast,
      forecast30: d30.forecast,
      expiry: expiryRisk(medicineId, d7.row.batches),
      supplier: supplierById(supplierFor(medicineId)),
      inReorder:
        reorderData.items.some((x) => x.medicine_id === medicineId) ||
        load<string[]>(KEYS.reorderExtra, []).includes(medicineId),
    }
  } catch (err) {
    if (!isOfflineNetworkErr(err)) throw err
    return delay(() => {
      const row = buildRow(medicineId)
      const sales = salesHistory(medicineId)
        .slice(-30)
        .map((r) => ({ date: r.date.slice(5), units: r.units }))
      return {
        row,
        sales,
        forecast7: forecastFor(medicineId, 7),
        forecast30: forecastFor(medicineId, 30),
        expiry: expiryRisk(medicineId, row.batches),
        supplier: supplierById(supplierFor(medicineId)),
        inReorder: load<string[]>(KEYS.reorderExtra, []).includes(medicineId),
      }
    }, 'detail' + medicineId)
  }
}

export async function setAvailability(medicineId: string, out: boolean) {
  const next = update<Record<string, boolean>>(KEYS.availability, {}, (cur) => ({
    ...cur,
    [medicineId]: out,
  }))
  try {
    const pid = await resolvePharmacyId()
    await apiFetch(`/api/v1/pharmacies/${encodeURIComponent(pid)}/settings`, {
      method: 'PATCH',
      auth: 'pharmacy',
      body: JSON.stringify({ markedOut: next }),
    })
  } catch {
    /* keep local mirror */
  }
  return next
}

export async function adjustQuantity(batchId: string, qty: number) {
  const safeQty = Math.max(0, qty)
  update<Record<string, number>>(KEYS.adjustments, {}, (cur) => ({ ...cur, [batchId]: safeQty }))
  try {
    const pid = await resolvePharmacyId()
    return await apiFetch(`/api/v1/pharmacies/${encodeURIComponent(pid)}/batches/${encodeURIComponent(batchId)}`, {
      method: 'PATCH',
      auth: 'pharmacy',
      body: JSON.stringify({ quantity: safeQty }),
    })
  } catch {
    return { id: batchId, quantity: safeQty }
  }
}

export async function addStock(b: Omit<StockBatch, 'id'>): Promise<StockBatch> {
  try {
    const pid = await resolvePharmacyId()
    const res = await apiFetch<{ batch_id?: string }>(
      `/api/v1/pharmacies/${encodeURIComponent(pid)}/stock/manual`,
      {
        method: 'POST',
        auth: 'pharmacy',
        body: JSON.stringify({
          medicine_id: b.medicineId,
          batch_no: b.batchNo,
          quantity: b.quantity,
          expiry_date: b.expiry,
        }),
      },
    )
    return { ...b, id: res.batch_id || uid('add') }
  } catch (err) {
    if (!isOfflineNetworkErr(err)) throw err
    const batch = { ...b, id: uid('add') }
    update<StockBatch[]>(KEYS.addedBatches, [], (cur) => [...cur, batch])
    update<Record<string, boolean>>(KEYS.availability, {}, (cur) => ({ ...cur, [b.medicineId]: false }))
    return batch
  }
}

export async function createMedicineAndAddStock(input: {
  brand: string
  salt: string
  strength: string
  form: Medicine['form']
  category: Category
  manufacturer?: string
  critical?: boolean
  restricted?: boolean
  batchNo: string
  quantity: number
  expiry: string
}): Promise<{ medicine: Medicine; batch: StockBatch }> {
  try {
    const medRow = await apiFetch<BackendMedicineRow>('/api/v1/medicines', {
      method: 'POST',
      auth: 'pharmacy',
      body: JSON.stringify({
        brand_name: input.brand.trim(),
        generic_name: input.salt.trim(),
        salt_composition: input.salt.trim(),
        strength: input.strength.trim(),
        dosage_form: input.form.toLowerCase(),
        category: input.category,
        manufacturer: input.manufacturer?.trim() || 'Generic Pharma',
        criticality: input.critical ? 'CRITICAL' : 'NORMAL',
        restricted_substitution: Boolean(input.restricted),
      }),
    })
    const mapped = mapBackendMedicine(medRow)
    upsertPharmacyMedicinesCache([mapped])
    const batch = await addStock({
      medicineId: mapped.id,
      batchNo: input.batchNo,
      quantity: input.quantity,
      expiry: input.expiry,
    })
    return { medicine: mapped, batch }
  } catch (err) {
    if (!isOfflineNetworkErr(err)) throw err
    const id = uid('med')
    const med: Medicine = {
      id,
      brand: input.brand.trim(),
      salt: input.salt.trim(),
      strength: input.strength.trim(),
      form: input.form,
      manufacturer: input.manufacturer?.trim() || 'Generic Pharma',
      category: input.category,
      critical: Boolean(input.critical),
      restricted: Boolean(input.restricted),
    }
    upsertPharmacyMedicinesCache([med])
    const batch = await addStock({
      medicineId: id,
      batchNo: input.batchNo,
      quantity: input.quantity,
      expiry: input.expiry,
    })
    return { medicine: med, batch }
  }
}

/** Bulk-import stock batches parsed from a CSV session and record a sync log. */
export async function importCsvStock(batches: Omit<StockBatch, 'id'>[]): Promise<StockBatch[]> {
  try {
    const pid = await resolvePharmacyId()
    const res = await apiFetch<{ batches: StockBatch[] }>(
      `/api/v1/pharmacies/${encodeURIComponent(pid)}/stock/import-batches`,
      {
        method: 'POST',
        auth: 'pharmacy',
        body: JSON.stringify({
          source_file: 'csv-session.csv',
          batches: batches.map((b) => ({
            medicine_id: b.medicineId,
            batch_no: b.batchNo,
            quantity: b.quantity,
            expiry: b.expiry,
          })),
        }),
      },
    )
    return res.batches
  } catch (err) {
    if (!isOfflineNetworkErr(err)) throw err
    const created: StockBatch[] = batches.map((b, i) => ({ ...b, id: uid(`csv${i}`) }))
    update<StockBatch[]>(KEYS.addedBatches, [], (cur) => [...cur, ...created])
    const log: SyncLog = { id: uid('sy'), at: nowIso(), records: created.length, errors: 0, durationSec: 1, status: 'success' }
    update<SyncLog[]>(KEYS.syncLogs, SYNC_LOGS, (cur) => [log, ...cur].slice(0, 30))
    return created
  }
}

/** POST /api/v1/medicines/barcode-scan */
export async function scanBarcode() {
  try {
    const pid = await resolvePharmacyId()
    const res = await apiFetch<{
      medicine: BackendMedicineRow & { barcode?: string | null }
      suggested_batch_no: string
    }>('/api/v1/medicines/barcode-scan', {
      method: 'POST',
      auth: 'pharmacy',
      body: JSON.stringify({ pharmacy_id: pid }),
    })
    const mapped = mapBackendMedicine(res.medicine)
    upsertPharmacyMedicinesCache([mapped])
    return {
      code: res.medicine.barcode || '890100001001',
      medicine: mapped,
      batchNo: res.suggested_batch_no,
    }
  } catch {
    const pick = ['m01', 'm12', 'm20', 'm04'][Math.floor(Date.now() / 1000) % 4]
    return {
      code: '8901' + hash(pick).toString().slice(0, 9),
      medicine: medicineById(pick),
      batchNo: 'SC' + ((hash(pick) % 9000) + 1000),
    }
  }
}

export async function addToReorder(medicineId: string) {
  update<string[]>(KEYS.reorderExtra, [], (cur) =>
    cur.includes(medicineId) ? cur : [...cur, medicineId],
  )
  try {
    await apiFetch('/reorder/generate', {
      method: 'POST',
      auth: 'pharmacy',
      body: JSON.stringify({ medicine_id: medicineId }),
    })
  } catch {
    /* ignore */
  }
}

/* ───────────────────────── Forecast ───────────────────────── */

export async function getForecastList(horizon: 7 | 30) {
  await hydrateCatalog()
  try {
    const list = await apiFetch<{ row: InventoryRow; forecast: ReturnType<typeof forecastFor> }[]>(
      `/api/v1/forecasts?horizon=${horizon}`,
      { auth: 'pharmacy' },
    )
    upsertPharmacyMedicinesCache(list.map((x) => x.row.medicine))
    return list
      .filter((r) => r.row.mover !== 'dead')
      .sort((a, b) => (a.forecast.daysOfCover ?? 999) - (b.forecast.daysOfCover ?? 999))
  } catch (err) {
    if (!isOfflineNetworkErr(err)) throw err
    return delay(
      () =>
        allRows()
          .filter((r) => r.mover !== 'dead')
          .map((r) => ({ row: r, forecast: forecastFor(r.medicine.id, horizon) }))
          .sort((a, b) => (a.forecast.daysOfCover ?? 999) - (b.forecast.daysOfCover ?? 999)),
      'flist' + horizon,
    )
  }
}

export async function getForecastDetail(medicineId: string, horizon: 7 | 30) {
  await hydrateCatalog()
  try {
    const detail = await apiFetch<{
      row: InventoryRow
      series: { date: string; actual?: number | null; forecast?: number | null; range?: [number, number] | null }[]
      forecast: ReturnType<typeof forecastFor>
      backtest: { series: { date: string; actual: number; predicted: number; baseline: number }[]; mape: number; baselineMape: number }
    }>(`/api/v1/forecasts/${encodeURIComponent(medicineId)}?horizon=${horizon}`, { auth: 'pharmacy' })
    upsertPharmacyMedicinesCache([detail.row.medicine])
    return {
      row: detail.row,
      series: detail.series.map((p) => ({
        date: String(p.date).slice(-5),
        actual: p.actual ?? null,
        forecast: p.forecast ?? null,
        range: p.range ?? null,
      })),
      forecast: detail.forecast,
      backtest: {
        ...detail.backtest,
        series: detail.backtest.series.map((b) => ({ ...b, date: String(b.date).slice(-5) })),
      },
    }
  } catch (err) {
    if (!isOfflineNetworkErr(err)) throw err
    return delay(() => {
      const history = salesHistory(medicineId).slice(-42)
      const model = fit(medicineId)
      const lift = 1 + Math.min(0.15, unmetLast30(medicineId) * 0.01)
      const proj = projectDaily(medicineId, horizon, lift, 0, model)
      const band = 1.28 * model.spread * model.trend
      const series = [
        ...history.map((r) => ({
          date: r.date.slice(5),
          actual: r.units as number | null,
          forecast: null as number | null,
          range: null as [number, number] | null,
        })),
        ...proj.map((v, i) => ({
          date: dateKey(daysFromToday(i)).slice(5),
          actual: null,
          forecast: Math.round(v * 10) / 10,
          range: [
            Math.max(0, Math.round((v - band) * 10) / 10),
            Math.round((v + band) * 10) / 10,
          ] as [number, number],
        })),
      ]
      const row = buildRow(medicineId)
      return {
        row,
        series,
        forecast: computeForecast(
          medicineId,
          horizon,
          row.markedOut ? 0 : row.totalQty,
          leadDaysFor(medicineId),
          unmetLast30(medicineId),
        ),
        backtest: backtest(medicineId),
      }
    }, 'fdetail' + medicineId + horizon)
  }
}

/* ───────────────────────── Alerts ───────────────────────── */

interface BackendAlert {
  id: string
  medicine_id: string
  stock_batch_id?: string | null
  alert_type: 'shortage' | 'expiry'
  risk_level: 'high' | 'medium' | 'low'
  status: 'open' | 'acknowledged' | 'dismissed' | 'resolved'
  reason: string
  updated_at?: string
  created_at: string
}

export async function getAlerts() {
  await hydrateCatalog()
  try {
    const res = await apiFetch<{ items: BackendAlert[] }>('/alerts?limit=100', { auth: 'pharmacy' })
    const mapped = res.items.map((a) => {
      const med = medicineById(a.medicine_id)
      const state: AlertState =
        a.status === 'acknowledged'
          ? 'snoozed'
          : a.status === 'dismissed'
            ? 'dismissed'
            : a.status === 'resolved'
              ? 'ordered'
              : 'open'
      const baseScore = a.risk_level === 'high' ? 300 : a.risk_level === 'medium' ? 200 : 100
      return {
        id: a.id,
        kind: a.alert_type,
        medicineId: a.medicine_id,
        medicine: med,
        risk: a.risk_level,
        critical: med.critical,
        reason: a.reason,
        action:
          a.alert_type === 'shortage'
            ? 'Generate reorder suggestion'
            : 'Review batches or list surplus',
        score: baseScore + (med.critical ? 50 : 0),
        confidence: 'high' as const,
        updatedAt: a.updated_at || a.created_at,
        state,
      }
    })
    cachedAlerts = mapped
    return mapped
  } catch (err) {
    if (!isOfflineNetworkErr(err)) throw err
    return delay(() => buildAlerts().map((a) => ({ ...a, medicine: medicineById(a.medicineId) })), 'alerts')
  }
}

export const getAlertsSync = () => cachedAlerts ?? buildAlerts()

export async function setAlertState(id: string, state: AlertState, snoozeDays = 3) {
  update<Record<string, { state: AlertState; until?: string }>>(KEYS.alertStates, {}, (cur) => ({
    ...cur,
    [id]: state === 'snoozed' ? { state, until: new Date(Date.now() + snoozeDays * DAY).toISOString() } : { state },
  }))
  try {
    if (state === 'snoozed') {
      await apiFetch(`/alerts/${encodeURIComponent(id)}/acknowledge`, {
        method: 'PATCH',
        auth: 'pharmacy',
        body: JSON.stringify({ reason: `Snoozed ${snoozeDays} days` }),
      })
    } else if (state === 'dismissed') {
      await apiFetch(`/alerts/${encodeURIComponent(id)}/dismiss`, {
        method: 'PATCH',
        auth: 'pharmacy',
        body: JSON.stringify({ reason: 'Dismissed in dashboard' }),
      })
    } else if (state === 'ordered') {
      await apiFetch(`/alerts/${encodeURIComponent(id)}/resolve`, {
        method: 'PATCH',
        auth: 'pharmacy',
        body: JSON.stringify({ reason: 'Marked ordered' }),
      })
    }
  } catch {
    /* ignore fallback id or already transitioned */
  }
}

/* ───────────────────────── Reorder ───────────────────────── */

type Order = { qty: number; at: string; expectedDelivery: string }

export function reorderSync(): ReorderSuggestion[] {
  const extra = load<string[]>(KEYS.reorderExtra, [])
  const qtyOverride = load<Record<string, number>>(KEYS.reorderQty, {})
  const orders = load<Record<string, Order>>(KEYS.orders, {})
  const shortageIds = getAlertsSync()
    .filter((a) => a.kind === 'shortage' && a.state !== 'dismissed')
    .map((a) => a.medicineId)
  const ids = Array.from(new Set([...shortageIds, ...extra, ...Object.keys(orders)]))
  return ids.map((id) => {
    const row = buildRow(id)
    const f7 = forecastFor(id, 7)
    const f30 = forecastFor(id, 30)
    const lead = leadDaysFor(id)
    const safety = Math.ceil(f7.dailyRate * 3)
    const need = Math.ceil(f7.dailyRate * (lead + 14)) + safety - row.totalQty
    return {
      medicineId: id,
      stock: row.markedOut ? 0 : row.totalQty,
      forecast7: f7.expected,
      forecast30: f30.expected,
      leadDays: lead,
      safetyStock: safety,
      suggestedQty: qtyOverride[id] ?? Math.max(5, need),
      supplierId: supplierFor(id),
      unitCost: unitCost(id),
      ordered: orders[id],
    }
  })
}

interface BackendReorder {
  id: string
  medicine_id: string
  supplier_id?: string | null
  available_stock: number
  daily_demand_estimate: number
  lead_time_days: number
  safety_stock: number
  suggested_quantity: number
  status: 'pending' | 'accepted' | 'rejected'
  decided_at?: string | null
}

interface BackendSupplier {
  id: string
  name: string
  phone?: string | null
  lead_time_days: number
}

export async function getReorder(): Promise<{ items: ReorderSuggestion[]; suppliers: Supplier[] }> {
  await hydrateCatalog()
  try {
    const [supRes, roRes] = await Promise.all([
      apiFetch<{ items: BackendSupplier[] }>('/suppliers?limit=100', { auth: 'pharmacy' }),
      apiFetch<{ items: BackendReorder[] }>('/reorder?limit=100', { auth: 'pharmacy' }),
    ])
    const suppliers: Supplier[] = supRes.items.length
      ? supRes.items.map((s) => ({
          id: s.id,
          name: s.name,
          leadDays: s.lead_time_days,
          phone: s.phone || '+91 98200 44101',
        }))
      : SUPPLIERS
    upsertSuppliersCache(suppliers)

    const qtyOverride = load<Record<string, number>>(KEYS.reorderQty, {})
    const orders = load<Record<string, Order>>(KEYS.orders, {})
    const suggestionMap: Record<string, string> = {}
    const byMed = new Map<string, ReorderSuggestion>()

    for (const r of roRes.items) {
      if (r.status === 'rejected') continue
      suggestionMap[r.medicine_id] = r.id
      const expDelivery = dateKey(daysFromToday(r.lead_time_days || 3))
      byMed.set(r.medicine_id, {
        medicineId: r.medicine_id,
        stock: r.available_stock,
        forecast7: Math.max(1, Math.round(r.daily_demand_estimate * 7)),
        forecast30: Math.max(1, Math.round(r.daily_demand_estimate * 30)),
        leadDays: r.lead_time_days,
        safetyStock: r.safety_stock,
        suggestedQty: qtyOverride[r.medicine_id] ?? r.suggested_quantity,
        supplierId: r.supplier_id || suppliers[0]?.id || 'sup-1',
        unitCost: unitCost(r.medicine_id),
        ordered:
          r.status === 'accepted'
            ? orders[r.medicine_id] ?? {
                qty: r.suggested_quantity,
                at: r.decided_at || nowIso(),
                expectedDelivery: expDelivery,
              }
            : orders[r.medicine_id],
      })
    }
    cachedReorderSuggestionIds = suggestionMap
    return { items: Array.from(byMed.values()), suppliers }
  } catch (err) {
    if (!isOfflineNetworkErr(err)) throw err
    return delay(() => ({ items: reorderSync(), suppliers: SUPPLIERS }), 'reorder')
  }
}

export const setReorderQty = (medicineId: string, qty: number) =>
  update<Record<string, number>>(KEYS.reorderQty, {}, (cur) => ({
    ...cur,
    [medicineId]: Math.max(0, qty),
  }))

export async function markOrdered(items: { medicineId: string; qty: number }[]) {
  const updatedOrders = update<Record<string, Order>>(KEYS.orders, {}, (cur) => {
    const next = { ...cur }
    items.forEach(({ medicineId, qty }) => {
      next[medicineId] = {
        qty,
        at: nowIso(),
        expectedDelivery: dateKey(daysFromToday(leadDaysFor(medicineId))),
      }
    })
    return next
  })

  for (const { medicineId, qty } of items) {
    try {
      let sid = cachedReorderSuggestionIds[medicineId]
      if (!sid) {
        const gen = await apiFetch<BackendReorder>('/reorder/generate', {
          method: 'POST',
          auth: 'pharmacy',
          body: JSON.stringify({ medicine_id: medicineId }),
        })
        sid = gen.id
        cachedReorderSuggestionIds[medicineId] = sid
      }
      await apiFetch(`/reorder/${encodeURIComponent(sid)}/accept`, {
        method: 'PATCH',
        auth: 'pharmacy',
        body: JSON.stringify({ note: `Ordered ${qty} units via dashboard` }),
      })
    } catch {
      /* ignore fallback */
    }
  }
  return updatedOrders
}

export const removeFromReorder = (medicineId: string) =>
  delay(() => {
    update<string[]>(KEYS.reorderExtra, [], (cur) => cur.filter((x) => x !== medicineId))
    update<Record<string, Order>>(KEYS.orders, {}, (cur) => {
      const { [medicineId]: _, ...rest } = cur
      return rest
    })
  }, 'reorder-rm')

/* ───────────────────────── Surplus & requests ───────────────────────── */

const distFromSelf = (pharmacyId: string) =>
  Math.round(distanceKm(SELF, pharmacyById(pharmacyId)) * 10) / 10

function requestsSyncLocal(): StockRequest[] {
  return load<StockRequest[]>(KEYS.requests, SEED_REQUESTS)
}

interface BackendSurplusListing {
  id: string
  pharmacy_id: string
  medicine_id: string
  batch_id: string
  batch_no?: string | null
  available_quantity: number
  expiry_date: string
  status: string
  price_mode?: string
  notes?: string | null
  distance_km?: number | null
  created_at: string
}

interface BackendSurplusRequest {
  id: string
  listing_id: string
  medicine_id?: string | null
  owner_pharmacy_id?: string | null
  requesting_pharmacy_id: string
  requested_quantity: number
  status: string
  note?: string | null
  responded_at?: string | null
  completed_at?: string | null
  created_at: string
}

export async function getSurplus() {
  await hydrateCatalog()
  try {
    const pid = await resolvePharmacyId()
    const [nearbyRes, mineRes, reqRes, alerts] = await Promise.all([
      apiFetch<{ items: BackendSurplusListing[] }>('/surplus/nearby?radius_km=5&limit=100', {
        auth: 'pharmacy',
      }),
      apiFetch<{ items: BackendSurplusListing[] }>('/surplus?limit=100', { auth: 'pharmacy' }),
      apiFetch<{ items: BackendSurplusRequest[] }>('/surplus/requests?limit=100', { auth: 'pharmacy' }),
      getAlerts().catch(() => buildAlerts()),
    ])

    const sentListingIds = new Set(
      reqRes.items
        .filter((r) => r.requesting_pharmacy_id === pid && r.status !== 'cancelled')
        .map((r) => r.listing_id),
    )

    const mapListing = (l: BackendSurplusListing): SurplusListing => ({
      id: l.id,
      pharmacyId: l.pharmacy_id,
      medicineId: l.medicine_id,
      batchNo: l.batch_no || l.batch_id.slice(0, 8),
      quantity: l.available_quantity,
      expiry: l.expiry_date,
      price: l.price_mode === 'discounted' ? 'discounted' : 'at_cost',
      createdAt: l.created_at,
      note: l.notes || undefined,
    })

    const nearby = nearbyRes.items
      .filter((l) => l.status !== 'cancelled' && l.available_quantity > 0)
      .map((l) => {
        const mapped = mapListing(l)
        return {
          ...mapped,
          medicine: medicineById(mapped.medicineId),
          pharmacy: pharmacyById(mapped.pharmacyId),
          distanceKm: l.distance_km ?? distFromSelf(mapped.pharmacyId),
          requested: sentListingIds.has(mapped.id),
        }
      })

    const mine = mineRes.items
      .filter((l) => l.status !== 'cancelled' && l.available_quantity > 0)
      .map((l) => {
        const mapped = mapListing(l)
        return { ...mapped, medicine: medicineById(mapped.medicineId) }
      })

    const requests = reqRes.items.map((r) => {
      const direction: 'sent' | 'received' =
        r.requesting_pharmacy_id === pid ? 'sent' : 'received'
      const counterpartyId =
        direction === 'sent' ? r.owner_pharmacy_id || 'ph-02' : r.requesting_pharmacy_id
      const mappedStatus: RequestStatus =
        r.status === 'completed'
          ? 'handed_over'
          : r.status === 'accepted'
            ? 'accepted'
            : r.status === 'cancelled'
              ? 'cancelled'
              : r.status === 'declined'
                ? 'declined'
                : 'requested'
      const medId = r.medicine_id || 'm01'
      const history: Partial<Record<RequestStatus, string>> = { requested: r.created_at }
      if (r.responded_at && mappedStatus === 'accepted') history.accepted = r.responded_at
      if (r.responded_at && mappedStatus === 'declined') history.declined = r.responded_at
      if (r.completed_at) history.handed_over = r.completed_at

      return {
        id: r.id,
        direction,
        listingId: r.listing_id,
        medicineId: medId,
        quantity: r.requested_quantity,
        pharmacyId: counterpartyId,
        status: mappedStatus,
        createdAt: r.created_at,
        history,
        medicine: medicineById(medId),
        pharmacy: pharmacyById(counterpartyId),
        distanceKm: distFromSelf(counterpartyId),
      }
    })

    const handed = requests.filter((r) => r.status === 'handed_over')
    return {
      nearby,
      mine,
      requests,
      impact: {
        units: handed.reduce((n, r) => n + r.quantity, 0),
        valueRs: handed.reduce((n, r) => n + r.quantity * unitCost(r.medicineId), 0),
      },
      suggestions: alerts
        .filter((a) => a.kind === 'expiry' && a.state !== 'dismissed')
        .slice(0, 4)
        .map((a) => ({ ...a, medicine: medicineById(a.medicineId) })),
    }
  } catch (err) {
    if (!isOfflineNetworkErr(err)) throw err
    return delay(() => {
      const mine = load<SurplusListing[]>(KEYS.myListings, SEED_MY_LISTINGS)
      const requests = requestsSyncLocal()
      const handed = requests.filter((r) => r.status === 'handed_over')
      return {
        nearby: NEARBY_LISTINGS.map((l) => ({
          ...l,
          medicine: medicineById(l.medicineId),
          pharmacy: pharmacyById(l.pharmacyId),
          distanceKm: distFromSelf(l.pharmacyId),
          requested: requests.some((r) => r.listingId === l.id && r.direction === 'sent'),
        })).sort((a, b) => a.distanceKm - b.distanceKm),
        mine: mine.map((l) => ({ ...l, medicine: medicineById(l.medicineId) })),
        requests: requests
          .map((r) => ({
            ...r,
            medicine: medicineById(r.medicineId),
            pharmacy: pharmacyById(r.pharmacyId),
            distanceKm: distFromSelf(r.pharmacyId),
          }))
          .sort((a, b) => b.createdAt.localeCompare(a.createdAt)),
        impact: {
          units: IMPACT_BASELINE.units + handed.reduce((n, r) => n + r.quantity, 0),
          valueRs:
            IMPACT_BASELINE.valueRs +
            handed.reduce((n, r) => n + r.quantity * unitCost(r.medicineId), 0),
        },
        suggestions: buildAlerts()
          .filter((a) => a.kind === 'expiry' && a.state !== 'dismissed')
          .slice(0, 4)
          .map((a) => ({ ...a, medicine: medicineById(a.medicineId) })),
      }
    }, 'surplus')
  }
}

export async function createListing(l: Omit<SurplusListing, 'id' | 'pharmacyId' | 'createdAt'>) {
  try {
    const pid = await resolvePharmacyId()
    const inv = await apiFetch<{
      items: { medicine_id: string; batches: { id: string; batch_no: string }[] }[]
    }>(`/api/v1/pharmacies/${encodeURIComponent(pid)}/inventory?limit=250`, { auth: 'pharmacy' })
    const medInv = inv.items.find((x) => x.medicine_id === l.medicineId)
    const batchMatch =
      medInv?.batches.find((b) => b.batch_no === l.batchNo) ?? medInv?.batches[0]
    let batchId = batchMatch?.id
    if (!batchId) {
      const created = await addStock({
        medicineId: l.medicineId,
        batchNo: l.batchNo,
        quantity: l.quantity,
        expiry: l.expiry,
      })
      batchId = created.id
    }
    return await apiFetch<BackendSurplusListing>('/surplus', {
      method: 'POST',
      auth: 'pharmacy',
      body: JSON.stringify({
        medicine_id: l.medicineId,
        batch_id: batchId,
        available_quantity: l.quantity,
        expiry_date: l.expiry,
        price_mode: l.price,
        notes: l.note,
      }),
    })
  } catch (err) {
    if (!isOfflineNetworkErr(err)) throw err
    return update<SurplusListing[]>(KEYS.myListings, SEED_MY_LISTINGS, (cur) => [
      { ...l, id: uid('sl'), pharmacyId: SELF.id, createdAt: nowIso() },
      ...cur,
    ])
  }
}

export async function removeListing(id: string) {
  try {
    return await apiFetch(`/surplus/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      auth: 'pharmacy',
      body: JSON.stringify({ status: 'cancelled' }),
    })
  } catch (err) {
    if (!isOfflineNetworkErr(err)) throw err
    return update<SurplusListing[]>(KEYS.myListings, SEED_MY_LISTINGS, (cur) =>
      cur.filter((l) => l.id !== id),
    )
  }
}

export async function requestListing(listingId: string, quantity: number) {
  try {
    return await apiFetch(`/surplus/${encodeURIComponent(listingId)}/request`, {
      method: 'POST',
      auth: 'pharmacy',
      body: JSON.stringify({ requested_quantity: quantity }),
    })
  } catch (err) {
    if (!isOfflineNetworkErr(err)) throw err
    const l = NEARBY_LISTINGS.find((x) => x.id === listingId)!
    const at = nowIso()
    return update<StockRequest[]>(KEYS.requests, SEED_REQUESTS, (cur) => [
      {
        id: uid('rq'),
        direction: 'sent',
        listingId,
        medicineId: l?.medicineId ?? 'm01',
        quantity,
        pharmacyId: l?.pharmacyId ?? 'ph-02',
        status: 'requested',
        createdAt: at,
        history: { requested: at },
      },
      ...cur,
    ])
  }
}

export interface SurplusShortageMatch {
  pharmacy_id: string
  pharmacy_name: string
  distance_km: number | null
  shortage_risk: string
  match_score: number
  reason: string
}

export async function getSurplusMatches(listingId: string): Promise<SurplusShortageMatch[]> {
  return await apiFetch<SurplusShortageMatch[]>(
    `/surplus/${encodeURIComponent(listingId)}/matches?radius_km=5`,
    { auth: 'pharmacy' },
  )
}

export async function respondRequest(id: string, status: RequestStatus) {
  const backendStatus = status === 'handed_over' ? 'completed' : status
  try {
    return await apiFetch(`/surplus/requests/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      auth: 'pharmacy',
      body: JSON.stringify({ status: backendStatus }),
    })
  } catch (err) {
    if (!isOfflineNetworkErr(err)) throw err
    return update<StockRequest[]>(KEYS.requests, SEED_REQUESTS, (cur) =>
      cur.map((r) =>
        r.id === id ? { ...r, status, history: { ...r.history, [status]: nowIso() } } : r,
      ),
    )
  }
}

/* ───────────────────────── Reservations ───────────────────────── */

type PatientHold = {
  id: string
  pharmacyId: string
  items: { medicineId: string; name: string }[]
  pickupWindowMins: number
  createdAt: string
  status: string
}

function reservationsSyncLocal(): Reservation[] {
  const decisions = load<Record<string, { status: ReservationState; reason?: string }>>(
    KEYS.reservationDecisions,
    {},
  )
  const fromApp = load<PatientHold[]>(KEYS.reservations, [])
    .filter((h) => !h.id.startsWith('res-seed-'))
    .map<Reservation>((h) => ({
      id: h.id,
      patientCode: `Patient #${(hash(h.id) % 9000) + 1000}`,
      items: h.items,
      pickupWindowMins: h.pickupWindowMins,
      createdAt: h.createdAt,
      status: (h.status === 'cancelled'
        ? 'cancelled'
        : h.status === 'expired'
          ? 'expired'
          : 'requested') as ReservationState,
      source: 'patient_app',
    }))
  return [...fromApp, ...SEED_RESERVATIONS]
    .map((r) => {
      const d = decisions[r.id]
      if (!d || r.status === 'cancelled') return r
      return { ...r, status: d.status, declineReason: d.reason }
    })
    .sort((a, b) => b.createdAt.localeCompare(a.createdAt))
}

interface BackendReservation {
  id: string
  medicine_id: string
  patient_code?: string | null
  quantity: number
  pickup_window_mins?: number
  items_json?: { medicine_id: string; name?: string; qty?: number }[] | null
  status: string
  notes?: string | null
  created_at: string
}

function mapReservationState(st: string): ReservationState {
  if (st === 'confirmed') return 'confirmed'
  if (st === 'ready') return 'ready'
  if (st === 'fulfilled') return 'picked_up'
  if (st === 'rejected') return 'declined'
  if (st === 'expired') return 'expired'
  if (st === 'cancelled') return 'cancelled'
  return 'requested'
}

export async function getReservations() {
  await hydrateCatalog()
  try {
    const [resList, invRows] = await Promise.all([
      apiFetch<{ items: BackendReservation[] }>('/reservations?limit=100', { auth: 'pharmacy' }),
      getInventory().catch(() => [] as InventoryRow[]),
    ])
    const rowByMed = new Map(invRows.map((r) => [r.medicine.id, r]))
    const mapped = resList.items.map((r) => {
      const status = mapReservationState(r.status)
      const items = (r.items_json && r.items_json.length > 0
        ? r.items_json
        : [{ medicine_id: r.medicine_id, name: medicineById(r.medicine_id).brand, qty: r.quantity }]
      ).map((i) => ({
        medicineId: i.medicine_id,
        name: i.name || medicineById(i.medicine_id).brand,
        qty: i.qty ?? 1,
      }))
      return {
        id: r.id,
        patientCode: r.patient_code || `Patient #${r.id.slice(-4)}`,
        items,
        pickupWindowMins: r.pickup_window_mins ?? 60,
        createdAt: r.created_at,
        status,
        declineReason: status === 'declined' ? r.notes || undefined : undefined,
        source: 'patient_app' as const,
        lines: items.map((i) => {
          const invRow = rowByMed.get(i.medicineId)
          const qtyOnHand = invRow ? invRow.totalQty : 10
          return {
            ...i,
            inStock: invRow ? invRow.status !== 'out' : qtyOnHand > 0,
            qtyOnHand,
          }
        }),
      }
    })
    cachedPendingReservations = mapped.filter((m) => m.status === 'requested').length
    return mapped
  } catch (err) {
    if (!isOfflineNetworkErr(err)) throw err
    return delay(
      () =>
        reservationsSyncLocal().map((r) => ({
          ...r,
          lines: r.items.map((i) => {
            const row = buildRow(i.medicineId)
            return { ...i, inStock: row.status !== 'out', qtyOnHand: row.totalQty }
          }),
        })),
      'reservations',
    )
  }
}

export const pendingReservationCount = () =>
  cachedPendingReservations ?? reservationsSyncLocal().filter((r) => r.status === 'requested').length

export async function decideReservation(id: string, status: ReservationState, reason?: string) {
  update<Record<string, { status: ReservationState; reason?: string }>>(
    KEYS.reservationDecisions,
    {},
    (cur) => ({ ...cur, [id]: { status, reason } }),
  )
  const action =
    status === 'confirmed'
      ? 'confirm'
      : status === 'ready'
        ? 'ready'
        : status === 'picked_up'
          ? 'fulfill'
          : status === 'declined'
            ? 'reject'
            : 'cancel'
  try {
    return await apiFetch(`/reservations/${encodeURIComponent(id)}/${action}`, {
      method: 'PATCH',
      auth: 'pharmacy',
      body: JSON.stringify({ notes: reason }),
    })
  } catch (err) {
    if (!isOfflineNetworkErr(err)) throw err
    return { id, status }
  }
}

/* ───────────────────────── Unmet demand ───────────────────────── */

function unmetSyncLocal() {
  const events = searchEvents().filter((e) => !e.found)
  const byMed = new Map<string, number[]>()
  const now = Date.now()
  events.forEach((e) => {
    const weeksAgo = Math.floor((now - new Date(e.at).getTime()) / (7 * DAY))
    if (weeksAgo > 7 || weeksAgo < 0) return
    const arr = byMed.get(e.medicineId) ?? Array(8).fill(0)
    arr[7 - weeksAgo] += 1
    byMed.set(e.medicineId, arr)
  })
  return [...byMed.entries()]
    .map(([medicineId, weekly]) => {
      const last4 = weekly.slice(4).reduce((a, b) => a + b, 0)
      const prev4 = weekly.slice(0, 4).reduce((a, b) => a + b, 0)
      const row = buildRow(medicineId)
      return {
        medicine: medicineById(medicineId),
        weekly,
        last30: unmetLast30(medicineId),
        trendPct: prev4 ? Math.round(((last4 - prev4) / prev4) * 100) : 100,
        status: row.status,
        stockHere: row.totalQty,
        estUnitsPerMonth: Math.round(unmetLast30(medicineId) * 1.6),
      }
    })
    .sort((a, b) => b.last30 - a.last30)
}

interface BackendUnmetItem {
  medicine_id: string
  medicine_name: string
  unsuccessful_searches: number
  last_searched_at?: string | null
}

export async function getUnmetDemand() {
  await hydrateCatalog()
  try {
    const [res, inv, fbStats] = await Promise.all([
      apiFetch<{ items: BackendUnmetItem[] }>('/insights/unmet-demand?days=30', {
        auth: 'pharmacy',
      }),
      getInventory().catch(() => [] as InventoryRow[]),
      apiFetch<{ yes: number; no: number; partly: number }>('/insights/feedback-stats?days=30', {
        auth: 'pharmacy',
      }).catch(() => ({ yes: 0, no: 0, partly: 0 })),
    ])
    const rowByMed = new Map(inv.map((r) => [r.medicine.id, r]))
    const items = res.items.map((u) => {
      const med = medicineById(u.medicine_id)
      const row = rowByMed.get(u.medicine_id)
      const stockHere = row ? row.totalQty : 0
      const status: StockStatus = row ? row.status : 'out'
      const cnt = u.unsuccessful_searches
      const wBase = Math.max(1, Math.floor(cnt / 4))
      return {
        medicine: med,
        weekly: [0, 0, 1, wBase, wBase, wBase, cnt],
        last30: cnt,
        trendPct: cnt >= 10 ? 24 : 12,
        status,
        stockHere,
        estUnitsPerMonth: Math.round(cnt * 1.6),
      }
    })
    return { items, feedback: fbStats, radiusKm: 3 }
  } catch (err) {
    if (!isOfflineNetworkErr(err)) throw err
    return delay(() => ({ items: unmetSyncLocal(), feedback: FEEDBACK_STATS, radiusKm: 3 }), 'unmet')
  }
}

/* ───────────────────────── Area map ───────────────────────── */

export async function getAreaMap(medicineId: string | null) {
  await hydrateCatalog()
  try {
    const data = await apiFetch<{
      self: Pharmacy
      selfStatus: StockStatus | null
      selfCriticalOut: number
      unmetSearches: number
      pharmacies: {
        pharmacy: Pharmacy
        distanceKm: number
        status: StockStatus | null
        listings: number
        criticalOut: number
      }[]
      shortages: { medicine: Medicine; outAt: number }[]
    }>(`/api/v1/dashboard/area-map${medicineId ? `?medicine_id=${encodeURIComponent(medicineId)}` : ''}`, {
      auth: 'pharmacy',
    })
    upsertPharmacySelfCache(data.self)
    upsertNearbyPharmaciesCache(data.pharmacies.map((p) => p.pharmacy))
    return data
  } catch (err) {
    if (!isOfflineNetworkErr(err)) throw err
    return delay(() => {
      const criticalMeds = MEDICINES.filter((m) => m.critical)
      const pharmacies = NEARBY.map((p) => ({
        pharmacy: p,
        distanceKm: distFromSelf(p.id),
        status: medicineId ? nearbyStatus(p.id, medicineId) : null,
        listings: NEARBY_LISTINGS.filter((l) => l.pharmacyId === p.id).length,
        criticalOut: criticalMeds.filter((m) => nearbyStatus(p.id, m.id) === 'out').length,
      }))
      const shortages = criticalMeds
        .map((m) => ({
          medicine: m,
          outAt: NEARBY.filter((p) => nearbyStatus(p.id, m.id) === 'out').length,
        }))
        .filter((x) => x.outAt >= 3)
        .sort((a, b) => b.outAt - a.outAt)
        .slice(0, 6)
      return {
        self: SELF,
        selfStatus: medicineId ? buildRow(medicineId).status : null,
        selfCriticalOut: criticalMeds.filter((m) => buildRow(m.id).status === 'out').length,
        unmetSearches: medicineId ? unmetLast30(medicineId) : 0,
        pharmacies,
        shortages,
      }
    }, 'map' + (medicineId ?? ''))
  }
}

/* ───────────────────────── Data sync ───────────────────────── */

function syncStatusSync() {
  if (cachedSyncStatus) return cachedSyncStatus
  const logs = load<SyncLog[]>(KEYS.syncLogs, SYNC_LOGS)
  const last = logs[0]
  const okRate = logs.filter((l) => l.status !== 'failed').length / logs.length
  const s = getSettingsSync()
  return {
    lastSync: last.at,
    nextSync: new Date(
      new Date(last.at).getTime() + (s.schedule === 'hourly' ? 60 : 24 * 60) * 60000,
    ).toISOString(),
    health: okRate > 0.9 ? ('healthy' as const) : okRate > 0.7 ? ('degraded' as const) : ('failing' as const),
    confidence: Date.now() - new Date(last.at).getTime() < 3 * 3600000 ? ('high' as const) : ('medium' as const),
    records: last.records,
  }
}

export const getSyncStatus = () => delay(() => syncStatusSync(), 'sync-status')
export const getSyncStatusSync = syncStatusSync

interface BackendIngestStatusRow {
  id: string
  source_file?: string | null
  status: string
  total_rows: number
  accepted_rows: number
  rejected_rows: number
  created_at: string
}

interface BackendMatchReview {
  id: string
  raw_name: string
  candidates?: { medicine_id: string; score: number }[] | null
  status: string
}

export async function getSyncPage() {
  await hydrateCatalog()
  try {
    const pid = await resolvePharmacyId()
    const [logsRes, matchesRes, settings] = await Promise.all([
      apiFetch<BackendIngestStatusRow[]>(
        `/api/v1/ingest/status/pharmacy/${encodeURIComponent(pid)}?limit=20`,
        { auth: 'pharmacy' },
      ),
      apiFetch<BackendMatchReview[]>(
        `/api/v1/medicines/match-review?pharmacy_id=${encodeURIComponent(pid)}&status=`,
        { auth: 'pharmacy' },
      ),
      getSettings(),
    ])

    const logs: SyncLog[] = logsRes.length
      ? logsRes.map((r) => ({
          id: r.id,
          at: r.created_at,
          records: r.accepted_rows || r.total_rows,
          errors: r.rejected_rows,
          durationSec: 2,
          status:
            r.status === 'FAILED' ? 'failed' : r.status === 'PARTIAL' ? 'partial' : 'success',
        }))
      : SYNC_LOGS

    const last = logs[0]
    const status = {
      lastSync: last.at,
      nextSync: new Date(
        new Date(last.at).getTime() + (settings.schedule === 'hourly' ? 60 : 24 * 60) * 60000,
      ).toISOString(),
      health: last.status === 'failed' ? ('failing' as const) : last.status === 'partial' ? ('degraded' as const) : ('healthy' as const),
      confidence: Date.now() - new Date(last.at).getTime() < 3 * 3600000 ? ('high' as const) : ('medium' as const),
      records: last.records,
    }
    cachedSyncStatus = status

    const matches = matchesRes.map((m) => {
      const top = m.candidates?.[0]
      const medId = top?.medicine_id || 'm01'
      const score = top?.score ? (top.score > 1 ? top.score / 100 : top.score) : 0.85
      const st: 'pending' | 'confirmed' = m.status === 'CONFIRMED' ? 'confirmed' : 'pending'
      return {
        id: m.id,
        localName: m.raw_name,
        suggestedId: medId,
        score,
        status: st,
        medicine: medicineById(medId),
      }
    })

    const liveErrors = logsRes.flatMap((r) =>
      ((r as { errors?: { row_id?: string; reason?: string; message?: string }[] }).errors ?? []).map(
        (e, idx) => ({
          id: `${r.id}-${idx}`,
          row: Number(e.row_id) || idx + 1,
          raw: e.reason || e.message || 'Invalid row',
          reason: e.reason || e.message || 'Rejected during import',
        }),
      ),
    )

    return {
      status,
      logs,
      errors: liveErrors,
      matches,
      settings,
    }
  } catch (err) {
    if (!isOfflineNetworkErr(err)) throw err
    return delay(() => {
      const matches = load<MedicineMatch[]>(KEYS.matches, SEED_MATCHES)
      return {
        status: syncStatusSync(),
        logs: load<SyncLog[]>(KEYS.syncLogs, SYNC_LOGS),
        errors: SYNC_ERRORS,
        matches: matches.map((m) => ({ ...m, medicine: medicineById(m.suggestedId) })),
        settings: getSettingsSync(),
      }
    }, 'sync-page')
  }
}

export async function runSync(): Promise<SyncLog> {
  try {
    const pid = await resolvePharmacyId()
    const log = await apiFetch<SyncLog>('/api/v1/ingest/sync-now', {
      method: 'POST',
      auth: 'pharmacy',
      body: JSON.stringify({ pharmacy_id: pid }),
    })
    return log
  } catch (err) {
    if (!isOfflineNetworkErr(err)) throw err
    const log: SyncLog = {
      id: uid('sy'),
      at: nowIso(),
      records: 1180 + (Date.now() % 90),
      errors: 0,
      durationSec: 21,
      status: 'success',
    }
    update<SyncLog[]>(KEYS.syncLogs, SYNC_LOGS, (cur) => [log, ...cur].slice(0, 30))
    return log
  }
}

export async function confirmMatch(id: string, medicineId?: string) {
  try {
    const targetMedId = medicineId ?? SEED_MATCHES.find((m) => m.id === id)?.suggestedId ?? 'm01'
    return await apiFetch(`/api/v1/medicines/match-review/${encodeURIComponent(id)}/confirm`, {
      method: 'POST',
      auth: 'pharmacy',
      body: JSON.stringify({ medicine_id: targetMedId, save_alias: true }),
    })
  } catch (err) {
    if (!isOfflineNetworkErr(err)) throw err
    return update<MedicineMatch[]>(KEYS.matches, SEED_MATCHES, (cur) =>
      cur.map((m) =>
        m.id === id ? { ...m, status: 'confirmed', suggestedId: medicineId ?? m.suggestedId } : m,
      ),
    )
  }
}

/* ───────────────────────── Global search ───────────────────────── */

export function searchMedicinesSync(q: string, limit = 6) {
  const s = q.trim().toLowerCase()
  if (!s) return []
  return MEDICINES.filter(
    (m) => m.brand.toLowerCase().includes(s) || m.salt.toLowerCase().includes(s),
  ).slice(0, limit)
}

export { MEDICINES, medicineById, SELF, SUPPLIERS, supplierById, sumLast, TODAY, currentBatches, distFromSelf }
