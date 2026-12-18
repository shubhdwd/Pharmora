/**
 * MediFind service layer connected to the FastAPI backend (/api/v1 & Dev2 endpoints).
 * Preserves exact TypeScript return contracts, networkMode simulation for demos,
 * and automatic graceful fallback when the local backend server is not running.
 */
import { apiFetch, getOrCreateAnonId, HttpError, setPatientToken } from '../../apiClient'
import { fuzzySearch } from '../lib/fuzzy'
import { distanceKm, isOpenNow } from '../lib/geo'
import { MEDICINES, medicineById, upsertMedicinesCache } from '../mock/medicines'
import { normalizeMedicineQuery } from '../i18n/medicineLocale'
import { DEFAULT_LOCATION, PHARMACIES, upsertPharmaciesCache } from '../mock/pharmacies'
import { PRESCRIPTIONS } from '../mock/prescriptions'
import { STOCK, confidenceFor } from '../mock/stock'
import type {
  Alert,
  Confidence,
  DosageForm,
  Feedback,
  Medicine,
  Pharmacy,
  PharmacyMatch,
  Prescription,
  QuantityBand,
  Reservation,
  ReservationStatus,
  StockEntry,
  StockStatus,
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
  constructor(
    public kind: 'error' | 'offline',
    message: string,
  ) {
    super(message)
  }
}

function assertOnline() {
  if (networkMode === 'offline') throw new ApiError('offline', 'You are offline')
  if (networkMode === 'error') throw new ApiError('error', 'Something went wrong')
}

const delay = <T,>(value: T, ms = 250): Promise<T> =>
  new Promise((resolve, reject) =>
    setTimeout(() => {
      if (networkMode === 'offline') reject(new ApiError('offline', 'You are offline'))
      else if (networkMode === 'error') reject(new ApiError('error', 'Something went wrong'))
      else resolve(structuredClone(value))
    }, ms),
  )

function normalizeForm(raw: string | null | undefined): DosageForm {
  const s = (raw ?? 'tablet').trim().toLowerCase()
  if (s.includes('capsule')) return 'Capsule'
  if (s.includes('syrup') || s.includes('suspension') || s.includes('drops')) return 'Syrup'
  if (s.includes('insulin')) return 'Insulin pen'
  if (s.includes('injection')) return 'Injection'
  if (s.includes('inhaler') || s.includes('respule')) return 'Inhaler'
  return 'Tablet'
}

interface BackendMedicine {
  id?: string
  medicine_id?: string
  brand_name: string
  salt_composition: string
  strength: string
  dosage_form: string
  manufacturer?: string | null
  criticality?: string | null
  restricted_substitution: boolean
}

function mapMedicine(m: BackendMedicine): Medicine {
  return {
    id: m.id ?? m.medicine_id ?? '',
    brand: m.brand_name,
    salt: m.salt_composition,
    strength: m.strength,
    form: normalizeForm(m.dosage_form),
    manufacturer: m.manufacturer || 'Generic Pharma',
    restricted: Boolean(m.restricted_substitution),
    critical: (m.criticality || 'NORMAL').toUpperCase() === 'CRITICAL',
  }
}

let catalogHydrated = false
let catalogPromise: Promise<void> | null = null

export async function hydratePatientCatalog(): Promise<void> {
  if (catalogHydrated) return
  if (!catalogPromise) {
    catalogPromise = apiFetch<BackendMedicine[]>('/api/v1/medicines?limit=500')
      .then((rows) => {
        upsertMedicinesCache(rows.map(mapMedicine))
        catalogHydrated = true
      })
      .catch(() => {
        /* keep local mock catalog if offline */
      })
      .finally(() => {
        catalogPromise = null
      })
  }
  return catalogPromise
}

// Warm cache quietly in browser background
if (typeof window !== 'undefined') {
  void hydratePatientCatalog()
}

// ---------------------------------------------------------------------------
// Medicines
// ---------------------------------------------------------------------------

