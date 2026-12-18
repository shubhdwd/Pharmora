export type PharmacyRoute =
  | 'login'
  | 'signup'
  | 'onboarding'
  | 'overview'
  | 'inventory'
  | 'alerts'
  | 'surplus'
  | 'reservations'
  | 'map'
  | 'settings'

/** Every screen takes this, optional, so it draws on its own and the design can drive it. */
export type Navigate = (to: PharmacyRoute, params?: { medicineId?: string; tab?: string }) => void
