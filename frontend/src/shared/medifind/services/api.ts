/**
 * MediFind service layer.
 *
 * Every function here is async and returns mock data after a short delay, so the
 * UI's loading states are real. To connect a backend, replace each body with a
 * fetch() to the matching endpoint (suggested paths in the comments) and keep
 * the return types — no component imports from /mock directly except via here.
 */
import { fuzzySearch } from '../lib/fuzzy'
import { distanceKm, isOpenNow } from '../lib/geo'
import { MEDICINES, medicineById } from '../mock/medicines'
import { PHARMACIES } from '../mock/pharmacies'
import { PRESCRIPTIONS } from '../mock/prescriptions'
import { STOCK, confidenceFor } from '../mock/stock'
import type {
  Confidence,
  Feedback,
  Medicine,
  PharmacyMatch,
  Prescription,
  StockEntry,
  SubstituteResult,
} from '../types'

export type LatLng = { lat: number; lng: number }

// ---------------------------------------------------------------------------
// Network simulation — lets screens demonstrate error/offline states.
// ---------------------------------------------------------------------------
export type NetworkMode = 'ok' | 'error' | 'offline'
let networkMode: NetworkMode = 'ok'
export const setNetworkMode = (m: NetworkMode) => {
  networkMode = m
}

export class ApiError extends Error {
  constructor(public kind: 'error' | 'offline', message: string) {
    super(message)
  }
}

const delay = <T,>(value: T, ms = 450 + Math.random() * 350): Promise<T> =>
  new Promise((resolve, reject) =>
    setTimeout(() => {
      if (networkMode === 'offline') reject(new ApiError('offline', 'You are offline'))
      else if (networkMode === 'error') reject(new ApiError('error', 'Something went wrong'))
      else resolve(structuredClone(value))
    }, ms),
  )

// ---------------------------------------------------------------------------
// Medicines
// ---------------------------------------------------------------------------

/** GET /medicines/search?q= */
export const searchMedicines = (q: string) => delay(fuzzySearch(q, MEDICINES), 180)

/** Synchronous variant for instant auto-suggest while typing. */
export const suggestMedicines = (q: string) => fuzzySearch(q, MEDICINES, 6)

/** GET /medicines?critical=true */
export const getCriticalMedicines = () => delay(MEDICINES.filter((m) => m.critical), 250)

/** GET /medicines/:id */
export const getMedicine = (id: string) => delay(medicineById(id))

// ---------------------------------------------------------------------------
// Prescriptions — digital only (PDF, QR, prescription ID). No OCR of photos.
// ---------------------------------------------------------------------------

/**
 * POST /prescriptions/resolve
 * Mock: an ID matching a sample returns it; anything else (file, QR, unknown ID)
 * maps deterministically onto one of the three samples.
 */
export function loadPrescription(input: { id?: string; fileName?: string; qr?: string }) {
  const key = (input.id ?? input.fileName ?? input.qr ?? '').trim().toUpperCase()
  const exact = PRESCRIPTIONS.find((p) => p.id === key)
  const idx = [...key].reduce((n, c) => n + c.charCodeAt(0), 0) % PRESCRIPTIONS.length
  return delay<Prescription>(exact ?? PRESCRIPTIONS[idx], 900)
}

// ---------------------------------------------------------------------------
// Pharmacies & stock
// ---------------------------------------------------------------------------

export type SortBy = 'best' | 'distance' | 'confidence'
export interface PharmacyFilters {
  openNow?: boolean
  hasAll?: boolean
  radiusKm?: 1 | 3 | 5 | null
  sortBy?: SortBy
}

const CONF_RANK: Record<Confidence, number> = { high: 3, medium: 2, low: 1 }

function stockFor(pharmacyId: string, medicineId: string): StockEntry | null {
  const s = STOCK.find((e) => e.pharmacyId === pharmacyId && e.medicineId === medicineId)
  // Recompute confidence at read time — it decays as the sync ages.
  return s ? { ...s, confidence: confidenceFor(s.lastSynced) } : null
}