/** GET /api/v1/medicines/suggest?q= */
export async function searchMedicines(q: string): Promise<Medicine[]> {
  assertOnline()
  const needle = normalizeMedicineQuery(q)
  try {
    if (!needle) {
      const rows = await apiFetch<BackendMedicine[]>('/api/v1/medicines?limit=40')
      const mapped = rows.map(mapMedicine)
      upsertMedicinesCache(mapped)
      return mapped
    }
    const rows = await apiFetch<BackendMedicine[]>(
      `/api/v1/medicines/suggest?q=${encodeURIComponent(needle)}&limit=12`,
    )
    const mapped = rows.map(mapMedicine)
    upsertMedicinesCache(mapped)
    return mapped
  } catch (err) {
    if (err instanceof ApiError) throw err
    return delay(fuzzySearch(q, MEDICINES), 150)
  }
}

/** Synchronous variant for instant auto-suggest while typing (backed by hydrated cache). */
export const suggestMedicines = (q: string) => fuzzySearch(q, MEDICINES, 6)

/** GET /api/v1/medicines?critical=true */
export async function getCriticalMedicines(): Promise<Medicine[]> {
  assertOnline()
  try {
    const rows = await apiFetch<BackendMedicine[]>('/api/v1/medicines?critical=true&limit=100')
    const mapped = rows.map(mapMedicine)
    upsertMedicinesCache(mapped)
    return mapped
  } catch (err) {
    if (err instanceof ApiError) throw err
    return delay(MEDICINES.filter((m) => m.critical), 150)
  }
}

/** GET /api/v1/medicines/:id */
export async function getMedicine(id: string): Promise<Medicine | null> {
  assertOnline()
  try {
    const row = await apiFetch<BackendMedicine>(`/api/v1/medicines/${encodeURIComponent(id)}`)
    const mapped = mapMedicine(row)
    upsertMedicinesCache([mapped])
    return mapped
  } catch (err) {
    if (err instanceof ApiError) throw err
    if (err instanceof HttpError && err.status === 404) return null
    return delay(medicineById(id), 120)
  }
}

// ---------------------------------------------------------------------------
// Prescriptions — digital upload (PDF/JSON/FHIR/CSV/HTML/TXT), QR payload, or ID
// ---------------------------------------------------------------------------

interface BackendParsedItem {
  input_name: string
  medicine_id: string | null
  matched_brand_name: string | null
  match_confidence: number
  needs_confirmation: boolean
  extracted_strength: string | null
  extracted_form: string | null
  extracted_frequency: string | null
  duration_days: number | null
  requested_qty: number
  candidates?: {
    medicine_id: string
    brand_name: string
    strength?: string | null
    dosage_form?: string | null
    score: number
  }[]
}

interface BackendPrescriptionResponse {
  prescription_id?: string | null
  issued_by?: string | null
  clinic?: string | null
  issued_on?: string | null
  filename?: string
  parsed_items: BackendParsedItem[]
}

function mapPrescriptionResponse(
  res: BackendPrescriptionResponse,
  fallbackId: string,
): Prescription {
  return {
    id: res.prescription_id || fallbackId,
    issuedBy: res.issued_by || 'Digital Prescription',
    clinic: res.clinic || res.filename || 'Verified Clinic',
    issuedOn: res.issued_on || new Date().toISOString().slice(0, 10),
    items: (res.parsed_items ?? []).map((p, idx) => {
      const topCand = p.candidates?.[0]
      const useCand = !p.medicine_id && topCand && topCand.score >= 70
      const resolvedId = p.medicine_id ?? (useCand ? topCand.medicine_id : null)
      const resolvedName = p.matched_brand_name || (useCand ? topCand.brand_name : p.input_name)
      const resolvedStrength = p.extracted_strength || (useCand ? topCand.strength : '') || ''
      const resolvedForm = p.extracted_form || (useCand ? topCand.dosage_form : null)
      return {
        id: `i${idx + 1}`,
        medicineId: resolvedId,
        name: resolvedName,
        strength: resolvedStrength,
        form: resolvedForm ? normalizeForm(resolvedForm) : 'Tablet',
        quantity: p.requested_qty ? `${p.requested_qty} units` : '10 tablets',
        duration: p.duration_days ? `${p.duration_days} days` : 'As prescribed',
      }
    }),
  }
}

/**
 * POST /api/v1/prescriptions/upload (when File is supplied)
 * or POST /api/v1/prescriptions/parse (for MOCK_ID / QR_PAYLOAD / RAW_TEXT).
 */
