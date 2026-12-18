/**
 * MediFind data model. These types are the contract between the UI and the
 * service layer (services/api.ts). A real backend should return the same shapes.
 */

export type StockStatus = 'in_stock' | 'low' | 'out'
export type Confidence = 'high' | 'medium' | 'low'
/** Quantity is never exposed as an exact count — only as a band. */
export type QuantityBand = '10+ strips' | '5–10 strips' | 'Few left' | 'None'
export type DosageForm = 'Tablet' | 'Capsule' | 'Syrup' | 'Injection' | 'Inhaler' | 'Insulin pen'

export interface Pharmacy {
  id: string
  name: string
  address: string
  area: string
  lat: number
  lng: number
  phone: string
  /** 24h "HH:mm" strings. open24h overrides them. */
  opensAt: string
  closesAt: string
  open24h?: boolean
}

export interface Medicine {
  id: string
  brand: string
  salt: string
  strength: string
  form: DosageForm
  manufacturer: string
  /** Substitutes must never be shown for restricted medicines (e.g. insulin, anti-epileptics). */
  restricted: boolean
  /** Shown in emergency mode and critical quick-chips. */
  critical: boolean
}

export interface StockEntry {
  pharmacyId: string
  medicineId: string
  status: StockStatus
  quantityBand: QuantityBand
  /** ISO timestamp of the last sync from the pharmacy's inventory. */
  lastSynced: string
  /** Derived from the age of lastSynced — see services/api.ts confidenceFor(). */
  confidence: Confidence
}

export interface PrescriptionItem {
  id: string
  medicineId: string | null
  name: string
  strength: string
  form: DosageForm | string
  quantity: string
  duration: string
}

export interface Prescription {
  id: string
  issuedBy: string
  clinic: string
  issuedOn: string
  items: PrescriptionItem[]
}

export type ReservationStatus = 'requested' | 'confirmed' | 'ready' | 'expired' | 'cancelled'

export interface Reservation {
  id: string
  pharmacyId: string
  items: { medicineId: string; name: string }[]
  pickupWindowMins: 30 | 60 | 120
  createdAt: string
  status: ReservationStatus
  /** Timestamps per reached status, for the timeline. */
  history: Partial<Record<ReservationStatus, string>>
  feedbackGiven?: boolean
}

export interface Alert {
  id: string
  medicineId: string
  medicineName: string
  radiusKm: number
  createdAt: string
  /** Set when the medicine has come back in stock nearby. */
  triggered?: { pharmacyId: string; at: string; notificationId?: string; isRead?: boolean }
}

export interface Feedback {
  id: string
  reservationId?: string
  pharmacyId: string
  answer: 'yes' | 'no' | 'partly'
  note?: string
  createdAt: string
}

/** One row of pharmacy search results, scored against the user's medicine list. */
export interface PharmacyMatch {
  pharmacy: Pharmacy
  distanceKm: number
  isOpen: boolean
  /** One entry per requested medicine, in request order. */
  items: { medicineId: string; name: string; stock: StockEntry | null }[]
  availableCount: number
  totalCount: number
  /** Worst confidence across the requested items. */
  confidence: Confidence
  /** Most recent sync across the requested items. */
  lastSynced: string
  score: number
}

export interface Substitute {
  medicine: Medicine
  nearbyInStock: number
  nearestKm: number | null
}

export interface SubstituteResult {
  original: Medicine
  restricted: boolean
  options: Substitute[]
}
