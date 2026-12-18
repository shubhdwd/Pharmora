/**
 * MediFind Pharmacy service layer. Every screen talks to the "backend" only
 * through these async functions, which resolve mock data after a 400–900 ms
 * delay. Swapping in a real API means replacing the bodies here, nothing else.
 */
import { distanceKm } from '../../medifind/lib/geo'
import { MEDICINES, medicineById } from '../mock/medicines'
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
import { NEARBY, SELF, SUPPLIERS, pharmacyById, supplierById, supplierFor, unitCost } from '../mock/stock'
import type {
  AlertState,
  MedicineMatch,
  RequestStatus,
  Reservation,
  ReservationState,
  ReorderSuggestion,
  Settings,
  StockBatch,
  StockRequest,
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
    setTimeout(() => resolve(typeof value === 'function' ? (value as () => T)() : value), 400 + (hash(key) % 500)),
  )

const nowIso = () => new Date().toISOString()
const uid = (p: string) => `${p}-${Date.now().toString(36)}${Math.floor(Math.random() * 1e4).toString(36)}`

/* ───────────────────────── Session & onboarding ───────────────────────── */

export interface Session {
  email?: string
  phone?: string
  onboarded: boolean
}
export const getSession = () => load<Session | null>(KEYS.session, null)
export const sendOtp = (_email: string) => delay({ ok: true }, 'otp')
export const verifyOtp = (email: string, otp: string) =>
  delay(() => {
    const ok = otp === '123456'
    if (ok) save(KEYS.session, { email, onboarded: getSession()?.onboarded ?? false })
    return { ok }
  }, 'verify')
export const signOut = () => save(KEYS.session, null)

export const getSettings = () => delay(() => ({ ...DEFAULT_SETTINGS, ...load<Partial<Settings>>(KEYS.settings, {}) }), 'settings')
export const getSettingsSync = (): Settings => ({ ...DEFAULT_SETTINGS, ...load<Partial<Settings>>(KEYS.settings, {}) })
export const saveSettings = (patch: Partial<Settings>) =>
  delay(() => update<Partial<Settings>>(KEYS.settings, {}, (cur) => ({ ...cur, ...patch })), 'save-settings')

export const completeOnboarding = (patch: Partial<Settings>) =>
  delay(() => {
    update<Partial<Settings>>(KEYS.settings, {}, (cur) => ({ ...cur, ...patch }))
    update<Session | null>(KEYS.session, null, (s) => ({ phone: s?.phone ?? '', onboarded: true }))
    return { ok: true }
  }, 'onboard')

/** First-sync summary shown after onboarding. */
export const FIRST_SYNC_SUMMARY = { medicines: 412, batches: 1238, autoMatched: 17, needReview: 5 }

export const disconnectAndDelete = () =>
  delay(() => {
    clearPharmacyData()
    return { ok: true }
  }, 'delete')

/* ───────────────────────── Overview ───────────────────────── */

export function getOverview() {
  return delay(() => {
    const rows = allRows()
    const alerts = buildAlerts().filter((a) => a.state === 'open')
    const reservations = reservationsSync()
    const fast = [...rows].sort((a, b) => b.sales30 - a.sales30).slice(0, 5)
    const forecastSeries = Array.from({ length: 7 }, (_, i) => {
      const d = daysFromToday(i)
      const point: Record<string, number | string> = { day: d.toLocaleDateString('en-IN', { weekday: 'short' }) }
      fast.forEach((r) => (point[r.medicine.brand] = Math.round(projectDaily(r.medicine.id, 1, 1, i)[0])))
      return point
    })
    const listings = load<SurplusListing[]>(KEYS.myListings, SEED_MY_LISTINGS)
    const handed = requestsSync().filter((r) => r.status === 'handed_over')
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
        wastageAvoidedRs: 8640 + handed.length * 420 + listings.length * 180,
      },
      alerts: alerts.slice(0, 5).map((a) => ({ ...a, medicine: medicineById(a.medicineId) })),
      fastMovers: fast.map((r) => r.medicine.brand),
      forecastSeries,
      unmet: unmetSync().slice(0, 4),
      sync: syncStatusSync(),
    }
  }, 'overview')
}

/* ───────────────────────── Inventory ───────────────────────── */

export const getInventory = () => delay(() => allRows(), 'inventory')