export async function loadPrescription(input: {
  id?: string
  file?: File
  fileName?: string
  qr?: string
}): Promise<Prescription> {
  assertOnline()
  const anonId = getOrCreateAnonId()
  try {
    if (input.file) {
      const fd = new FormData()
      fd.append('file', input.file)
      fd.append('anon_id', anonId)
      const res = await apiFetch<BackendPrescriptionResponse>('/api/v1/prescriptions/upload', {
        method: 'POST',
        body: fd,
      })
      return mapPrescriptionResponse(res, `RX-${input.file.name.slice(0, 8).toUpperCase()}`)
    }

    if (input.id && input.id.trim()) {
      const code = input.id.trim().toUpperCase()
      const res = await apiFetch<BackendPrescriptionResponse>('/api/v1/prescriptions/parse', {
        method: 'POST',
        body: JSON.stringify({
          input_type: 'MOCK_ID',
          prescription_id: code,
          anon_id: anonId,
        }),
      })
      return mapPrescriptionResponse(res, code)
    }

    if (input.qr && input.qr.trim()) {
      const raw = input.qr.trim()
      if (raw === 'scanned-qr') {
        const res = await apiFetch<BackendPrescriptionResponse>('/api/v1/prescriptions/parse', {
          method: 'POST',
          body: JSON.stringify({
            input_type: 'MOCK_ID',
            prescription_id: 'RX-2024-1002',
            anon_id: anonId,
          }),
        })
        return mapPrescriptionResponse(res, 'RX-2024-1002')
      }
      const isJson = raw.startsWith('{')
      const res = await apiFetch<BackendPrescriptionResponse>('/api/v1/prescriptions/parse', {
        method: 'POST',
        body: JSON.stringify({
          input_type: isJson ? 'QR_PAYLOAD' : 'RAW_TEXT',
          payload: raw,
          anon_id: anonId,
        }),
      })
      return mapPrescriptionResponse(res, 'RX-QR-SCAN')
    }
  } catch (err) {
    if (err instanceof ApiError) throw err
    if (input.file) {
      if (err instanceof HttpError) {
        throw new ApiError('error', err.detail || `Upload failed (HTTP ${err.status})`)
      }
      throw new ApiError('offline', 'Cannot reach the prescription parser service. Ensure backend is running.')
    }
    // If invalid MOCK_ID (404) or malformed QR (400), try mock fallback below
  }

  const key = (input.id ?? input.fileName ?? input.qr ?? '').trim().toUpperCase()
  const exact = PRESCRIPTIONS.find((p) => p.id === key)
  const idx = [...key].reduce((n, c) => n + c.charCodeAt(0), 0) % PRESCRIPTIONS.length
  return delay<Prescription>(exact ?? PRESCRIPTIONS[idx], 350)
}

// ---------------------------------------------------------------------------
// Pharmacies & stock search
// ---------------------------------------------------------------------------

export type SortBy = 'best' | 'distance' | 'confidence'
export interface PharmacyFilters {
  openNow?: boolean
  hasAll?: boolean
  radiusKm?: 1 | 3 | 5 | null
  sortBy?: SortBy
}

const CONF_RANK: Record<Confidence, number> = { high: 3, medium: 2, low: 1 }

interface BackendSearchItemStatus {
  medicine_id: string
  status: string
  confidence: number
  confidence_label: string
  est_quantity: number
  last_sync_at: string | null
  explanation: string
}

interface BackendPharmacySearchResult {
  pharmacy_id: string
  name: string
  address?: string | null
  area?: string | null
  city?: string | null
  pincode?: string | null
  lat?: number | null
  lng?: number | null
  phone?: string | null
  opening_hours?: { opensAt?: string; closesAt?: string; open?: string; close?: string; open24h?: boolean } | null
  distance_km: number
  last_sync_at: string | null
  coverage: number
  mean_confidence: number
  rank_score: number
  items: BackendSearchItemStatus[]
}

interface BackendSearchResponse {
  best_single_pharmacy: BackendPharmacySearchResult | null
  results: BackendPharmacySearchResult[]
}

function mapStockStatus(st: string): StockStatus {
  if (st === 'IN_STOCK') return 'in_stock'
  if (st === 'LOW_STOCK') return 'low'
  return 'out'
}

function mapConfidenceLabel(lbl: string): Confidence {
  const s = (lbl || '').toLowerCase()
  if (s === 'high') return 'high'
  if (s === 'medium') return 'medium'
  return 'low'
}

function mapQtyBand(estQty: number, status: StockStatus): QuantityBand {
  if (status === 'out' || estQty <= 0) return 'None'
  if (estQty >= 10) return '10+ strips'
  if (estQty >= 5) return '5–10 strips'
  return 'Few left'
}