function buildMatch(pharmacyId: string, medicineIds: string[], origin: LatLng): PharmacyMatch {
  const pharmacy = PHARMACIES.find((p) => p.id === pharmacyId)!
  const items = medicineIds.map((id) => ({
    medicineId: id,
    name: medicineById(id)?.brand ?? id,
    stock: stockFor(pharmacyId, id),
  }))
  const availableCount = items.filter((i) => i.stock && i.stock.status !== 'out').length
  const confidences = items.map((i) => i.stock?.confidence ?? 'low')
  const confidence = confidences.reduce<Confidence>((w, c) => (CONF_RANK[c] < CONF_RANK[w] ? c : w), 'high')
  const lastSynced = items
    .map((i) => i.stock?.lastSynced ?? new Date(0).toISOString())
    .sort()
    .reverse()[0]
  const d = distanceKm(origin, pharmacy)
  const isOpen = isOpenNow(pharmacy)
  // Best match: coverage dominates, then distance, then freshness, open beats closed.
  const coverage = medicineIds.length ? availableCount / medicineIds.length : 0
  const score = coverage * 100 - d * 6 + CONF_RANK[confidence] * 3 + (isOpen ? 10 : 0)
  return { pharmacy, distanceKm: d, isOpen, items, availableCount, totalCount: medicineIds.length, confidence, lastSynced, score }
}

/** GET /pharmacies/search?medicines=…&lat=…&lng=… */
export function findPharmacies(medicineIds: string[], origin: LatLng, filters: PharmacyFilters = {}) {
  let rows = PHARMACIES.map((p) => buildMatch(p.id, medicineIds, origin))
  // A pharmacy with none of the items is not a result.
  rows = rows.filter((r) => r.availableCount > 0)
  if (filters.openNow) rows = rows.filter((r) => r.isOpen)
  if (filters.hasAll) rows = rows.filter((r) => r.availableCount === r.totalCount)
  if (filters.radiusKm) rows = rows.filter((r) => r.distanceKm <= filters.radiusKm!)
  const sortBy = filters.sortBy ?? 'best'
  rows.sort((a, b) =>
    sortBy === 'distance'
      ? a.distanceKm - b.distanceKm
      : sortBy === 'confidence'
        ? CONF_RANK[b.confidence] - CONF_RANK[a.confidence] || a.distanceKm - b.distanceKm
        : b.score - a.score,
  )
  return delay(rows, 800)
}

/** GET /pharmacies/:id?medicines=… */
export function getPharmacy(pharmacyId: string, medicineIds: string[], origin: LatLng) {
  if (!PHARMACIES.some((p) => p.id === pharmacyId)) return delay(null)
  return delay(buildMatch(pharmacyId, medicineIds, origin))
}

/**
 * GET /pharmacies/best?medicines=…
 * The single pharmacy covering the most items, plus — for each item it lacks —
 * the nearest other pharmacies that have it.
 */
export async function getBestPharmacy(medicineIds: string[], origin: LatLng) {
  const all = PHARMACIES.map((p) => buildMatch(p.id, medicineIds, origin))
  const best = [...all].sort((a, b) => b.availableCount - a.availableCount || b.score - a.score)[0]
  const missing = best.items
    .filter((i) => !i.stock || i.stock.status === 'out')
    .map((i) => ({
      medicineId: i.medicineId,
      name: i.name,
      elsewhere: all
        .filter((r) => r.pharmacy.id !== best.pharmacy.id)
        .map((r) => ({ match: r, stock: r.items.find((x) => x.medicineId === i.medicineId)!.stock }))
        .filter((r) => r.stock && r.stock.status !== 'out')
        .sort((a, b) => a.match.distanceKm - b.match.distanceKm)
        .slice(0, 2),
    }))
  return delay({ best, missing }, 700)
}

