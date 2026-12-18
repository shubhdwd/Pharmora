import { STOCK } from '../../medifind/mock/stock'
import type {
  MedicineMatch,
  Reservation,
  SearchEvent,
  Settings,
  StockRequest,
  StockStatus,
  SurplusListing,
  SyncError,
  SyncLog,
} from '../types'
import { MEDICINES, medicineById } from './medicines'
import { dateKey, daysFromToday, hash } from './sales'
import { NEARBY } from './stock'

const NOW = Date.now()
const ago = (mins: number) => new Date(NOW - mins * 60000).toISOString()

/** Surplus other pharmacies have listed. */
export const NEARBY_LISTINGS: SurplusListing[] = [
  { id: 'sl-n1', pharmacyId: 'ph-02', medicineId: 'm01', batchNo: 'DL4471', quantity: 60, expiry: dateKey(daysFromToday(75)), price: 'at_cost', createdAt: ago(180), note: 'Over-ordered before monsoon' },
  { id: 'sl-n2', pharmacyId: 'ph-06', medicineId: 'm26', batchNo: 'LS0921', quantity: 6, expiry: dateKey(daysFromToday(110)), price: 'at_cost', createdAt: ago(320), note: 'Cold chain maintained, 2–8 °C' },
  { id: 'sl-n3', pharmacyId: 'ph-04', medicineId: 'm14', batchNo: 'AZ7710', quantity: 24, expiry: dateKey(daysFromToday(58)), price: 'discounted', createdAt: ago(600) },
  { id: 'sl-n4', pharmacyId: 'ph-03', medicineId: 'm22', batchNo: 'MT3302', quantity: 30, expiry: dateKey(daysFromToday(92)), price: 'at_cost', createdAt: ago(1440) },
  { id: 'sl-n5', pharmacyId: 'ph-08', medicineId: 'm90', batchNo: 'EL1188', quantity: 80, expiry: dateKey(daysFromToday(44)), price: 'discounted', createdAt: ago(2100), note: 'Orange flavour' },
  { id: 'sl-n6', pharmacyId: 'ph-10', medicineId: 'm12', batchNo: 'PN5520', quantity: 40, expiry: dateKey(daysFromToday(130)), price: 'at_cost', createdAt: ago(2900) },
]

export const SEED_MY_LISTINGS: SurplusListing[] = [
  { id: 'sl-m1', pharmacyId: 'ph-00', medicineId: 'm109', batchNo: 'NM2207', quantity: 30, expiry: dateKey(daysFromToday(420)), price: 'at_cost', createdAt: ago(60 * 30), note: 'No local demand in 4 months' },
]

export const SEED_REQUESTS: StockRequest[] = [
  { id: 'rq-1', direction: 'received', medicineId: 'm109', listingId: 'sl-m1', quantity: 10, pharmacyId: 'ph-05', status: 'requested', createdAt: ago(45), history: { requested: ago(45) } },
  { id: 'rq-2', direction: 'sent', medicineId: 'm26', listingId: 'sl-n2', quantity: 3, pharmacyId: 'ph-06', status: 'accepted', createdAt: ago(200), history: { requested: ago(200), accepted: ago(150) } },
  { id: 'rq-3', direction: 'received', medicineId: 'm40', quantity: 12, pharmacyId: 'ph-09', status: 'handed_over', createdAt: ago(60 * 50), history: { requested: ago(60 * 50), accepted: ago(60 * 49), handed_over: ago(60 * 47) } },
]

/** Past redistributions count towards the impact counter. */
export const IMPACT_BASELINE = { units: 186, valueRs: 14820 }

export const SEED_RESERVATIONS: Reservation[] = [
  { id: 'rs-4821', patientCode: 'Patient #4821', items: [{ medicineId: 'm04', name: 'Glycomet 500', qty: 2 }, { medicineId: 'm20', name: 'Telma 40', qty: 1 }], pickupWindowMins: 60, createdAt: ago(6), status: 'requested', source: 'seed' },
  { id: 'rs-4817', patientCode: 'Patient #4817', items: [{ medicineId: 'm24', name: 'Asthalin Inhaler', qty: 1 }], pickupWindowMins: 30, createdAt: ago(14), status: 'confirmed', source: 'seed' },
  { id: 'rs-4809', patientCode: 'Patient #4809', items: [{ medicineId: 'm01', name: 'Dolo 650', qty: 2 }, { medicineId: 'm99', name: 'Allegra 120', qty: 1 }], pickupWindowMins: 120, createdAt: ago(38), status: 'ready', source: 'seed' },
  { id: 'rs-4796', patientCode: 'Patient #4796', items: [{ medicineId: 'm26', name: 'Lantus SoloStar', qty: 1 }], pickupWindowMins: 60, createdAt: ago(95), status: 'picked_up', source: 'seed' },
  { id: 'rs-4790', patientCode: 'Patient #4790', items: [{ medicineId: 'm17', name: 'Moxikind-CV 625', qty: 1 }], pickupWindowMins: 30, createdAt: ago(130), status: 'declined', declineReason: 'Out of stock', source: 'seed' },
]

/**
 * Anonymous searches by patients within 3 km over the last 8 weeks. Each entry is
 * weekly counts, oldest week first; `found` = how many of those found it nearby.
 */