function mapSearchResultToMatch(
  r: BackendPharmacySearchResult,
  requestedIds: string[],
  hasRequestedItems: boolean,
): PharmacyMatch {
  const fallbackPh = PHARMACIES.find((p) => p.id === r.pharmacy_id)
  const hours = r.opening_hours ?? {}
  const pharmacy: Pharmacy = {
    id: r.pharmacy_id,
    name: r.name,
    address: r.address || fallbackPh?.address || `${r.city || 'Kalyan'} Region`,
    area: r.area || r.city || fallbackPh?.area || 'Kalyan West',
    lat: r.lat ?? fallbackPh?.lat ?? DEFAULT_LOCATION.lat,
    lng: r.lng ?? fallbackPh?.lng ?? DEFAULT_LOCATION.lng,
    phone: r.phone || fallbackPh?.phone || '+91 98200 11200',
    opensAt: hours.opensAt || hours.open || fallbackPh?.opensAt || '08:30',
    closesAt: hours.closesAt || hours.close || fallbackPh?.closesAt || '22:30',
    open24h: Boolean(hours.open24h ?? fallbackPh?.open24h),
  }
  upsertPharmaciesCache([pharmacy])

  const statusByMed = new Map(r.items.map((x) => [x.medicine_id, x]))
  const items = hasRequestedItems
    ? requestedIds.map((mid) => {
        const s = statusByMed.get(mid)
        const mappedStatus = s ? mapStockStatus(s.status) : 'out'
        const stock: StockEntry | null = s
          ? {
              pharmacyId: pharmacy.id,
              medicineId: mid,
              status: mappedStatus,
              quantityBand: mapQtyBand(s.est_quantity, mappedStatus),
              lastSynced: s.last_sync_at || r.last_sync_at || new Date().toISOString(),
              confidence: mapConfidenceLabel(s.confidence_label),
            }
          : null
        return { medicineId: mid, name: medicineById(mid)?.brand ?? mid, stock }
      })
    : []

  const availableCount = items.filter((i) => i.stock && i.stock.status !== 'out').length
  const confidences = items.map((i) => i.stock?.confidence ?? 'low')
  const confidence = items.length
    ? confidences.reduce<Confidence>((w, c) => (CONF_RANK[c] < CONF_RANK[w] ? c : w), 'high')
    : 'high'
  const lastSynced =
    r.last_sync_at ||
    items
      .map((i) => i.stock?.lastSynced ?? new Date(0).toISOString())
      .sort()
      .reverse()[0] ||
    new Date().toISOString()

  const isOpen = isOpenNow(pharmacy)
  const coverage = requestedIds.length ? availableCount / requestedIds.length : 1
  const score =
    coverage * 100 - r.distance_km * 6 + CONF_RANK[confidence] * 3 + (isOpen ? 10 : 0)

  return {
    pharmacy,
    distanceKm: r.distance_km,
    isOpen,
    items,
    availableCount,
    totalCount: requestedIds.length,
    confidence,
    lastSynced,
    score,
  }
}

function stockForLocal(pharmacyId: string, medicineId: string): StockEntry | null {
  const s = STOCK.find((e) => e.pharmacyId === pharmacyId && e.medicineId === medicineId)
  return s ? { ...s, confidence: confidenceFor(s.lastSynced) } : null
}

function buildMatchLocal(pharmacyId: string, medicineIds: string[], origin: LatLng): PharmacyMatch {
  const pharmacy = PHARMACIES.find((p) => p.id === pharmacyId)!
  const items = medicineIds.map((id) => ({
    medicineId: id,
    name: medicineById(id)?.brand ?? id,
    stock: stockForLocal(pharmacyId, id),
  }))
  const availableCount = items.filter((i) => i.stock && i.stock.status !== 'out').length
  const confidences = items.map((i) => i.stock?.confidence ?? 'low')
  const confidence = confidences.reduce<Confidence>(
    (w, c) => (CONF_RANK[c] < CONF_RANK[w] ? c : w),
    'high',
  )
  const lastSynced = items
    .map((i) => i.stock?.lastSynced ?? new Date(0).toISOString())
    .sort()
    .reverse()[0]
  const d = distanceKm(origin, pharmacy)
  const isOpen = isOpenNow(pharmacy)
  const coverage = medicineIds.length ? availableCount / medicineIds.length : 0
  const score = coverage * 100 - d * 6 + CONF_RANK[confidence] * 3 + (isOpen ? 10 : 0)
  return {
    pharmacy,
    distanceKm: d,
    isOpen,
    items,
    availableCount,
    totalCount: medicineIds.length,
    confidence,
    lastSynced,
    score,
  }
}

