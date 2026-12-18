/**
 * Route names used across screens. In this prototype the MediFind design swaps
 * screens on these names; in a Vite + React Router app each maps 1:1 to a path.
 */
export type RouteName =
  | 'splash'
  | 'login'
  | 'location'
  | 'home'
  | 'prescription'
  | 'results'
  | 'pharmacy'
  | 'best'
  | 'substitutes'
  | 'reserve'
  | 'reservations'
  | 'alerts'
  | 'profile'
  | 'emergency'

export const ROUTE_PATHS: Record<RouteName, string> = {
  splash: '/splash',
  login: '/login',
  location: '/onboarding/location',
  home: '/',
  prescription: '/prescription',
  results: '/results',
  pharmacy: '/pharmacy/:id',
  best: '/best',
  substitutes: '/substitutes/:medicineId',
  reserve: '/reserve/:pharmacyId',
  reservations: '/reservations',
  alerts: '/alerts',
  profile: '/profile',
  emergency: '/emergency',
}

export type Navigate = (to: RouteName, params?: Record<string, string>) => void
