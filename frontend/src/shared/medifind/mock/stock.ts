import type { Confidence, QuantityBand, StockEntry, StockStatus } from '../types'
import { MEDICINES } from './medicines'
import { PHARMACIES } from './pharmacies'

/**
 * Stock is generated deterministically (stable across reloads) from a hash of
 * pharmacy + medicine, then a few hand-written overrides create the scenarios
 * the UI needs to demonstrate: a pharmacy with everything, items that are out
 * everywhere (empty state), restricted items that are scarce.
 */

function hash(s: string) {
  let h = 2166136261
  for (let i = 0; i < s.length; i++) {
    h ^= s.charCodeAt(i)
    h = Math.imul(h, 16777619)
  }
  return Math.abs(h)
}

/** Confidence decays with the age of the last inventory sync. */
export function confidenceFor(lastSynced: string, now = Date.now()): Confidence {
  const mins = (now - new Date(lastSynced).getTime()) / 60000
  if (mins <= 30) return 'high'
  if (mins <= 180) return 'medium'
  return 'low'
}

function bandFor(status: StockStatus, seed: number): QuantityBand {
  if (status === 'out') return 'None'
  if (status === 'low') return 'Few left'
  return seed % 3 === 0 ? '5–10 strips' : '10+ strips'
}

/** Per-pharmacy sync freshness: some pharmacies sync often, others rarely. */
const SYNC_MINUTES: Record<string, number> = {
  'ph-01': 8, 'ph-02': 4, 'ph-03': 22, 'ph-04': 12, 'ph-05': 95, 'ph-06': 6,
  'ph-07': 240, 'ph-08': 40, 'ph-09': 150, 'ph-10': 18, 'ph-11': 70, 'ph-12': 420,
}

type Override = Partial<Record<string, StockStatus>> // pharmacyId → status, '*' for all

const OVERRIDES: Record<string, Override> = {
  // Apollo (24h) carries the full diabetes/BP prescription — the "best pharmacy".
  m04: { 'ph-02': 'in_stock', 'ph-01': 'in_stock', 'ph-03': 'in_stock' },
  m20: { 'ph-02': 'in_stock', 'ph-01': 'in_stock', 'ph-03': 'low' },
  m10: { 'ph-02': 'in_stock', 'ph-01': 'in_stock', 'ph-03': 'in_stock' },
  m37: { 'ph-02': 'in_stock', 'ph-01': 'low', 'ph-03': 'in_stock' },
  m12: { 'ph-02': 'in_stock', 'ph-01': 'in_stock', 'ph-03': 'in_stock' },
  // Lantus is scarce: only two places nearby.
  m26: { '*': 'out', 'ph-02': 'low', 'ph-06': 'in_stock' },
  // Out everywhere — drives the "Not found nearby" state.
  m29: { '*': 'out' },
  m17: { '*': 'out' },
  // Levipil is scarce.
  m30: { '*': 'out', 'ph-04': 'low' },
  // Asthalin widely available.
  m24: { '*': 'in_stock', 'ph-12': 'out' },
}

const NOW = Date.now()

export const STOCK: StockEntry[] = PHARMACIES.flatMap((p) =>
  MEDICINES.map((m) => {
    const seed = hash(p.id + m.id)
    const roll = seed % 100
    let status: StockStatus = roll < 22 ? 'out' : roll < 40 ? 'low' : 'in_stock'
    const o = OVERRIDES[m.id]
    if (o) status = o[p.id] ?? o['*'] ?? status
    // Jitter each item's sync around the pharmacy's usual cadence.
    const mins = Math.max(2, SYNC_MINUTES[p.id] + ((seed >> 4) % 9) - 4)
    const lastSynced = new Date(NOW - mins * 60000).toISOString()
    return {
      pharmacyId: p.id,
      medicineId: m.id,
      status,
      quantityBand: bandFor(status, seed),
      lastSynced,
      confidence: confidenceFor(lastSynced, NOW),
    }
  }),
)