async function searchBackendMatches(
  medicineIds: string[],
  origin: LatLng,
  radiusKm = 8,
): Promise<PharmacyMatch[]> {
  if (medicineIds.length === 0) return []
  await hydratePatientCatalog()
  const res = await apiFetch<BackendSearchResponse>('/api/v1/search', {
    method: 'POST',
    body: JSON.stringify({
      anon_id: getOrCreateAnonId(),
      lat: origin.lat,
      lng: origin.lng,
      radius_km: radiusKm,
      items: medicineIds.map((id) => ({ medicine_id: id, requested_qty: 1 })),
    }),
  })
  return res.results.map((r) => mapSearchResultToMatch(r, medicineIds, true))
}

/** POST /api/v1/search */
export async function findPharmacies(
  medicineIds: string[],
  origin: LatLng,
  filters: PharmacyFilters = {},
): Promise<PharmacyMatch[]> {
  assertOnline()
  let rows: PharmacyMatch[]
  try {
    rows = await searchBackendMatches(medicineIds, origin, filters.radiusKm ?? 8)
    if (rows.length === 0 && PHARMACIES.length > 0) {
      // Fallback if patient picked a mocked medicine absent from radius
      rows = PHARMACIES.map((p) => buildMatchLocal(p.id, medicineIds, origin))
    }
  } catch (err) {
    if (err instanceof ApiError) throw err
    rows = PHARMACIES.map((p) => buildMatchLocal(p.id, medicineIds, origin))
  }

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
  return rows
}

/** Lookup single pharmacy match */
export async function getPharmacy(
  pharmacyId: string,
  medicineIds: string[],
  origin: LatLng,
): Promise<PharmacyMatch | null> {
  assertOnline()
  try {
    const matches = await searchBackendMatches(medicineIds, origin, 25)
    const found = matches.find((m) => m.pharmacy.id === pharmacyId)
    if (found) return found
  } catch (err) {
    if (err instanceof ApiError) throw err
  }
  if (!PHARMACIES.some((p) => p.id === pharmacyId)) return null
  return delay(buildMatchLocal(pharmacyId, medicineIds, origin), 120)
}

/** Best single pharmacy + split-trip suggestions for missing items */
export async function getBestPharmacy(medicineIds: string[], origin: LatLng) {
  assertOnline()
  let all: PharmacyMatch[]
  try {
    all = await searchBackendMatches(medicineIds, origin, 10)
    if (all.length === 0) all = PHARMACIES.map((p) => buildMatchLocal(p.id, medicineIds, origin))
  } catch (err) {
    if (err instanceof ApiError) throw err
    all = PHARMACIES.map((p) => buildMatchLocal(p.id, medicineIds, origin))
  }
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
  return { best, missing }
}

/** Open-now pharmacies sorted by distance for critical medicines */
export async function findEmergency(medicineId: string | null, origin: LatLng): Promise<PharmacyMatch[]> {
  assertOnline()
  const ids = medicineId ? [medicineId] : []
  let rows: PharmacyMatch[] = []
  if (ids.length > 0) {
    try {
      rows = await searchBackendMatches(ids, origin, 15)
    } catch (err) {
      if (err instanceof ApiError) throw err
    }
  }
  if (rows.length === 0 && PHARMACIES.length > 0) {
    rows = PHARMACIES.map((p) => buildMatchLocal(p.id, ids, origin))
  }
  let filtered = rows.filter((r) => r.isOpen)
  if (medicineId) {
    const inStockOpen = filtered.filter((r) => r.availableCount > 0)
    filtered = inStockOpen.length > 0 ? inStockOpen : filtered
  }
  filtered.sort((a, b) => a.distanceKm - b.distanceKm)
  return filtered
}

// ---------------------------------------------------------------------------
// Substitutes — same salt + strength + form only. Never for restricted categories.
// ---------------------------------------------------------------------------

