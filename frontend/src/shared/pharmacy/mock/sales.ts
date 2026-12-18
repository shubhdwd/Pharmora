import type { Category, SalesRecord } from '../types'
import { MEDICINES, medicineById } from './medicines'

/**
 * 24 months of daily sales per medicine, generated — not stored — from a
 * deterministic formula so every reload shows the same numbers:
 *
 *   units = base × weekday factor × season(category, month) × trend × (1 ± 12% hashed jitter)
 *
 * Fever, flu and antibiotic medicines carry a monsoon bump (Jun–Sep); cold and
 * respiratory medicines a winter bump. Two planted dead-stock items sell nothing
 * for the last 120 days.
 */

export function hash(s: string) {
  let h = 2166136261
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i)
    h = Math.imul(h, 16777619)
  }
  return Math.abs(h)
}

export const DAY = 86400000
export const TODAY = (() => {
  const d = new Date()
  d.setHours(0, 0, 0, 0)
  return d
})()
export const dateKey = (d: Date) => d.toISOString().slice(0, 10)
export const daysFromToday = (n: number) => new Date(TODAY.getTime() + n * DAY)

/** Sun..Sat — Saturdays busiest, Sundays quiet. */
export const WEEKDAY = [0.82, 1.08, 1.04, 1.0, 1.0, 1.06, 1.16]

const MONSOON: Record<number, number> = { 5: 1.15, 6: 1.45, 7: 1.55, 8: 1.3 }
const WINTER: Record<number, number> = { 10: 1.1, 11: 1.22, 0: 1.25, 1: 1.1 }

export function seasonal(category: Category, month: number) {
  if (category === 'Fever & pain' || category === 'Antibiotic') return MONSOON[month] ?? 1
  if (category === 'Cold & flu') return (MONSOON[month] ?? 1) * (WINTER[month] ?? 1)
  if (category === 'Respiratory' || category === 'Allergy') return WINTER[month] ?? 1
  return 1
}

/** Average units/day at a seasonal index of 1. Planted values make the demo scenarios. */
const BASE_OVERRIDE: Record<string, number> = {
  m01: 16, // Dolo 650 — shortage
  m12: 11, // Pan 40 — shortage
  m14: 5, // Azithral 500 — shortage
  m22: 6, // Montair LC — shortage
  m04: 14, // Glycomet 500
  m20: 9, // Telma 40
  m26: 1.3, // Lantus — critical, low
  m40: 1.2, // Crocin suspension — near expiry
  m18: 2.2, // Cetzine — near expiry
  m110: 2.4, // Becosules Z — near expiry
}
export const DEAD_STOCK = ['m109', 'm119'] // Neomercazole 5, Soframycin

export function baseRate(medicineId: string) {
  if (BASE_OVERRIDE[medicineId] != null) return BASE_OVERRIDE[medicineId]
  const h = hash(medicineId + 'base')
  const m = medicineById(medicineId)
  // Chronic and fever medicines sell more than creams and syrups.
  const boost = m.category === 'Fever & pain' || m.category === 'Diabetes' || m.category === 'Cardiac & BP' ? 1.6 : 1
  return Math.round((0.6 + (h % 70) / 10) * boost * 10) / 10
}

const cache = new Map<string, SalesRecord[]>()

/** Daily sales for the 730 days ending yesterday, oldest first. */
export function salesHistory(medicineId: string): SalesRecord[] {
  const hit = cache.get(medicineId)
  if (hit) return hit
  const m = medicineById(medicineId)
  const base = baseRate(medicineId)
  const dead = DEAD_STOCK.includes(medicineId)
  const rows: SalesRecord[] = []
  for (let i = 730; i >= 1; i--) {
    const d = daysFromToday(-i)
    const key = dateKey(d)
    if (dead && i <= 120) {
      rows.push({ date: key, units: 0 })
      continue
    }
    const trend = 1 + ((730 - i) / 365) * 0.08
    const jitter = 1 + (((hash(medicineId + key) % 1000) / 1000) * 0.24 - 0.12)
    const units = base * WEEKDAY[d.getDay()] * seasonal(m.category, d.getMonth()) * trend * jitter
    rows.push({ date: key, units: Math.max(0, Math.round(units)) })
  }
  cache.set(medicineId, rows)
  return rows
}

export const sumLast = (rows: SalesRecord[], days: number) =>
  rows.slice(-days).reduce((n, r) => n + r.units, 0)

export const ALL_IDS = MEDICINES.map((m) => m.id)
