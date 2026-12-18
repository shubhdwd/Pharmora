import { create } from 'zustand'
import type { Lang } from '../i18n/strings'
import { DEFAULT_LOCATION } from '../mock/pharmacies'
import { PRESCRIPTIONS } from '../mock/prescriptions'
import type { Alert, Feedback, PrescriptionItem, Reservation } from '../types'
import { MEDICINES } from '../mock/medicines'
import { STOCK } from '../mock/stock'
import { STORAGE_KEYS, readShared, writeShared } from '../storageKeys'

/**
 * Client-side app state. Server data (pharmacies, stock) is NOT cached here —
 * screens fetch it through services/api.ts. This holds what the user owns:
 * their list, holds, alerts and preferences. Only the minimum personal data is
 * kept: a masked phone number, no name, no prescription images.
 */

export interface Place {
  label: string
  lat: number
  lng: number
}

export function nameFromEmail(email: string): string {
  const local = email.split('@')[0] ?? ''
  const parts = local
    .split(/[._+-]+/)
    .map((p) => p.replace(/^\d+|\d+$/g, '').trim())
    .filter(Boolean)
  if (!parts.length) return 'Patient'
  return parts.map((p) => p[0].toUpperCase() + p.slice(1).toLowerCase()).join(' ')
}

interface AppState {
  lang: Lang
  name: string
  email: string
  maskedPhone: string
  location: Place
  savedAddresses: (Place & { tag: string })[]
  recentSearches: string[]
  prescriptionHistory: { id: string; issuedBy: string; loadedAt: string }[]
  /** The medicine list being searched — from a prescription or single search. */
  items: PrescriptionItem[]
  reservations: Reservation[]
  alerts: Alert[]
  feedback: Feedback[]
  notif: { stock: boolean; reservation: boolean }
  toast: string | null

  setLang: (l: Lang) => void
  setEmail: (e: string) => void
  setPhone: (p: string) => void
  setLocation: (p: Place) => void
  addRecentSearch: (q: string) => void
  setItems: (items: PrescriptionItem[]) => void
  rememberPrescription: (id: string, issuedBy: string) => void
  addReservation: (r: Omit<Reservation, 'id' | 'createdAt' | 'status' | 'history'>, existingId?: string) => string
  cancelReservation: (id: string) => void
  addAlert: (a: Omit<Alert, 'id' | 'createdAt'>, existingId?: string) => void
  removeAlert: (id: string) => void
  syncFromBackend: () => Promise<void>
  addFeedback: (f: Omit<Feedback, 'id' | 'createdAt'>) => void
  setNotif: (k: 'stock' | 'reservation', v: boolean) => void
  deleteMyData: () => void
  showToast: (msg: string) => void
}

const ago = (mins: number) => new Date(Date.now() - mins * 60000).toISOString()
const uid = (p: string) => `${p}-${Math.random().toString(36).slice(2, 8)}`

const SEED_RESERVATIONS: Reservation[] = [
  {
    id: 'res-seed-1',
    pharmacyId: 'ph-01',
    items: [
      { medicineId: 'm04', name: 'Glycomet 500' },
      { medicineId: 'm20', name: 'Telma 40' },
    ],
    pickupWindowMins: 60,
    createdAt: ago(25),
    status: 'ready',
    history: { requested: ago(25), confirmed: ago(23), ready: ago(15) },
  },
  {
    id: 'res-seed-2',
    pharmacyId: 'ph-03',
    items: [{ medicineId: 'm01', name: 'Dolo 650' }],
    pickupWindowMins: 30,
    createdAt: ago(60 * 26),
    status: 'expired',
    history: { requested: ago(60 * 26), confirmed: ago(60 * 26 - 2), expired: ago(60 * 25) },
  },
]

function loadInitialReservations(): Reservation[] {
  const persisted = readShared<Reservation[]>(STORAGE_KEYS.reservations, []).filter((r) => !r.id.startsWith('res-seed-'))
  const decisions = readShared<Record<string, { status: string }>>('medifind.pharmacy.reservationDecisions', {})
  const synced = persisted.map((r) => {
    const d = decisions[r.id]
    if (!d) return r
    const mapped: Reservation['status'] =
      d.status === 'declined' ? 'cancelled' : d.status === 'picked_up' ? 'ready' : (d.status as Reservation['status'])
    return { ...r, status: mapped, history: { ...(r.history ?? { requested: r.createdAt }), [mapped]: r.history?.[mapped] ?? new Date().toISOString() } }
  })
  return [...synced, ...SEED_RESERVATIONS]
}