interface BackendSubstitutesResponse {
  original: BackendMedicine
  restricted: boolean
  options: {
    medicine: BackendMedicine
    nearby_in_stock: number
    nearest_km: number | null
  }[]
}

/** GET /api/v1/medicines/:id/substitutes */
export async function getSubstitutes(
  medicineId: string,
  origin: LatLng,
): Promise<SubstituteResult | null> {
  assertOnline()
  try {
    const res = await apiFetch<BackendSubstitutesResponse>(
      `/api/v1/medicines/${encodeURIComponent(medicineId)}/substitutes?lat=${origin.lat}&lng=${origin.lng}&radius_km=8`,
    )
    const original = mapMedicine(res.original)
    const opts = res.options.map((o) => {
      const med = mapMedicine(o.medicine)
      upsertMedicinesCache([med])
      return {
        medicine: med,
        nearbyInStock: o.nearby_in_stock,
        nearestKm: o.nearest_km,
      }
    })
    upsertMedicinesCache([original])
    return { original, restricted: res.restricted, options: opts }
  } catch (err) {
    if (err instanceof ApiError) throw err
    if (err instanceof HttpError && err.status === 404) return null
    const original = medicineById(medicineId)
    if (!original) return null
    if (original.restricted) return { original, restricted: true, options: [] }
    const options = MEDICINES.filter(
      (m) =>
        m.id !== original.id &&
        m.salt === original.salt &&
        m.strength === original.strength &&
        m.form === original.form,
    ).map((medicine) => {
      const inStock = PHARMACIES.filter((p) => {
        const s = stockForLocal(p.id, medicine.id)
        return s && s.status !== 'out'
      })
      const dists = inStock.map((p) => distanceKm(origin, p)).sort((a, b) => a - b)
      return { medicine, nearbyInStock: inStock.length, nearestKm: dists[0] ?? null }
    })
    return { original, restricted: false, options }
  }
}

/** POST /api/v1/analytics/substitutes */
export const substituteLog: {
  at: string
  event: 'shown' | 'chosen'
  originalId: string
  substituteIds: string[]
}[] = []
export function logSubstituteEvent(
  event: 'shown' | 'chosen',
  originalId: string,
  substituteIds: string[],
) {
  const entry = { at: new Date().toISOString(), event, originalId, substituteIds }
  substituteLog.push(entry)
  if (networkMode === 'ok') {
    void apiFetch('/api/v1/analytics/substitutes', {
      method: 'POST',
      body: JSON.stringify({
        medicine_id: originalId,
        action: event,
        anon_id: getOrCreateAnonId(),
      }),
    }).catch(() => null)
  }
}

// ---------------------------------------------------------------------------
// Reservations, alerts, feedback, OTP & Geo
// ---------------------------------------------------------------------------

interface BackendReservationResponse {
  id: string
  pharmacy_id: string
  medicine_id: string
  anonymous_patient_id: string
  patient_code?: string | null
  quantity: number
  pickup_window_mins?: number
  items_json?: { medicine_id: string; name?: string; qty?: number }[] | null
  status: string
  confirmed_at?: string | null
  ready_at?: string | null
  rejected_at?: string | null
  cancelled_at?: string | null
  expired_at?: string | null
  fulfilled_at?: string | null
  created_at: string
}

function mapReservationStatus(st: string): ReservationStatus {
  if (st === 'confirmed') return 'confirmed'
  if (st === 'ready' || st === 'fulfilled') return 'ready'
  if (st === 'expired') return 'expired'
  if (st === 'cancelled' || st === 'rejected') return 'cancelled'
  return 'requested'
}

export async function requestReservation(payload?: {
  pharmacyId: string
  pickupWindowMins: 30 | 60 | 120
  items: { medicineId: string; name: string; qty?: number }[]
}): Promise<{ ok: boolean; id?: string; createdAt?: string }> {
  assertOnline()
  if (!payload) return { ok: true }
  try {
    const res = await apiFetch<BackendReservationResponse>('/reservations', {
      method: 'POST',
      body: JSON.stringify({
        pharmacy_id: payload.pharmacyId,
        anonymous_patient_id: getOrCreateAnonId(),
        pickup_window_mins: payload.pickupWindowMins,
        items: payload.items.map((i) => ({
          medicine_id: i.medicineId,
          name: i.name,
          qty: i.qty ?? 1,
        })),
      }),
    })
    return { ok: true, id: res.id, createdAt: res.created_at }
  } catch (err) {
    if (err instanceof ApiError) throw err
    return { ok: true }
  }
}

