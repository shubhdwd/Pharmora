/**
 * Shared HTTP client & auth session manager for MediFind (Patient App) and Pharmora Pharmacy Dashboard.
 * Reads VITE_API_BASE_URL (defaulting to '' so Vite /api proxy works cleanly, or http://127.0.0.1:8000 in .env).
 */

const RAW_BASE = (import.meta as unknown as { env?: Record<string, string | undefined> }).env?.VITE_API_BASE_URL ?? ''
export const API_BASE = RAW_BASE.replace(/\/+$/, '')

const TOKEN_KEY = 'medifind.pharmacy.token'
const PHARMACY_ID_KEY = 'medifind.pharmacy.id'
const PATIENT_TOKEN_KEY = 'medifind.patient.token'
const ANON_ID_KEY = 'medifind.patient.anon_id'

export class HttpError extends Error {
  constructor(
    public status: number,
    public detail: string,
  ) {
    super(detail)
  }
}

export function getOrCreateAnonId(): string {
  try {
    const cur = localStorage.getItem(ANON_ID_KEY)
    if (cur && cur.length >= 6) return cur
    const next = `anon-${Math.random().toString(36).slice(2, 10)}${Date.now().toString(36)}`
    localStorage.setItem(ANON_ID_KEY, next)
    return next
  } catch {
    return 'anon-patient-session'
  }
}

export function getPharmacyAuth(): { token: string | null; pharmacyId: string | null } {
  try {
    return {
      token: localStorage.getItem(TOKEN_KEY),
      pharmacyId: localStorage.getItem(PHARMACY_ID_KEY),
    }
  } catch {
    return { token: null, pharmacyId: null }
  }
}

export function setPharmacyAuth(token: string | null, pharmacyId: string | null): void {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token)
    else localStorage.removeItem(TOKEN_KEY)
    if (pharmacyId) localStorage.setItem(PHARMACY_ID_KEY, pharmacyId)
    else localStorage.removeItem(PHARMACY_ID_KEY)
  } catch {
    /* ignore storage errors */
  }
}

export function setPatientToken(token: string | null): void {
  try {
    if (token) localStorage.setItem(PATIENT_TOKEN_KEY, token)
    else localStorage.removeItem(PATIENT_TOKEN_KEY)
  } catch {
    /* ignore */
  }
}

export function apiUrl(path: string): string {
  const clean = path.startsWith('/') ? path : `/${path}`
  return `${API_BASE}${clean}`
}

let bootstrapPromise: Promise<{ token: string; pharmacyId: string } | null> | null = null

/** Ensures the Pharmacy Dashboard has a valid backend JWT (auto-signs into demo Shree Medico on first load). */
export async function ensurePharmacyAuth(): Promise<{ token: string; pharmacyId: string } | null> {
  const current = getPharmacyAuth()
  if (current.token && current.pharmacyId) {
    return { token: current.token, pharmacyId: current.pharmacyId }
  }
  if (!bootstrapPromise) {
    bootstrapPromise = (async () => {
      try {
        const res = await fetch(apiUrl('/api/v1/auth/otp/verify'), {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            email: 'rajesh@shreemedico.in',
            otp: '123456',
            portal: 'pharmacy',
          }),
        })
        if (!res.ok) return null
        const data = await res.json()
        if (data?.ok && data.access_token && data.pharmacy_id) {
          setPharmacyAuth(data.access_token, data.pharmacy_id)
          return { token: data.access_token as string, pharmacyId: data.pharmacy_id as string }
        }
        return null
      } catch {
        return null
      } finally {
        bootstrapPromise = null
      }
    })()
  }
  return bootstrapPromise
}

export async function apiFetch<T>(
  path: string,
  options: RequestInit & {
    auth?: 'pharmacy' | 'patient' | 'none'
    pharmacyIdOverride?: string | null
    timeoutMs?: number
  } = {},
): Promise<T> {
  const { auth = 'none', pharmacyIdOverride, timeoutMs, headers: customHeaders, body, signal, ...rest } = options
  const headers = new Headers(customHeaders)
  if (!(body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }

  if (auth === 'pharmacy') {
    const sess = await ensurePharmacyAuth()
    if (sess?.token) headers.set('Authorization', `Bearer ${sess.token}`)
    const pid = pharmacyIdOverride ?? sess?.pharmacyId
    if (pid) headers.set('X-Pharmacy-Id', pid)
  } else if (auth === 'patient') {
    try {
      const tok = localStorage.getItem(PATIENT_TOKEN_KEY)
      if (tok) headers.set('Authorization', `Bearer ${tok}`)
    } catch {
      /* ignore */
    }
  }

  const effectiveTimeout = timeoutMs ?? (body instanceof FormData ? 45000 : 15000)
  const fetchWithTimeout = async () => {
    const controller = new AbortController()
    const timer = setTimeout(() => controller.abort(), effectiveTimeout)
    if (signal) {
      if (signal.aborted) controller.abort()
      else signal.addEventListener('abort', () => controller.abort(), { once: true })
    }
    try {
      return await fetch(apiUrl(path), { ...rest, headers, body, signal: controller.signal })
    } finally {
      clearTimeout(timer)
    }
  }

  let res = await fetchWithTimeout()

  // Retry once on 401 for pharmacy calls in case demo JWT expired
  if (res.status === 401 && auth === 'pharmacy') {
    setPharmacyAuth(null, null)
    const refreshed = await ensurePharmacyAuth()
    if (refreshed?.token) {
      headers.set('Authorization', `Bearer ${refreshed.token}`)
      if (refreshed.pharmacyId) headers.set('X-Pharmacy-Id', refreshed.pharmacyId)
      res = await fetchWithTimeout()
    }
  }

  if (!res.ok) {
    let detail = `HTTP ${res.status}`
    try {
      const errBody = await res.json()
      detail = errBody?.detail || errBody?.message || detail
    } catch {
      /* ignore */
    }
    throw new HttpError(res.status, detail)
  }

  if (res.status === 204) return undefined as unknown as T
  return (await res.json()) as T
}