const SEED_ALERTS: Alert[] = [
  { id: 'al-seed-1', medicineId: 'm26', medicineName: 'Lantus SoloStar', radiusKm: 5, createdAt: ago(60 * 30), triggered: { pharmacyId: 'ph-06', at: ago(12) } },
  { id: 'al-seed-2', medicineId: 'm29', medicineName: 'NovoRapid FlexPen', radiusKm: 3, createdAt: ago(60 * 5) },
]

const savedSession = readShared<{ email?: string; name?: string; signedIn?: boolean } | null>(STORAGE_KEYS.patientSession, null)
const initialEmail = savedSession?.email ?? 'patient@pharmora.in'
const isDemoPatient = initialEmail.trim().toLowerCase() === 'patient@pharmora.in'

const DEMO_RECENT_SEARCHES = ['Glycomet 500', 'Dolo 650', 'Telma 40', 'Asthalin Inhaler']
const DEMO_RX_HISTORY = [{ id: 'RX-2024-1001', issuedBy: 'Dr. Meera Kulkarni', loadedAt: ago(60 * 48) }]

const initial = {
  lang: 'en' as Lang,
  name: savedSession?.name ?? nameFromEmail(initialEmail),
  email: initialEmail,
  maskedPhone: '98•••••210',
  location: DEFAULT_LOCATION,
  savedAddresses: [
    { tag: 'Home', ...DEFAULT_LOCATION },
  ],
  recentSearches: isDemoPatient ? DEMO_RECENT_SEARCHES : ([] as string[]),
  prescriptionHistory: isDemoPatient
    ? DEMO_RX_HISTORY
    : ([] as { id: string; issuedBy: string; loadedAt: string }[]),
  items: isDemoPatient ? PRESCRIPTIONS[0].items : ([] as PrescriptionItem[]),
  reservations: isDemoPatient ? loadInitialReservations() : ([] as Reservation[]),
  alerts: isDemoPatient ? SEED_ALERTS : ([] as Alert[]),
  feedback: [] as Feedback[],
  notif: { stock: true, reservation: true },
  toast: null as string | null,
}

let toastTimer: ReturnType<typeof setTimeout> | undefined

