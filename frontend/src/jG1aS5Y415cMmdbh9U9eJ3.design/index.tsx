import React, { useEffect, useState } from 'react'

import Location from '../kg3zLBMZTG3DWxYPGgXHUX.screen'
import Home from '../ayK7HMgp5bvC6z83cfeGQA.screen'
import Prescription from '../eUUsQvHKkKQJjn9YyW9eRB.screen'
import Results from '../iioRkaWrHvMam6ZWM5CkXD.screen'
import PharmacyDetail from '../dhaRGmbnDp7phUDaVHgwEv.screen'
import BestPharmacy from '../tA4XSvVzeLZ7dFiM8oYVcn.screen'
import Substitutes from '../j8FAuwCh1zW2u1a9cngUHk.screen'
import Reserve from '../idXYeiBM3Qnd6xLRbNBLKH.screen'
import Reservations from '../cPFY2HZgvikiNQkhk4EK35.screen'
import Alerts from '../ox9AcYrhKRzSovbJBeCDic.screen'
import Profile from '../tYP6bEww2TG4H7wmzKWftz.screen'
import Emergency from '../vyYDZKa5njt82oWTDgfL88.screen'

import type { RouteName } from '../shared/medifind/nav'
import { SplashScreen } from '../shared/medifind/components/SplashScreen'
import { PatientLoginScreen } from '../shared/medifind/components/PatientLoginScreen'
import { STORAGE_KEYS, readShared, writeShared } from '../shared/medifind/storageKeys'
import { setNetworkMode, type NetworkMode } from '../shared/medifind/services/api'
import { useAppStore } from '../shared/medifind/store/useAppStore'
import type { Lang } from '../shared/medifind/i18n/strings'

/** Screen ids, so the canvas can start the design on any screen. */
const SCREEN_ROUTE: Record<string, RouteName> = {
  kg3zLBMZTG3DWxYPGgXHUX: 'location',
  ayK7HMgp5bvC6z83cfeGQA: 'home',
  eUUsQvHKkKQJjn9YyW9eRB: 'prescription',
  iioRkaWrHvMam6ZWM5CkXD: 'results',
  dhaRGmbnDp7phUDaVHgwEv: 'pharmacy',
  tA4XSvVzeLZ7dFiM8oYVcn: 'best',
  j8FAuwCh1zW2u1a9cngUHk: 'substitutes',
  idXYeiBM3Qnd6xLRbNBLKH: 'reserve',
  cPFY2HZgvikiNQkhk4EK35: 'reservations',
  ox9AcYrhKRzSovbJBeCDic: 'alerts',
  tYP6bEww2TG4H7wmzKWftz: 'profile',
  vyYDZKa5njt82oWTDgfL88: 'emergency',
}

/** The size every frame draws at, unless one exports its own. */
export const viewport = 'mobile'

export const folders = [
  { id: 'onboarding', name: 'Onboarding', screens: ['kg3zLBMZTG3DWxYPGgXHUX'] },
  {
    id: 'find',
    name: 'Find medicines',
    screens: ['ayK7HMgp5bvC6z83cfeGQA', 'eUUsQvHKkKQJjn9YyW9eRB', 'iioRkaWrHvMam6ZWM5CkXD', 'dhaRGmbnDp7phUDaVHgwEv', 'tA4XSvVzeLZ7dFiM8oYVcn', 'j8FAuwCh1zW2u1a9cngUHk'],
  },
  { id: 'hold', name: 'Reserve', screens: ['idXYeiBM3Qnd6xLRbNBLKH', 'cPFY2HZgvikiNQkhk4EK35'] },
  { id: 'account', name: 'Alerts & profile', screens: ['ox9AcYrhKRzSovbJBeCDic', 'tYP6bEww2TG4H7wmzKWftz', 'vyYDZKa5njt82oWTDgfL88'] },
]

export const args = {
  language: 'en',
  network: 'ok',
}

export const argTypes = {
  language: { control: 'radio', options: ['en', 'hi', 'mr'] },
  network: { control: 'radio', options: ['ok', 'error', 'offline'] },
}

