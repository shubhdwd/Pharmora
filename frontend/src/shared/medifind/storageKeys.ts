/**
 * localStorage keys shared by the MediFind patient app and the MediFind
 * Pharmacy dashboard. Both read and write the same records, so a hold placed in
 * the patient app lands in the pharmacy's Reservations queue and a search that
 * found nothing shows up in the pharmacy's Unmet Demand.
 */
export const STORAGE_KEYS = {
  pharmacies: 'medifind.pharmacies',
  medicines: 'medifind.medicines',
  stock: 'medifind.stock',
  reservations: 'medifind.reservations',
  searchEvents: 'medifind.searchEvents',
  patientSession: 'medifind.patient.session',
} as const

export function readShared<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key)
    return raw ? (JSON.parse(raw) as T) : fallback
  } catch {
    return fallback
  }
}

export function writeShared(key: string, value: unknown) {
  try {
    localStorage.setItem(key, JSON.stringify(value))
  } catch {
    /* storage full or unavailable — the app keeps working in memory */
  }
}