export const useAppStore = create<AppState>((set, get) => ({
  ...initial,

  setLang: (lang) => set({ lang }),
  setEmail: (email) => {
    const clean = email.trim()
    const name = nameFromEmail(clean)
    const prev = readShared<Record<string, unknown> | null>(STORAGE_KEYS.patientSession, null) ?? {}
    const prevEmail = String(prev.email ?? get().email ?? '').trim().toLowerCase()
    const isDemo = clean.toLowerCase() === 'patient@pharmora.in'
    const isNewAccount = clean.toLowerCase() !== prevEmail || !prev.signedIn
    writeShared(STORAGE_KEYS.patientSession, { ...prev, signedIn: true, email: clean, name })
    if (isDemo) {
      set({
        email: clean,
        name,
        recentSearches: DEMO_RECENT_SEARCHES,
        prescriptionHistory: DEMO_RX_HISTORY,
        items: PRESCRIPTIONS[0].items,
        reservations: loadInitialReservations(),
        alerts: SEED_ALERTS,
        feedback: [],
      })
    } else if (isNewAccount) {
      try {
        localStorage.removeItem('medifind.patient.anon_id')
        writeShared(STORAGE_KEYS.reservations, [])
      } catch {
        /* ignore */
      }
      set({
        email: clean,
        name,
        recentSearches: [],
        prescriptionHistory: [],
        items: [],
        reservations: [],
        alerts: [],
        feedback: [],
      })
    } else {
      set({ email: clean, name })
    }
  },
  setPhone: (p) => set({ maskedPhone: `${p.slice(0, 2)}•••••${p.slice(-3)}` }),
  setLocation: (location) => set({ location }),
  addRecentSearch: (q) => {
    set((s) => ({ recentSearches: [q, ...s.recentSearches.filter((x) => x !== q)].slice(0, 6) }))
    logSearchEvent(q)
  },
  setItems: (items) => set({ items }),
  rememberPrescription: (id, issuedBy) =>
    set((s) => ({
      prescriptionHistory: [{ id, issuedBy, loadedAt: new Date().toISOString() }, ...s.prescriptionHistory.filter((p) => p.id !== id)],
    })),

  /**
   * Creates a hold and simulates the pharmacy's side of the lifecycle:
   * requested → confirmed (~3s) → ready (~8s) → expired once the window passes.
   * A real backend would push these via websocket / polling.
   */
  addReservation: (r, existingId) => {
    const id = existingId || uid('res')
    const now = new Date().toISOString()
    set((s) => ({ reservations: [{ ...r, id, createdAt: now, status: 'requested', history: { requested: now } }, ...s.reservations] }))
    if (!existingId) {
      const advance = (to: Reservation['status'], ms: number) =>
        setTimeout(() => {
          const decisions = readShared<Record<string, { status: string }>>('medifind.pharmacy.reservationDecisions', {})
          if (decisions[id]) return
          const cur = get().reservations.find((x) => x.id === id)
          if (!cur || cur.status === 'cancelled' || cur.status === 'expired') return
          set((s) => ({
            reservations: s.reservations.map((x) =>
              x.id === id ? { ...x, status: to, history: { ...x.history, [to]: new Date().toISOString() } } : x,
            ),
          }))
        }, ms)
      advance('confirmed', 3000)
      advance('ready', 8000)
      advance('expired', r.pickupWindowMins * 60000)
    }
    return id
  },
  cancelReservation: (id) =>
    set((s) => ({
      reservations: s.reservations.map((x) =>
        x.id === id ? { ...x, status: 'cancelled', history: { ...x.history, cancelled: new Date().toISOString() } } : x,
      ),
    })),

  addAlert: (a, existingId) => set((s) => ({ alerts: [{ ...a, id: existingId || uid('al'), createdAt: new Date().toISOString() }, ...s.alerts] })),
  removeAlert: (id) => set((s) => ({ alerts: s.alerts.filter((a) => a.id !== id) })),
  syncFromBackend: async () => {
    try {
      const { fetchPatientAlerts, fetchPatientReservations } = await import('../services/api')
      const [remoteRes, remoteAlerts] = await Promise.all([
        fetchPatientReservations(),
        fetchPatientAlerts(),
      ])
      if (remoteRes && remoteRes.length > 0) {
        set((s) => {
          const remoteIds = new Set(remoteRes.map((x) => x.id))
          const keptLocal = s.reservations.filter((x) => !remoteIds.has(x.id))
          return { reservations: [...remoteRes, ...keptLocal] }
        })
      }
      if (remoteAlerts && remoteAlerts.length > 0) {
        set((s) => {
          const remoteIds = new Set(remoteAlerts.map((x) => x.id))
          const keptLocal = s.alerts.filter((x) => !remoteIds.has(x.id))
          return { alerts: [...remoteAlerts, ...keptLocal] }
        })
      }
    } catch {
      /* offline fallback keeps existing local store state */
    }
  },

  addFeedback: (f) =>
    set((s) => ({
      feedback: [{ ...f, id: uid('fb'), createdAt: new Date().toISOString() }, ...s.feedback],
      reservations: s.reservations.map((r) => (r.id === f.reservationId ? { ...r, feedbackGiven: true } : r)),
    })),

  setNotif: (k, v) => set((s) => ({ notif: { ...s.notif, [k]: v } })),

  deleteMyData: () =>
    set({ recentSearches: [], prescriptionHistory: [], items: [], reservations: [], alerts: [], feedback: [] }),

  showToast: (msg) => {
    clearTimeout(toastTimer)
    set({ toast: msg })
    toastTimer = setTimeout(() => set({ toast: null }), 2800)
  },
}))

/**
 * Mirror holds into shared storage so the pharmacy dashboard's Reservations
 * queue picks them up. Only anonymous fields are written — no phone, no name.
 */
useAppStore.subscribe((s, prev) => {
  if (s.reservations === prev.reservations) return
  writeShared(
    STORAGE_KEYS.reservations,
    s.reservations
      .filter((r) => !r.id.startsWith('res-seed-'))
      .map((r) => ({ id: r.id, pharmacyId: r.pharmacyId, items: r.items, pickupWindowMins: r.pickupWindowMins, createdAt: r.createdAt, status: r.status, history: r.history })),
  )
})

/** Anonymous search event, read by the pharmacy dashboard's Unmet Demand. */
function logSearchEvent(q: string) {
  const m = MEDICINES.find((x) => x.brand.toLowerCase() === q.trim().toLowerCase())
  if (!m) return
  const found = STOCK.some((e) => e.medicineId === m.id && e.status !== 'out')
  const events = readShared<{ id: string; medicineId: string; at: string; found: boolean }[]>(STORAGE_KEYS.searchEvents, [])
  writeShared(STORAGE_KEYS.searchEvents, [...events, { id: uid('se'), medicineId: m.id, at: new Date().toISOString(), found }].slice(-500))
}