export async function cancelReservationRequest(reservationId?: string): Promise<{ ok: boolean }> {
  assertOnline()
  if (!reservationId || reservationId.startsWith('res-seed-') || reservationId.startsWith('res-')) {
    return { ok: true }
  }
  try {
    await apiFetch(
      `/reservations/${encodeURIComponent(reservationId)}/cancel?anonymous_patient_id=${encodeURIComponent(getOrCreateAnonId())}`,
      { method: 'PATCH' },
    )
    return { ok: true }
  } catch (err) {
    if (err instanceof ApiError) throw err
    return { ok: true }
  }
}

export async function fetchPatientReservations(): Promise<Reservation[] | null> {
  if (networkMode !== 'ok') return null
  try {
    const res = await apiFetch<{ items: BackendReservationResponse[] }>(
      `/reservations?anonymous_patient_id=${encodeURIComponent(getOrCreateAnonId())}&limit=50`,
    )
    return res.items.map((r) => {
      const win = r.pickup_window_mins === 30 || r.pickup_window_mins === 120 ? r.pickup_window_mins : 60
      const st = mapReservationStatus(r.status)
      const items = (r.items_json && r.items_json.length > 0
        ? r.items_json
        : [{ medicine_id: r.medicine_id, name: medicineById(r.medicine_id)?.brand ?? r.medicine_id }]
      ).map((i) => ({ medicineId: i.medicine_id, name: i.name || medicineById(i.medicine_id)?.brand || i.medicine_id }))
      const history: Partial<Record<ReservationStatus, string>> = { requested: r.created_at }
      if (r.confirmed_at) history.confirmed = r.confirmed_at
      if (r.ready_at || r.fulfilled_at) history.ready = r.ready_at || r.fulfilled_at || undefined
      if (r.cancelled_at || r.rejected_at) history.cancelled = r.cancelled_at || r.rejected_at || undefined
      if (r.expired_at) history.expired = r.expired_at
      return {
        id: r.id,
        pharmacyId: r.pharmacy_id,
        items,
        pickupWindowMins: win,
        createdAt: r.created_at,
        status: st,
        history,
      }
    })
  } catch {
    return null
  }
}

export async function saveAlert(payload?: {
  medicineId: string
  areaCode?: string
}): Promise<{ ok: boolean; id?: string }> {
  assertOnline()
  if (!payload) return { ok: true }
  try {
    const sub = await apiFetch<{ id: string }>('/notify', {
      method: 'POST',
      body: JSON.stringify({
        anonymous_user_id: getOrCreateAnonId(),
        medicine_id: payload.medicineId,
        area_code: payload.areaCode || '19.24:73.13',
      }),
    })
    return { ok: true, id: sub.id }
  } catch (err) {
    if (err instanceof ApiError) throw err
    return { ok: true }
  }
}

export async function removeAlert(subscriptionId?: string): Promise<{ ok: boolean }> {
  assertOnline()
  if (!subscriptionId || subscriptionId.startsWith('al-')) return { ok: true }
  try {
    await apiFetch(
      `/notify/${encodeURIComponent(subscriptionId)}?anonymous_user_id=${encodeURIComponent(getOrCreateAnonId())}`,
      { method: 'DELETE' },
    )
    return { ok: true }
  } catch (err) {
    if (err instanceof ApiError) throw err
    return { ok: true }
  }
}

export async function fetchPatientAlerts(): Promise<Alert[] | null> {
  if (networkMode !== 'ok') return null
  try {
    const anon = encodeURIComponent(getOrCreateAnonId())
    const [subs, notifs] = await Promise.all([
      apiFetch<{ id: string; medicine_id: string; area_code: string; created_at: string }[]>(
        `/notify?anonymous_user_id=${anon}`,
      ),
      apiFetch<{ items: { id: string; subscription_id: string; medicine_id: string; pharmacy_id: string; status: string; created_at: string }[] }>(
        `/notifications?anonymous_user_id=${anon}&limit=50`,
      ),
    ])
    const notifBySub = new Map(notifs.items.map((n) => [n.subscription_id, n]))
    return subs.map((s) => {
      const n = notifBySub.get(s.id)
      const med = medicineById(s.medicine_id)
      return {
        id: s.id,
        medicineId: s.medicine_id,
        medicineName: med?.brand || s.medicine_id,
        radiusKm: 5,
        createdAt: s.created_at,
        triggered: n
          ? { pharmacyId: n.pharmacy_id, at: n.created_at, notificationId: n.id, isRead: n.status === 'read' }
          : undefined,
      }
    })
  } catch {
    return null
  }
}

