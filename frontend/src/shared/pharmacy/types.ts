/**
 * MediFind Pharmacy data model — the pharmacy-side contract between the UI and
 * services/. Shapes shared with the patient app (Pharmacy, Medicine, the
 * reservation record) are re-used from shared/medifind/types.
 */
import type { Medicine as PatientMedicine, Pharmacy as PatientPharmacy } from '../medifind/types'

export type Pharmacy = PatientPharmacy
export type Confidence = 'high' | 'medium' | 'low'
export type Risk = 'high' | 'medium' | 'low'
export type StockStatus = 'in_stock' | 'low' | 'out'
export type MoverType = 'fast' | 'slow' | 'dead'

export type Category =
  | 'Fever & pain'
  | 'Cold & flu'
  | 'Antibiotic'
  | 'Diabetes'
  | 'Cardiac & BP'
  | 'Gastro'
  | 'Respiratory'
  | 'Allergy'
  | 'Neuro'
  | 'Thyroid'
  | 'Vitamins'
  | 'Skin'

export interface Medicine extends Omit<PatientMedicine, 'form'> {
  form: string
  category: Category
}

export interface StockBatch {
  id: string
  medicineId: string
  batchNo: string
  quantity: number
  expiry: string // ISO date
}

export interface SalesRecord {
  date: string // yyyy-mm-dd
  units: number
}

export interface Forecast {
  medicineId: string
  horizon: 7 | 30
  dailyRate: number
  expected: number
  lower: number
  upper: number
  daysOfCover: number | null
  /** Days until projected stock-out, null when demand is ~0. */
  stockOutInDays: number | null
  reorderPoint: number
  confidence: Confidence
  reasons: string[]
  updatedAt: string
}

export interface InventoryRow {
  medicine: Medicine
  batches: StockBatch[]
  totalQty: number
  nearestExpiry: string | null
  daysOfCover: number | null
  status: StockStatus
  sales30: number
  mover: MoverType
  markedOut: boolean
}

export type AlertKind = 'shortage' | 'expiry'
export interface Alert {
  id: string
  kind: AlertKind
  medicineId: string
  risk: Risk
  critical: boolean
  reason: string
  action: string
  batchNo?: string
  unitsAtRisk?: number
  daysToExpiry?: number
  score: number
  confidence: Confidence
  updatedAt: string
}
export type AlertState = 'open' | 'ordered' | 'snoozed' | 'dismissed'

export interface Supplier {
  id: string
  name: string
  leadDays: number
  phone: string
}

export interface ReorderSuggestion {
  medicineId: string
  stock: number
  forecast7: number
  forecast30: number
  leadDays: number
  safetyStock: number
  suggestedQty: number
  supplierId: string
  unitCost: number
  ordered?: { qty: number; at: string; expectedDelivery: string }
}

export interface SurplusListing {
  id: string
  pharmacyId: string
  medicineId: string
  batchNo: string
  quantity: number
  expiry: string
  note?: string
  price: 'at_cost' | 'discounted'
  createdAt: string
}

export type RequestStatus = 'requested' | 'accepted' | 'declined' | 'cancelled' | 'handed_over'
export interface StockRequest {
  id: string
  direction: 'sent' | 'received'
  listingId?: string
  medicineId: string
  quantity: number
  /** The other pharmacy. */
  pharmacyId: string
  status: RequestStatus
  createdAt: string
  history: Partial<Record<RequestStatus, string>>
}

export type ReservationState = 'requested' | 'confirmed' | 'ready' | 'declined' | 'picked_up' | 'expired' | 'cancelled'
export interface Reservation {
  id: string
  /** Anonymous — never a name or phone. */
  patientCode: string
  items: { medicineId: string; name: string; qty?: number }[]
  pickupWindowMins: number
  createdAt: string
  status: ReservationState
  declineReason?: string
  source: 'seed' | 'patient_app'
}

export interface SearchEvent {
  id: string
  medicineId: string
  at: string
  found: boolean
}

export interface SyncLog {
  id: string
  at: string
  records: number
  errors: number
  durationSec: number
  status: 'success' | 'partial' | 'failed'
}

export interface SyncError {
  id: string
  at: string
  row: number
  message: string
  hint: string
}

export interface MedicineMatch {
  id: string
  localName: string
  suggestedId: string
  score: number
  status: 'pending' | 'confirmed'
}

export type BillingSoftware = 'Marg-style ERP' | 'Pharmarack' | 'Busy' | 'Tally' | 'GoFrugal' | 'eVitalRx' | 'Other / Excel'
export type ConnectMethod = 'folder' | 'upload' | 'api'

export interface Settings {
  pharmacyName: string
  address: string
  licence: string
  opensAt: string
  closesAt: string
  software: BillingSoftware
  method: ConnectMethod
  folder: string
  schedule: 'hourly' | 'nightly'
  notify: { inApp: boolean; sms: boolean; whatsapp: boolean }
  sharing: { availability: boolean; surplus: boolean; demand: boolean }
  staff: { id: string; name: string; role: 'Owner' | 'Staff' }[]
}
