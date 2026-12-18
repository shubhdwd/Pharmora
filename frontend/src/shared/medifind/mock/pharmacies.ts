import type { Pharmacy } from '../types'

/** Default user location: Kalyan West, Maharashtra. */
export const DEFAULT_LOCATION = { label: 'Kalyan West, 421301', lat: 19.2403, lng: 73.1305 }

/** 12 pharmacies around Kalyan. Phone numbers are fictional. */
export const PHARMACIES: Pharmacy[] = [
  { id: 'ph-01', name: 'Shree Ganesh Medical', address: 'Shop 4, Shivaji Chowk, Kalyan West', area: 'Shivaji Chowk', lat: 19.2421, lng: 73.1298, phone: '+91 98200 11201', opensAt: '08:00', closesAt: '23:00' },
  { id: 'ph-02', name: 'Apollo Pharmacy Station Road', address: '12 Station Road, near Kalyan Station', area: 'Station Road', lat: 19.2357, lng: 73.1301, phone: '+91 98200 11202', opensAt: '00:00', closesAt: '23:59', open24h: true },
  { id: 'ph-03', name: 'Lifeline Chemists', address: 'Murbad Road, opp. Birla College', area: 'Birla College Road', lat: 19.2468, lng: 73.1352, phone: '+91 98200 11203', opensAt: '09:00', closesAt: '22:00' },
  { id: 'ph-04', name: 'MedPlus Khadakpada', address: 'Khadakpada Circle, Kalyan West', area: 'Khadakpada', lat: 19.2512, lng: 73.1389, phone: '+91 98200 11204', opensAt: '08:30', closesAt: '22:30' },
  { id: 'ph-05', name: 'Sai Krupa Medicals', address: 'Santoshi Mata Road, Kalyan West', area: 'Santoshi Mata Road', lat: 19.2379, lng: 73.1252, phone: '+91 98200 11205', opensAt: '09:00', closesAt: '21:00' },
  { id: 'ph-06', name: 'Wellness Forever Kalyan', address: 'Agra Road, near Sahajanand Chowk', area: 'Agra Road', lat: 19.2445, lng: 73.1241, phone: '+91 98200 11206', opensAt: '00:00', closesAt: '23:59', open24h: true },
  { id: 'ph-07', name: 'Jai Ambe Chemist', address: 'Gandhari Road, Adharwadi', area: 'Adharwadi', lat: 19.2489, lng: 73.1204, phone: '+91 98200 11207', opensAt: '10:00', closesAt: '20:00' },
  { id: 'ph-08', name: 'Navjeevan Medical Stores', address: 'Tisgaon Naka, Kalyan East', area: 'Kalyan East', lat: 19.2318, lng: 73.1421, phone: '+91 98200 11208', opensAt: '08:00', closesAt: '22:00' },
  { id: 'ph-09', name: 'Om Sai Pharmacy', address: 'Kolsewadi, Kalyan East', area: 'Kolsewadi', lat: 19.2286, lng: 73.1478, phone: '+91 98200 11209', opensAt: '09:30', closesAt: '21:30' },
  { id: 'ph-10', name: 'Care Plus Chemists', address: 'Chikanghar, near Ganesh Ghat', area: 'Chikanghar', lat: 19.2541, lng: 73.1305, phone: '+91 98200 11210', opensAt: '07:30', closesAt: '13:00' },
  { id: 'ph-11', name: 'Rugved Medical', address: 'Ramdaswadi, Kalyan West', area: 'Ramdaswadi', lat: 19.2589, lng: 73.1425, phone: '+91 98200 11211', opensAt: '09:00', closesAt: '22:00' },
  { id: 'ph-12', name: 'Hindustan Medical Hall', address: 'Valdhuni Bridge, Kalyan East', area: 'Valdhuni', lat: 19.2237, lng: 73.1512, phone: '+91 98200 11212', opensAt: '10:00', closesAt: '19:00' },
]

export function upsertPharmaciesCache(items: Pharmacy[]) {
  for (const item of items) {
    const idx = PHARMACIES.findIndex((p) => p.id === item.id)
    if (idx >= 0) PHARMACIES[idx] = { ...PHARMACIES[idx], ...item }
    else PHARMACIES.push(item)
  }
}