export async function markNotificationRead(notificationId: string): Promise<{ ok: boolean }> {
  try {
    const anon = encodeURIComponent(getOrCreateAnonId())
    await apiFetch(`/notifications/${encodeURIComponent(notificationId)}/read?anonymous_user_id=${anon}`, {
      method: 'PATCH',
    })
    return { ok: true }
  } catch {
    return { ok: false }
  }
}

/** POST /api/v1/feedback */
export async function submitFeedback(f: Omit<Feedback, 'id' | 'createdAt'>) {
  assertOnline()
  try {
    await apiFetch('/api/v1/feedback', {
      method: 'POST',
      body: JSON.stringify({
        anon_id: getOrCreateAnonId(),
        pharmacy_id: f.pharmacyId,
        medicine_id: MEDICINES[0]?.id ?? 'm01',
        available: f.answer !== 'no',
        source: 'PATIENT_APP',
      }),
    })
  } catch (err) {
    if (err instanceof ApiError) throw err
  }
  return { ok: true, ...f }
}

/** POST /api/v1/feedback for crowd-sourced stock report */
export async function reportAvailability(
  pharmacyId: string,
  medicineId: string,
  status: 'in_stock' | 'out',
) {
  assertOnline()
  try {
    await apiFetch('/api/v1/feedback', {
      method: 'POST',
      body: JSON.stringify({
        anon_id: getOrCreateAnonId(),
        pharmacy_id: pharmacyId,
        medicine_id: medicineId,
        available: status === 'in_stock',
        source: 'PATIENT_APP',
      }),
    })
  } catch (err) {
    if (err instanceof ApiError) throw err
  }
  return { ok: true }
}

/** POST /api/v1/auth/otp/send & /verify — demo OTP is 123456. */
export async function sendOtp(emailOrPhone: string) {
  assertOnline()
  try {
    const isEmail = emailOrPhone.includes('@')
    return await apiFetch<{ ok: boolean }>('/api/v1/auth/otp/send', {
      method: 'POST',
      body: JSON.stringify(isEmail ? { email: emailOrPhone } : { phone: emailOrPhone }),
    })
  } catch (err) {
    if (err instanceof ApiError) throw err
    return { ok: true }
  }
}

export async function verifyOtp(emailOrPhone: string, otp: string) {
  assertOnline()
  try {
    const isEmail = emailOrPhone.includes('@')
    const res = await apiFetch<{ ok: boolean; access_token?: string | null }>(
      '/api/v1/auth/otp/verify',
      {
        method: 'POST',
        body: JSON.stringify({
          ...(isEmail ? { email: emailOrPhone } : { phone: emailOrPhone }),
          otp,
          portal: 'patient',
        }),
      },
    )
    if (res.ok && res.access_token) setPatientToken(res.access_token)
    return { ok: res.ok }
  } catch (err) {
    if (err instanceof ApiError) throw err
    return { ok: otp === '123456' }
  }
}

/** GET /api/v1/geo/resolve?q= */
export async function resolveArea(q: string) {
  assertOnline()
  try {
    return await apiFetch<{ label: string; lat: number; lng: number }>(
      `/api/v1/geo/resolve?q=${encodeURIComponent(q)}`,
    )
  } catch (err) {
    if (err instanceof ApiError) throw err
    const known: Record<string, { label: string; lat: number; lng: number }> = {
      '421301': { label: 'Kalyan West, 421301', lat: 19.2403, lng: 73.1305 },
      '421306': { label: 'Kalyan East, 421306', lat: 19.2318, lng: 73.1421 },
      khadakpada: { label: 'Khadakpada, Kalyan', lat: 19.2512, lng: 73.1389 },
    }
    const hit = known[q.trim().toLowerCase()]
    return hit ?? { label: `${q.trim()}, Kalyan`, lat: 19.2403, lng: 73.1305 }
  }
}

/** Synchronous lookups for data the client already has (names in lists). */
export const pharmacyById = (id: string) => PHARMACIES.find((p) => p.id === id) ?? null
export { medicineById }

export type { Medicine }
