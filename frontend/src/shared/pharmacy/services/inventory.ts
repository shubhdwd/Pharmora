/**
 * Synchronous derivations over mock data + persisted user actions. The async
 * service functions in api.ts wrap these with a network-like delay.
 */
import { MEDICINES, medicineById } from '../mock/medicines'
import { DAY, TODAY, salesHistory, sumLast } from '../mock/sales'
import { SEED_SEARCH_EVENTS } from '../mock/seed'
import { BATCHES, isDeadStock as dead, supplierById, supplierFor } from '../mock/stock'
import type { Alert, AlertState, InventoryRow, MoverType, SearchEvent, StockBatch, StockStatus } from '../types'
import { computeForecast, expiryRisk } from './forecast'
import { KEYS, load } from './storage'

export const isDeadStock = dead

export function currentBatches(medicineId?: string): StockBatch[] {
  const adj = load<Record<string, number>>(KEYS.adjustments, {})
  const added = load<StockBatch[]>(KEYS.addedBatches, [])
  return [...BATCHES, ...added]
    .filter((b) => !medicineId || b.medicineId === medicineId)
    .map((b) => (adj[b.id] != null ? { ...b, quantity: adj[b.id] } : b))
    .filter((b) => b.quantity > 0)
}

export function searchEvents(): SearchEvent[] {
  return [...SEED_SEARCH_EVENTS, ...load<SearchEvent[]>(KEYS.searchEvents, [])]
}

export function unmetLast30(medicineId: string) {
  const since = Date.now() - 30 * DAY
  return searchEvents().filter((e) => e.medicineId === medicineId && !e.found && new Date(e.at).getTime() >= since).length
}

export const leadDaysFor = (medicineId: string) => supplierById(supplierFor(medicineId)).leadDays

export function forecastFor(medicineId: string, horizon: 7 | 30 = 7) {
  const qty = currentBatches(medicineId).reduce((n, b) => n + b.quantity, 0)
  const markedOut = load<Record<string, boolean>>(KEYS.availability, {})[medicineId]
  return computeForecast(medicineId, horizon, markedOut ? 0 : qty, leadDaysFor(medicineId), unmetLast30(medicineId))
}

export function buildRow(medicineId: string): InventoryRow {
  const medicine = medicineById(medicineId)
  const batches = currentBatches(medicineId).sort((a, b) => a.expiry.localeCompare(b.expiry))
  const markedOut = !!load<Record<string, boolean>>(KEYS.availability, {})[medicineId]
  const totalQty = batches.reduce((n, b) => n + b.quantity, 0)
  const sales = salesHistory(medicineId)
  const sales30 = sumLast(sales, 30)
  const mover: MoverType = sumLast(sales, 90) === 0 ? 'dead' : sales30 >= 240 ? 'fast' : 'slow'
  const f = forecastFor(medicineId, 7)
  const daysOfCover = markedOut ? 0 : f.daysOfCover
  const status: StockStatus =
    markedOut || totalQty === 0 ? 'out' : daysOfCover != null && daysOfCover < leadDaysFor(medicineId) + 4 ? 'low' : 'in_stock'
  return { medicine, batches, totalQty, nearestExpiry: batches[0]?.expiry ?? null, daysOfCover, status, sales30, mover, markedOut }
}

export const allRows = () => MEDICINES.map((m) => buildRow(m.id))

const RISK_SCORE = { high: 3, medium: 2, low: 1 }

/** Shortage + expiry alerts, ranked: risk, then critical medicines, then urgency. */
export function buildAlerts(): (Alert & { state: AlertState })[] {
  const states = load<Record<string, { state: AlertState; until?: string }>>(KEYS.alertStates, {})
  const updatedAt = new Date(Date.now() - 10 * 60000).toISOString()
  const out: Alert[] = []

  for (const m of MEDICINES) {
    const row = buildRow(m.id)
    if (row.mover === 'dead') continue
    const lead = leadDaysFor(m.id)
    const f = forecastFor(m.id, 7)
    const supplier = supplierById(supplierFor(m.id))
    if (row.status === 'out' || (row.daysOfCover != null && row.daysOfCover < lead + 2)) {
      const cover = row.daysOfCover ?? 0
      const risk = cover < lead ? 'high' : 'medium'
      const effectiveRisk = m.critical && risk === 'medium' ? 'high' : risk
      out.push({
        id: `sh-${m.id}`,
        kind: 'shortage',
        medicineId: m.id,
        risk: effectiveRisk,
        critical: m.critical,
        reason:
          row.status === 'out'
            ? `Out of stock. Predicted demand ${f.expected} units in 7 days; ${supplier.name} delivers in ${lead} days.`
            : `Predicted demand ${f.expected} units in 7 days, stock ${row.totalQty}, ${supplier.name} delivery takes ${lead} days.`,
        action: `Order ${Math.max(1, Math.ceil(f.dailyRate * (lead + 14)) - row.totalQty)} units today${m.critical ? ' — critical medicine' : ''}.`,
        score: RISK_SCORE[effectiveRisk] * 100 + (m.critical ? 50 : 0) + (30 - Math.min(30, cover)),
        confidence: f.confidence,
        updatedAt,
      })
    }
    for (const r of expiryRisk(m.id, row.batches)) {
      if (r.unitsAtRisk < 5 || r.daysToExpiry > 90) continue
      const risk = r.daysToExpiry <= 21 ? 'high' : r.daysToExpiry <= 45 ? 'medium' : 'low'
      out.push({
        id: `ex-${r.batch.id}`,
        kind: 'expiry',
        medicineId: m.id,
        risk,
        critical: m.critical,
        batchNo: r.batch.batchNo,
        unitsAtRisk: r.unitsAtRisk,
        daysToExpiry: r.daysToExpiry,
        reason: `Batch ${r.batch.batchNo}: ${r.batch.quantity} units expire in ${r.daysToExpiry} days, but only about ${r.batch.quantity - r.unitsAtRisk} will sell by then.`,
        action: r.daysToExpiry <= 21 ? 'Return to supplier or clear oldest batches first.' : 'Offer a small discount to move remaining packs.',
        score: RISK_SCORE[risk] * 100 + (90 - r.daysToExpiry),
        confidence: f.confidence,
        updatedAt,
      })
    }
  }

  const now = Date.now()
  return out
    .map((a) => {
      const s = states[a.id]
      const state: AlertState = !s ? 'open' : s.state === 'snoozed' && s.until && new Date(s.until).getTime() < now ? 'open' : s.state
      return { ...a, state }
    })
    .sort((a, b) => b.score - a.score)
}

export const daysUntil = (iso: string) => Math.round((new Date(iso + 'T00:00:00').getTime() - TODAY.getTime()) / DAY)
