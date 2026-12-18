import React, { useEffect, useState } from 'react'

import Login from '../hVs9PVZKPrdsNSq8GjF7rZ.screen'
import Onboarding from '../xnXcLYyUYLjG5qwSKr5cDQ.screen'
import Overview from '../rJUHDWKW3rRNtvzBPFdmGR.screen'
import Inventory from '../mhcBsfWSw4sLSL9ptGtBrC.screen'
import Alerts from '../ejfKHrCupK2dtCkfnaLg5f.screen'
import Surplus from '../qyiRFaMULwUZwT43iExmWH.screen'
import Reservations from '../juRdz5rJghhCNK1nVYhpQ1.screen'
import AreaMap from '../kerFEytQgPdLCNnZKN4YxS.screen'
import Settings from '../guWkKsQtBfBjttRYoh1Eav.screen'

import type { PharmacyRoute } from '../shared/pharmacy/nav'
import { PharmacySignup } from '../shared/pharmacy/components/PharmacySignup'
import { usePharmacyStore } from '../shared/pharmacy/store'
import type { Lang } from '../shared/pharmacy/i18n'

/** Screen ids, so the canvas can start the design on any screen. */
const SCREEN_ROUTE: Record<string, PharmacyRoute> = {
  hVs9PVZKPrdsNSq8GjF7rZ: 'login',
  xnXcLYyUYLjG5qwSKr5cDQ: 'onboarding',
  rJUHDWKW3rRNtvzBPFdmGR: 'overview',
  mhcBsfWSw4sLSL9ptGtBrC: 'inventory',
  azmbAN1sQhb56hDSouzWCJ: 'inventory',
  ejfKHrCupK2dtCkfnaLg5f: 'alerts',
  vRJWcybh6kqrvV8XMywQ81: 'inventory',
  qyiRFaMULwUZwT43iExmWH: 'surplus',
  juRdz5rJghhCNK1nVYhpQ1: 'reservations',
  tPTZ5sNprhxkPQJNgSQS5g: 'map',
  kerFEytQgPdLCNnZKN4YxS: 'map',
  iFs9LFbryyY8FmP49GurPr: 'settings',
  guWkKsQtBfBjttRYoh1Eav: 'settings',
}

/** The size every frame draws at, unless one exports its own. */
export const viewport = 'web'

export const folders = [
  { id: 'access', name: 'Login & onboarding', screens: ['hVs9PVZKPrdsNSq8GjF7rZ', 'xnXcLYyUYLjG5qwSKr5cDQ'] },
  {
    id: 'stock',
    name: 'Stock',
    screens: ['rJUHDWKW3rRNtvzBPFdmGR', 'mhcBsfWSw4sLSL9ptGtBrC', 'ejfKHrCupK2dtCkfnaLg5f'],
  },
  {
    id: 'community',
    name: 'Patients & neighbours',
    screens: ['qyiRFaMULwUZwT43iExmWH', 'juRdz5rJghhCNK1nVYhpQ1', 'kerFEytQgPdLCNnZKN4YxS'],
  },
  { id: 'admin', name: 'Sync & settings', screens: ['guWkKsQtBfBjttRYoh1Eav'] },
]

export const args = {
  language: 'en',
}

export const argTypes = {
  language: { control: 'radio', options: ['en', 'hi', 'mr'] },
}

type Props = Partial<typeof args> & { start?: string }

export default function MediFindPharmacy(props: Props) {
  const { language, start } = { ...args, ...props }
  const [route, setRoute] = useState<PharmacyRoute>(() => {
    if (start && SCREEN_ROUTE[start]) return SCREEN_ROUTE[start]
    if (typeof window !== 'undefined') {
      const q = new URLSearchParams(window.location.search)
      if (q.get('signup') === '1') return 'signup'
      if (q.get('login') === '1') return 'login'
    }
    return 'overview'
  })
  const [medicineId, setMedicineId] = useState<string | undefined>()
  const [tabParam, setTabParam] = useState<string | undefined>()

  // The design's language control drives the dashboard's language switch.
  const setLang = usePharmacyStore((s) => s.setLang)
  useEffect(() => {
    setLang(language as Lang)
  }, [language, setLang])

  const go = (to: PharmacyRoute, params?: { medicineId?: string; tab?: string }) => {
    setMedicineId(params?.medicineId)
    setTabParam(params?.tab)
    setRoute(to)
  }

  switch (route) {
    case 'login':
      return <Login onSignedIn={(onboarded) => go(onboarded ? 'overview' : 'onboarding')} onSignUp={() => go('signup')} />
    case 'signup':
      return <PharmacySignup onLogin={() => go('login')} onRegistered={() => go('overview')} />
    case 'onboarding':
      return <Onboarding onFinish={() => go('overview')} />
    case 'overview':
      return <Overview onNavigate={go} />
    case 'inventory':
      return <Inventory onNavigate={go} medicineId={medicineId} initialTab={(tabParam as 'stock' | 'forecast' | 'reorder') ?? 'stock'} />
    case 'alerts':
      return <Alerts onNavigate={go} />
    case 'surplus':
      return <Surplus onNavigate={go} />
    case 'reservations':
      return <Reservations onNavigate={go} />
    case 'map':
      return <AreaMap onNavigate={go} initialTab={(tabParam as 'map' | 'unmet') ?? 'map'} />
    case 'settings':
      return <Settings onNavigate={go} initialTab={(tabParam as 'general' | 'sync') ?? 'general'} />
  }
}