type Route = { name: RouteName; params: Record<string, string> }
type Props = Partial<typeof args> & { start?: string }

const TABS: RouteName[] = ['home', 'alerts', 'reservations', 'profile']

export default function MediFind(props: Props) {
  const { language, network, start } = { ...args, ...props }
  const setLang = useAppStore((s) => s.setLang)
  const [stack, setStack] = useState<Route[]>(() => {
    if (start && SCREEN_ROUTE[start]) return [{ name: SCREEN_ROUTE[start], params: {} }]
    if (typeof window !== 'undefined') {
      const q = new URLSearchParams(window.location.search)
      if (q.get('signup') === '1' || q.get('login') === '1') {
        return [{ name: 'login', params: {} }]
      }
    }
    return [{ name: 'home', params: {} }]
  })
  const route = stack[stack.length - 1]

  useEffect(() => setLang(language as Lang), [language, setLang])
  setNetworkMode(network as NetworkMode)

  // Tabs reset the stack; everything else pushes so Back works.
  const navigate = (name: RouteName, params: Record<string, string> = {}) =>
    setStack((s) => (TABS.includes(name) ? [{ name, params }] : [...s, { name, params }]))
  const back = () => setStack((s) => (s.length > 1 ? s.slice(0, -1) : [{ name: 'home', params: {} }]))
  const reset = (name: RouteName) => setStack([{ name, params: {} }])

  const p = route.params
  switch (route.name) {
    case 'splash':
      return (
        <SplashScreen
          onDone={() => {
            const session = readShared<{ signedIn?: boolean; locationDone?: boolean } | null>(STORAGE_KEYS.patientSession, null)
            if (!session?.signedIn) reset('login')
            else if (!session.locationDone) reset('location')
            else reset('home')
          }}
        />
      )
    case 'login':
      return (
        <PatientLoginScreen
          onSignedIn={() => {
            const prev = readShared<{ signedIn?: boolean; locationDone?: boolean; email?: string; name?: string } | null>(STORAGE_KEYS.patientSession, null)
            writeShared(STORAGE_KEYS.patientSession, { ...prev, signedIn: true, locationDone: prev?.locationDone ?? false })
            reset(prev?.locationDone ? 'home' : 'location')
          }}
        />
      )
    case 'location':
      return (
        <Location
          onDone={() => {
            const prev = readShared<{ signedIn?: boolean; locationDone?: boolean; email?: string; name?: string } | null>(STORAGE_KEYS.patientSession, null)
            writeShared(STORAGE_KEYS.patientSession, { ...prev, signedIn: true, locationDone: true })
            reset('home')
          }}
          onBack={stack.length > 1 ? back : undefined}
          onNavigate={navigate}
        />
      )
    case 'home':
      return <Home onNavigate={navigate} />
    case 'prescription':
      return <Prescription onNavigate={navigate} onBack={back} />
    case 'results':
      return <Results key={JSON.stringify(p)} onNavigate={navigate} onBack={back} />
    case 'pharmacy':
      return <PharmacyDetail key={p.id} pharmacyId={p.id ?? 'ph-01'} onNavigate={navigate} onBack={back} />
    case 'best':
      return <BestPharmacy onNavigate={navigate} onBack={back} />
    case 'substitutes':
      return <Substitutes key={p.medicineId} medicineId={p.medicineId ?? 'm17'} onNavigate={navigate} onBack={back} />
    case 'reserve':
      return <Reserve key={p.pharmacyId} pharmacyId={p.pharmacyId ?? 'ph-02'} onNavigate={navigate} onBack={back} />
    case 'reservations':
      return <Reservations onNavigate={navigate} />
    case 'alerts':
      return <Alerts key={p.create ?? ''} createFor={p.create ?? ''} onNavigate={navigate} />
    case 'profile':
      return <Profile onNavigate={navigate} />
    case 'emergency':
      return <Emergency medicineId="" onExit={back} />
  }
}
