import { PHARMACIES } from '../../medifind/mock/pharmacies'
import type { Pharmacy, StockBatch, Supplier } from '../types'
import { MEDICINES } from './medicines'
import { DEAD_STOCK, baseRate, dateKey, daysFromToday, hash } from './sales'

/** This pharmacy (fictional). */
export const SELF: Pharmacy = {
  id: 'ph-00',
  name: 'Shree Medico',
  address: 'Shop 7, Gandhare Road, Kalyan West',
  area: 'Kalyan West',
  lat: 19.2403,
  lng: 73.1305,
  phone: '+91 98200 11200',
  opensAt: '08:30',
  closesAt: '22:30',
}

/** 11 nearby pharmacies — the same records the patient app lists. */
export const NEARBY: Pharmacy[] = PHARMACIES.slice(0, 11)
export const pharmacyById = (id: string): Pharmacy =>
  (id === SELF.id ? SELF : PHARMACIES.find((p) => p.id === id)) ?? {
    id,
    name: 'Partner Pharmacy',
    address: 'Kalyan Region',
    area: 'Kalyan West',
    lat: 19.2403,
    lng: 73.1305,
    phone: '+91 98200 00000',
    opensAt: '08:30',
    closesAt: '22:30',
  }

export function upsertPharmacySelfCache(patch: Partial<Pharmacy>) {
  Object.assign(SELF, patch)
}

export function upsertNearbyPharmaciesCache(items: Pharmacy[]) {
  for (const item of items) {
    const idx = NEARBY.findIndex((p) => p.id === item.id)
    if (idx >= 0) NEARBY[idx] = { ...NEARBY[idx], ...item }
    else NEARBY.push(item)
    const pIdx = PHARMACIES.findIndex((p) => p.id === item.id)
    if (pIdx >= 0) PHARMACIES[pIdx] = { ...PHARMACIES[pIdx], ...item }
    else PHARMACIES.push(item)
  }
}

export function upsertSuppliersCache(items: Supplier[]) {
  for (const item of items) {
    const idx = SUPPLIERS.findIndex((s) => s.id === item.id)
    if (idx >= 0) SUPPLIERS[idx] = { ...SUPPLIERS[idx], ...item }
    else SUPPLIERS.push(item)
  }
}

export const SUPPLIERS: Supplier[] = [
  { id: 'sup-1', name: 'Kalyan Pharma Distributors', leadDays: 2, phone: '+91 98200 44101' },
  { id: 'sup-2', name: 'Mahalaxmi Medical Agencies', leadDays: 3, phone: '+91 98200 44102' },
  { id: 'sup-3', name: 'Thane District Distributors', leadDays: 5, phone: '+91 98200 44103' },
  { id: 'sup-4', name: 'Bhiwandi Health Supply', leadDays: 4, phone: '+91 98200 44104' },
]
export const supplierById = (id: string): Supplier => SUPPLIERS.find((s) => s.id === id) ?? SUPPLIERS[0]

const SUPPLIER_OVERRIDE: Record<string, string> = { m01: 'sup-3', m14: 'sup-4', m22: 'sup-3', m12: 'sup-4', m26: 'sup-4' }
export const supplierFor = (medicineId: string) =>
  SUPPLIER_OVERRIDE[medicineId] ?? SUPPLIERS[hash(medicineId + 'sup') % 2].id

/** Indicative purchase price per unit (₹), mock. */
export function unitCost(medicineId: string) {
  const m = MEDICINES.find((x) => x.id === medicineId)!
  if (m.form === 'Insulin pen' || m.form === 'Injection') return 420 + (hash(medicineId) % 300)
  if (m.form === 'Inhaler' || m.form === 'Respule') return 140 + (hash(medicineId) % 160)
  return 12 + (hash(medicineId + 'cost') % 140)
}

/**
 * Planted batches create the demo scenarios: 4 shortages, 1 critical insulin
 * running low, 3 batches near expiry, 2 dead-stock items, 2 out of stock.
 * Days are relative to today; quantities are in strips / packs / pens.
 */
const PLANTED: Record<string, [qty: number, expiresInDays: number][]> = {
  m01: [[70, 210]], // Dolo 650 — ~120/week demand vs 70 in stock, 5-day lead
  m14: [[16, 300]], // Azithral 500
  m22: [[22, 260], [6, 120]], // Montair LC
  m12: [[34, 400]], // Pan 40
  m26: [[4, 160]], // Lantus SoloStar — critical
  m40: [[48, 19], [12, 240]], // Crocin suspension — 48 bottles expire in 19 days
  m18: [[140, 31], [40, 380]], // Cetzine — 140 expire in a month
  m110: [[96, 13]], // Becosules Z — 96 expire in 13 days
  m109: [[38, 420]], // Neomercazole — dead stock
  m119: [[26, 300]], // Soframycin — dead stock
  m17: [], // Moxikind-CV — out
  m29: [], // NovoRapid — out
}

function batchNo(medicineId: string, i: number) {
  const h = hash(medicineId + 'b' + i)
  return `${String.fromCharCode(65 + (h % 26))}${String.fromCharCode(65 + ((h >> 5) % 26))}${(h % 9000) + 1000}`
}

export const BATCHES: StockBatch[] = MEDICINES.flatMap((m) => {
  const planted = PLANTED[m.id]
  if (planted) {
    return planted.map(([quantity, days], i) => ({
      id: `${m.id}-b${i}`,
      medicineId: m.id,
      batchNo: batchNo(m.id, i),
      quantity,
      expiry: dateKey(daysFromToday(days)),
    }))
  }
  const h = hash(m.id + 'stock')
  const count = 1 + (h % 3)
  // Enough for 18–75 days of sales, split across batches.
  const coverDays = 18 + (h % 58)
  const total = Math.max(6, Math.round(baseRate(m.id) * coverDays))
  return Array.from({ length: count }, (_, i) => ({
    id: `${m.id}-b${i}`,
    medicineId: m.id,
    batchNo: batchNo(m.id, i),
    quantity: Math.max(2, Math.round((total / count) * (i === 0 ? 0.7 : 1.15))),
    expiry: dateKey(daysFromToday(120 + ((h >> (i * 4)) % 520))),
  }))
})

export const isDeadStock = (id: string) => DEAD_STOCK.includes(id)