const UNMET_PLAN: [medicineId: string, weekly: number[]][] = [
  ['m29', [6, 7, 9, 8, 11, 12, 14, 17]], // NovoRapid
  ['m17', [10, 9, 12, 11, 13, 12, 15, 14]], // Moxikind-CV
  ['m26', [4, 5, 5, 7, 6, 8, 9, 11]], // Lantus
  ['m30', [3, 4, 3, 5, 4, 6, 5, 6]], // Levipil
  ['m94', [2, 3, 2, 4, 6, 7, 9, 10]], // Duolin respules
  ['m71', [5, 4, 6, 5, 4, 5, 3, 3]], // Mixtard
  ['m60', [2, 2, 3, 3, 2, 4, 3, 5]], // Taxim-O
  ['m66', [4, 4, 3, 3, 2, 2, 2, 1]], // Glimisave M2
]

export const SEED_SEARCH_EVENTS: SearchEvent[] = UNMET_PLAN.flatMap(([medicineId, weekly]) =>
  weekly.flatMap((count, w) =>
    Array.from({ length: count }, (_, i) => ({
      id: `se-${medicineId}-${w}-${i}`,
      medicineId,
      // Spread through the week deterministically.
      at: new Date(NOW - ((7 - w) * 7 + (hash(medicineId + w + i) % 7)) * 86400000).toISOString(),
      found: false,
    })),
  ),
)

/** "Was it available?" answers from patients who visited this pharmacy, last 30 days. */
export const FEEDBACK_STATS = { yes: 142, no: 17, partly: 21 }

export const SYNC_LOGS: SyncLog[] = Array.from({ length: 14 }, (_, i) => {
  const h = hash('sync' + i)
  const failed = i === 9
  const errors = failed ? 0 : i === 3 ? 4 : h % 5 === 0 ? 1 : 0
  return {
    id: `sy-${i}`,
    at: ago(10 + i * 60),
    records: failed ? 0 : 1180 + (h % 90),
    errors,
    durationSec: failed ? 4 : 18 + (h % 22),
    status: failed ? 'failed' : errors ? 'partial' : 'success',
  }
})

export const SYNC_ERRORS: SyncError[] = [
  { id: 'er-1', at: ago(190), row: 214, message: 'Expiry date "31/02/2026" is not a real date', hint: 'Check the batch in your billing software — the expiry was probably typed by hand.' },
  { id: 'er-2', at: ago(190), row: 377, message: 'Quantity "-4" is negative', hint: 'A sale was billed before the purchase was entered. Enter the purchase and sync again.' },
  { id: 'er-3', at: ago(190), row: 802, message: 'Medicine name "TAB XYZ 10" not recognised', hint: 'Open the Medicine Matcher on Inventory and match it to a standard medicine.' },
  { id: 'er-4', at: ago(550), row: 0, message: 'Export folder not found: D:\\Marg\\Export', hint: 'The billing PC was off or the folder was moved. Re-select the folder in Settings → Sync.' },
]

export const SEED_MATCHES: MedicineMatch[] = [
  { id: 'mm-1', localName: 'DOLO-650 TAB 15S', suggestedId: 'm01', score: 0.96, status: 'pending' },
  { id: 'mm-2', localName: 'PAN40 TAB', suggestedId: 'm12', score: 0.93, status: 'pending' },
  { id: 'mm-3', localName: 'AZITHRAL-500 3T', suggestedId: 'm14', score: 0.91, status: 'pending' },
  { id: 'mm-4', localName: 'TELMA 40MG TAB', suggestedId: 'm20', score: 0.88, status: 'pending' },
  { id: 'mm-5', localName: 'ASTHALIN INH 200MD', suggestedId: 'm24', score: 0.84, status: 'pending' },
]

export const DEFAULT_SETTINGS: Settings = {
  pharmacyName: 'Shree Medico',
  address: 'Shop 7, Gandhare Road, Kalyan West, 421301',
  licence: 'MH-THN-XXXXXX',
  opensAt: '08:30',
  closesAt: '22:30',
  software: 'Marg-style ERP',
  method: 'folder',
  folder: 'D:\\Marg\\Export\\Stock',
  schedule: 'hourly',
  notify: { inApp: true, sms: false, whatsapp: true },
  sharing: { availability: true, surplus: true, demand: true },
  staff: [
    { id: 'st-1', name: 'Rajesh Patil', role: 'Owner' },
    { id: 'st-2', name: 'Sneha More', role: 'Staff' },
    { id: 'st-3', name: 'Imran Shaikh', role: 'Staff' },
  ],
}

/**
 * Availability of a medicine at a nearby pharmacy. The patient app's 40
 * medicines use its stock table; the rest are hashed the same way.
 */
export function nearbyStatus(pharmacyId: string, medicineId: string): StockStatus {
  const s = STOCK.find((e) => e.pharmacyId === pharmacyId && e.medicineId === medicineId)
  if (s) return s.status
  const roll = hash(pharmacyId + medicineId) % 100
  return roll < 22 ? 'out' : roll < 40 ? 'low' : 'in_stock'
}

export const NEARBY_IDS = NEARBY.map((p) => p.id)
export { MEDICINES, medicineById }