/** GET /pharmacies/emergency — open now, sorted by distance, for critical medicines. */
export function findEmergency(medicineId: string | null, origin: LatLng) {
  const ids = medicineId ? [medicineId] : []
  let rows = PHARMACIES.map((p) => buildMatch(p.id, ids, origin)).filter((r) => r.isOpen)
  if (medicineId) rows = rows.filter((r) => r.availableCount > 0)
  rows.sort((a, b) => a.distanceKm - b.distanceKm)
  return delay(rows, 500)
}

// ---------------------------------------------------------------------------
// Substitutes — same salt + strength + form only. Never for restricted categories.
// ---------------------------------------------------------------------------

/** GET /medicines/:id/substitutes */
export function getSubstitutes(medicineId: string, origin: LatLng) {
  const original = medicineById(medicineId)
  if (!original) return delay<SubstituteResult | null>(null)
  if (original.restricted) return delay<SubstituteResult>({ original, restricted: true, options: [] })
  const options = MEDICINES.filter(
    (m) => m.id !== original.id && m.salt === original.salt && m.strength === original.strength && m.form === original.form,
  ).map((medicine) => {
    const inStock = PHARMACIES.filter((p) => {
      const s = stockFor(p.id, medicine.id)
      return s && s.status !== 'out'
    })
    const dists = inStock.map((p) => distanceKm(origin, p)).sort((a, b) => a - b)
    return { medicine, nearbyInStock: inStock.length, nearestKm: dists[0] ?? null }
  })
  return delay<SubstituteResult>({ original, restricted: false, options })
}

/**
 * POST /analytics/substitutes
 * Audit trail of which substitutes were shown and which the user chose to look at.
 * Mock: kept in memory and echoed to the console.
 */
export const substituteLog: { at: string; event: 'shown' | 'chosen'; originalId: string; substituteIds: string[] }[] = []
export function logSubstituteEvent(event: 'shown' | 'chosen', originalId: string, substituteIds: string[]) {
  const entry = { at: new Date().toISOString(), event, originalId, substituteIds }
  substituteLog.push(entry)
  // eslint-disable-next-line no-console
  console.info('[MediFind] substitute', entry)
}

// ---------------------------------------------------------------------------
// Reservations, alerts, feedback — persisted by the store; these simulate the server.
// ---------------------------------------------------------------------------

/** POST /reservations — resolves immediately as "requested". Confirmation arrives later. */
export const requestReservation = () => delay({ ok: true }, 600)

/** POST /reservations/:id/cancel */
export const cancelReservationRequest = () => delay({ ok: true }, 400)

/** POST /alerts, DELETE /alerts/:id */
export const saveAlert = () => delay({ ok: true }, 400)
export const removeAlert = () => delay({ ok: true }, 300)

/** POST /feedback */
export const submitFeedback = (f: Omit<Feedback, 'id' | 'createdAt'>) => delay({ ok: true, ...f }, 400)

/** POST /pharmacies/:id/reports */
export const reportAvailability = (_pharmacyId: string, _medicineId: string, _status: 'in_stock' | 'out') =>
  delay({ ok: true }, 400)

/** POST /auth/otp, POST /auth/verify — mock OTP is 123456. */
export const sendOtp = (_phone: string) => delay({ ok: true }, 700)
export const verifyOtp = (_phone: string, otp: string) => delay({ ok: otp === '123456' }, 700)

/** GET /geo/resolve?q= — area name or 6-digit pincode. */
export function resolveArea(q: string) {
  const known: Record<string, { label: string; lat: number; lng: number }> = {
    '421301': { label: 'Kalyan West, 421301', lat: 19.2403, lng: 73.1305 },
    '421306': { label: 'Kalyan East, 421306', lat: 19.2318, lng: 73.1421 },
    khadakpada: { label: 'Khadakpada, Kalyan', lat: 19.2512, lng: 73.1389 },
  }
  const hit = known[q.trim().toLowerCase()]
  return delay(hit ?? { label: `${q.trim()}, Kalyan`, lat: 19.2403, lng: 73.1305 }, 500)
}

/** Synchronous lookups for data the client already has (names in lists). */
export const pharmacyById = (id: string) => PHARMACIES.find((p) => p.id === id) ?? null
export { medicineById }

export type { Medicine }
