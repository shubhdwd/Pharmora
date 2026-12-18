import type { Pharmacy } from '../types'

/** Great-circle distance in km. */
export function distanceKm(a: { lat: number; lng: number }, b: { lat: number; lng: number }) {
  const R = 6371
  const toRad = (d: number) => (d * Math.PI) / 180
  const dLat = toRad(b.lat - a.lat)
  const dLng = toRad(b.lng - a.lng)
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(toRad(a.lat)) * Math.cos(toRad(b.lat)) * Math.sin(dLng / 2) ** 2
  return 2 * R * Math.asin(Math.sqrt(h))
}

export function isOpenNow(p: Pharmacy, now = new Date()) {
  if (p.open24h) return true
  const mins = now.getHours() * 60 + now.getMinutes()
  const [oh, om] = p.opensAt.split(':').map(Number)
  const [ch, cm] = p.closesAt.split(':').map(Number)
  return mins >= oh * 60 + om && mins < ch * 60 + cm
}

/** "8:00 AM" style. */
export function formatTime(hhmm: string) {
  const [h, m] = hhmm.split(':').map(Number)
  const suffix = h >= 12 ? 'PM' : 'AM'
  const h12 = h % 12 === 0 ? 12 : h % 12
  return `${h12}:${String(m).padStart(2, '0')} ${suffix}`
}

export const formatKm = (km: number) => (km < 1 ? `${Math.round(km * 1000)} m` : `${km.toFixed(1)} km`)

export const mapsLink = (p: Pharmacy) =>
  `https://www.google.com/maps/dir/?api=1&destination=${p.lat},${p.lng}`

export const telLink = (phone: string) => `tel:${phone.replace(/\s/g, '')}`
