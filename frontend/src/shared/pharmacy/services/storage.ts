import { STORAGE_KEYS, readShared, writeShared } from '../../medifind/storageKeys'

/**
 * Pharmacy-side persistence. Everything the user does (orders marked, alerts
 * dismissed, listings, requests, reservation decisions, settings) is kept in
 * localStorage under `medifind.pharmacy.*`. Records shared with the patient app
 * use the keys in shared/medifind/storageKeys.ts.
 */
const PREFIX = 'medifind.pharmacy.'

export const KEYS = {
  session: PREFIX + 'session',
  availability: PREFIX + 'availability',
  adjustments: PREFIX + 'adjustments',
  addedBatches: PREFIX + 'addedBatches',
  alertStates: PREFIX + 'alertStates',
  reorderQty: PREFIX + 'reorderQty',
  reorderExtra: PREFIX + 'reorderExtra',
  orders: PREFIX + 'orders',
  myListings: PREFIX + 'myListings',
  requests: PREFIX + 'requests',
  reservationDecisions: PREFIX + 'reservationDecisions',
  seenReservations: PREFIX + 'seenReservations',
  matches: PREFIX + 'matches',
  settings: PREFIX + 'settings',
  syncLogs: PREFIX + 'syncLogs',
  ...STORAGE_KEYS,
} as const

export const load = <T,>(key: string, fallback: T): T => readShared(key, fallback)
export const save = (key: string, value: unknown) => writeShared(key, value)

export function update<T>(key: string, fallback: T, fn: (cur: T) => T): T {
  const next = fn(load(key, fallback))
  save(key, next)
  return next
}

/** Wipes every pharmacy-side record (Settings → Disconnect and delete). */
export function clearPharmacyData() {
  Object.keys(localStorage)
    .filter((k) => k.startsWith(PREFIX))
    .forEach((k) => localStorage.removeItem(k))
}