export function getMedicineDetail(medicineId: string) {
  return delay(() => {
    const row = buildRow(medicineId)
    const sales = salesHistory(medicineId).slice(-30).map((r) => ({ date: r.date.slice(5), units: r.units }))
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

export const setAvailability = (medicineId: string, out: boolean) =>
  delay(() => update<Record<string, boolean>>(KEYS.availability, {}, (cur) => ({ ...cur, [medicineId]: out })), 'avail')

export const adjustQuantity = (batchId: string, qty: number) =>
  delay(() => update<Record<string, number>>(KEYS.adjustments, {}, (cur) => ({ ...cur, [batchId]: Math.max(0, qty) })), 'adjust')

export const addStock = (b: Omit<StockBatch, 'id'>) =>
  delay(() => {
    const batch = { ...b, id: uid('add') }
    update<StockBatch[]>(KEYS.addedBatches, [], (cur) => [...cur, batch])
    update<Record<string, boolean>>(KEYS.availability, {}, (cur) => ({ ...cur, [b.medicineId]: false }))
    return batch
  }, 'add-stock')

/** Bulk-import stock batches parsed from a CSV session and record a sync log. */
export const importCsvStock = (batches: Omit<StockBatch, 'id'>[]) =>
  delay(() => {
    const created: StockBatch[] = batches.map((b, i) => ({ ...b, id: uid(`csv${i}`) }))
    update<StockBatch[]>(KEYS.addedBatches, [], (cur) => [...cur, ...created])
    update<Record<string, boolean>>(KEYS.availability, {}, (cur) => {
      const next = { ...cur }
      for (const b of created) next[b.medicineId] = false
      return next
    })
    const log: SyncLog = { id: uid('sy'), at: nowIso(), records: created.length, errors: 0, durationSec: 1, status: 'success' }
    update<SyncLog[]>(KEYS.syncLogs, SYNC_LOGS, (cur) => [log, ...cur].slice(0, 30))
    return created
  }, 'import-csv')

/** Barcode scan simulation: always "reads" one of a few common packs. */
export const scanBarcode = () =>
  delay(() => {
    const pick = ['m01', 'm12', 'm20', 'm04'][Math.floor(Date.now() / 1000) % 4]
    return { code: '8901' + hash(pick).toString().slice(0, 9), medicine: medicineById(pick), batchNo: 'SC' + (hash(pick) % 9000 + 1000) }
  }, 'scan')

export const addToReorder = (medicineId: string) =>
  delay(() => update<string[]>(KEYS.reorderExtra, [], (cur) => (cur.includes(medicineId) ? cur : [...cur, medicineId])), 'reorder-add')

/* ───────────────────────── Forecast ───────────────────────── */

export function getForecastList(horizon: 7 | 30) {
  return delay(
    () =>
      allRows()
        .filter((r) => r.mover !== 'dead')
        .map((r) => ({ row: r, forecast: forecastFor(r.medicine.id, horizon) }))
        .sort((a, b) => (a.forecast.daysOfCover ?? 999) - (b.forecast.daysOfCover ?? 999)),
    'flist' + horizon,
  )
}

export function getForecastDetail(medicineId: string, horizon: 7 | 30) {
  return delay(() => {
    const history = salesHistory(medicineId).slice(-42)
    const model = fit(medicineId)
    const lift = 1 + Math.min(0.15, unmetLast30(medicineId) * 0.01)
    const proj = projectDaily(medicineId, horizon, lift, 0, model)
    const band = 1.28 * model.spread * model.trend
    const series = [
      ...history.map((r) => ({ date: r.date.slice(5), actual: r.units as number | null, forecast: null as number | null, range: null as [number, number] | null })),
      ...proj.map((v, i) => ({
        date: dateKey(daysFromToday(i)).slice(5),
        actual: null,
        forecast: Math.round(v * 10) / 10,
        range: [Math.max(0, Math.round((v - band) * 10) / 10), Math.round((v + band) * 10) / 10] as [number, number],
      })),
    ]
    const row = buildRow(medicineId)
    return {
      row,
      series,
      forecast: computeForecast(medicineId, horizon, row.markedOut ? 0 : row.totalQty, leadDaysFor(medicineId), unmetLast30(medicineId)),
      backtest: backtest(medicineId),
    }
  }, 'fdetail' + medicineId + horizon)
}

/* ───────────────────────── Alerts ───────────────────────── */

export const getAlerts = () => delay(() => buildAlerts().map((a) => ({ ...a, medicine: medicineById(a.medicineId) })), 'alerts')
export const getAlertsSync = () => buildAlerts()

export const setAlertState = (id: string, state: AlertState, snoozeDays = 3) =>
  delay(
    () =>
      update<Record<string, { state: AlertState; until?: string }>>(KEYS.alertStates, {}, (cur) => ({
        ...cur,
        [id]: state === 'snoozed' ? { state, until: new Date(Date.now() + snoozeDays * DAY).toISOString() } : { state },
      })),
    'alert-state',
  )

/* ───────────────────────── Reorder ───────────────────────── */

type Order = { qty: number; at: string; expectedDelivery: string }

export function reorderSync(): ReorderSuggestion[] {
  const extra = load<string[]>(KEYS.reorderExtra, [])
  const qtyOverride = load<Record<string, number>>(KEYS.reorderQty, {})
  const orders = load<Record<string, Order>>(KEYS.orders, {})
  const shortageIds = buildAlerts()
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

export const getReorder = () => delay(() => ({ items: reorderSync(), suppliers: SUPPLIERS }), 'reorder')
export const setReorderQty = (medicineId: string, qty: number) =>
  update<Record<string, number>>(KEYS.reorderQty, {}, (cur) => ({ ...cur, [medicineId]: Math.max(0, qty) }))

export const markOrdered = (items: { medicineId: string; qty: number }[]) =>
  delay(
    () =>
      update<Record<string, Order>>(KEYS.orders, {}, (cur) => {
        const next = { ...cur }
        items.forEach(({ medicineId, qty }) => {
          next[medicineId] = {
            qty,
            at: nowIso(),
            expectedDelivery: dateKey(daysFromToday(leadDaysFor(medicineId))),
          }
        })
        return next
      }),
    'mark-ordered',
  )

export const removeFromReorder = (medicineId: string) =>
  delay(() => {
    update<string[]>(KEYS.reorderExtra, [], (cur) => cur.filter((x) => x !== medicineId))
    update<Record<string, Order>>(KEYS.orders, {}, (cur) => {
      const { [medicineId]: _, ...rest } = cur
      return rest
    })
  }, 'reorder-rm')

/* ───────────────────────── Surplus & requests ───────────────────────── */

const distFromSelf = (pharmacyId: string) => Math.round(distanceKm(SELF, pharmacyById(pharmacyId)) * 10) / 10

function requestsSync(): StockRequest[] {
  return load<StockRequest[]>(KEYS.requests, SEED_REQUESTS)
}

export function getSurplus() {
  return delay(() => {
    const mine = load<SurplusListing[]>(KEYS.myListings, SEED_MY_LISTINGS)
    const requests = requestsSync()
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
        .map((r) => ({ ...r, medicine: medicineById(r.medicineId), pharmacy: pharmacyById(r.pharmacyId), distanceKm: distFromSelf(r.pharmacyId) }))
        .sort((a, b) => b.createdAt.localeCompare(a.createdAt)),
      impact: {
        units: IMPACT_BASELINE.units + handed.reduce((n, r) => n + r.quantity, 0),
        valueRs: IMPACT_BASELINE.valueRs + handed.reduce((n, r) => n + r.quantity * unitCost(r.medicineId), 0),
      },
      suggestions: buildAlerts()
        .filter((a) => a.kind === 'expiry' && a.state !== 'dismissed')
        .slice(0, 4)
        .map((a) => ({ ...a, medicine: medicineById(a.medicineId) })),
    }
  }, 'surplus')
}

export const createListing = (l: Omit<SurplusListing, 'id' | 'pharmacyId' | 'createdAt'>) =>
  delay(
    () => update<SurplusListing[]>(KEYS.myListings, SEED_MY_LISTINGS, (cur) => [{ ...l, id: uid('sl'), pharmacyId: SELF.id, createdAt: nowIso() }, ...cur]),
    'listing',
  )

export const removeListing = (id: string) =>
  delay(() => update<SurplusListing[]>(KEYS.myListings, SEED_MY_LISTINGS, (cur) => cur.filter((l) => l.id !== id)), 'listing-rm')

export const requestListing = (listingId: string, quantity: number) =>
  delay(() => {
    const l = NEARBY_LISTINGS.find((x) => x.id === listingId)!
    const at = nowIso()
    return update<StockRequest[]>(KEYS.requests, SEED_REQUESTS, (cur) => [
      { id: uid('rq'), direction: 'sent', listingId, medicineId: l.medicineId, quantity, pharmacyId: l.pharmacyId, status: 'requested', createdAt: at, history: { requested: at } },
      ...cur,
    ])
  }, 'request')

export const respondRequest = (id: string, status: RequestStatus) =>
  delay(
    () =>
      update<StockRequest[]>(KEYS.requests, SEED_REQUESTS, (cur) =>
        cur.map((r) => (r.id === id ? { ...r, status, history: { ...r.history, [status]: nowIso() } } : r)),
      ),
    'respond',
  )

/* ───────────────────────── Reservations ───────────────────────── */

type PatientHold = {
  id: string
  pharmacyId: string
  items: { medicineId: string; name: string }[]
  pickupWindowMins: number
  createdAt: string
  status: string
}

/**
 * Seeded reservations plus every hold placed in the MediFind patient app (read
 * from the shared `medifind.reservations` key). In this demo the dashboard plays
 * the pharmacy for every hold, so a hold placed anywhere in the patient app
 * lands here.
 */
function reservationsSync(): Reservation[] {
  const decisions = load<Record<string, { status: ReservationState; reason?: string }>>(KEYS.reservationDecisions, {})
  const fromApp = load<PatientHold[]>(KEYS.reservations, [])
    .filter((h) => !h.id.startsWith('res-seed-'))
    .map<Reservation>((h) => ({
      id: h.id,
      patientCode: `Patient #${(hash(h.id) % 9000) + 1000}`,
      items: h.items,
      pickupWindowMins: h.pickupWindowMins,
      createdAt: h.createdAt,
      status: (h.status === 'cancelled' ? 'cancelled' : h.status === 'expired' ? 'expired' : 'requested') as ReservationState,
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

export const getReservations = () =>
  delay(
    () =>
      reservationsSync().map((r) => ({
        ...r,
        lines: r.items.map((i) => {
          const row = buildRow(i.medicineId)
          return { ...i, inStock: row.status !== 'out', qtyOnHand: row.totalQty }
        }),
      })),
    'reservations',
  )
export const pendingReservationCount = () => reservationsSync().filter((r) => r.status === 'requested').length

export const decideReservation = (id: string, status: ReservationState, reason?: string) =>
  delay(
    () =>
      update<Record<string, { status: ReservationState; reason?: string }>>(KEYS.reservationDecisions, {}, (cur) => ({
        ...cur,
        [id]: { status, reason },
      })),
    'decide',
  )

/* ───────────────────────── Unmet demand ───────────────────────── */

function unmetSync() {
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

export const getUnmetDemand = () =>
  delay(() => ({ items: unmetSync(), feedback: FEEDBACK_STATS, radiusKm: 3 }), 'unmet')

/* ───────────────────────── Area map ───────────────────────── */

export function getAreaMap(medicineId: string | null) {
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
      .map((m) => ({ medicine: m, outAt: NEARBY.filter((p) => nearbyStatus(p.id, m.id) === 'out').length }))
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

/* ───────────────────────── Data sync ───────────────────────── */

function syncStatusSync() {
  const logs = load<SyncLog[]>(KEYS.syncLogs, SYNC_LOGS)
  const last = logs[0]
  const okRate = logs.filter((l) => l.status !== 'failed').length / logs.length
  const s = getSettingsSync()
  return {
    lastSync: last.at,
    nextSync: new Date(new Date(last.at).getTime() + (s.schedule === 'hourly' ? 60 : 24 * 60) * 60000).toISOString(),
    health: okRate > 0.9 ? ('healthy' as const) : okRate > 0.7 ? ('degraded' as const) : ('failing' as const),
    confidence: Date.now() - new Date(last.at).getTime() < 3 * 3600000 ? ('high' as const) : ('medium' as const),
    records: last.records,
  }
}

export const getSyncStatus = () => delay(() => syncStatusSync(), 'sync-status')
export const getSyncStatusSync = syncStatusSync

export function getSyncPage() {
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

export const runSync = () =>
  delay(() => {
    const log: SyncLog = { id: uid('sy'), at: nowIso(), records: 1180 + (Date.now() % 90), errors: 0, durationSec: 21, status: 'success' }
    update<SyncLog[]>(KEYS.syncLogs, SYNC_LOGS, (cur) => [log, ...cur].slice(0, 30))
    return log
  }, 'run-sync-long')

export const confirmMatch = (id: string, medicineId?: string) =>
  delay(
    () =>
      update<MedicineMatch[]>(KEYS.matches, SEED_MATCHES, (cur) =>
        cur.map((m) => (m.id === id ? { ...m, status: 'confirmed', suggestedId: medicineId ?? m.suggestedId } : m)),
      ),
    'match',
  )

/* ───────────────────────── Global search ───────────────────────── */

export function searchMedicinesSync(q: string, limit = 6) {
  const s = q.trim().toLowerCase()
  if (!s) return []
  return MEDICINES.filter((m) => m.brand.toLowerCase().includes(s) || m.salt.toLowerCase().includes(s)).slice(0, limit)
}

export { MEDICINES, medicineById, SELF, SUPPLIERS, supplierById, sumLast, TODAY, currentBatches, distFromSelf }
