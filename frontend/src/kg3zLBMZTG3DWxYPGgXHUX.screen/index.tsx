import React, { useState } from 'react'
import { LocateFixed, MapPin } from 'lucide-react'

import { AppShell } from '../shared/medifind/components/AppShell'
import { Button } from '../shared/medifind/components/Button'
import { localizeAddressTag, localizeLocation } from '../shared/medifind/i18n/medicineLocale'
import { useT } from '../shared/medifind/i18n/useT'
import { resolveArea } from '../shared/medifind/services/api'
import { DEFAULT_LOCATION } from '../shared/medifind/mock/pharmacies'
import type { Navigate } from '../shared/medifind/nav'
import { useAppStore } from '../shared/medifind/store/useAppStore'

type Props = Partial<typeof args> & { onDone?: () => void; onBack?: () => void; onNavigate?: Navigate }

export default function Location(props: Props) {
  const { area: initialArea, onDone, onBack, onNavigate } = { ...args, ...props }
  const t = useT()
  const lang = useAppStore((s) => s.lang)
  const setLocation = useAppStore((s) => s.setLocation)
  const saved = useAppStore((s) => s.savedAddresses)
  const [area, setArea] = useState(initialArea)
  const [busy, setBusy] = useState<'gps' | 'area' | null>(null)

  /** Uses the browser's geolocation; falls back to Kalyan if denied or unavailable. */
  const useGps = () => {
    setBusy('gps')
    const done = (lat: number, lng: number, label: string) => {
      setLocation({ label, lat, lng })
      setBusy(null)
      onDone?.()
    }
    if (!navigator.geolocation) return done(DEFAULT_LOCATION.lat, DEFAULT_LOCATION.lng, DEFAULT_LOCATION.label)
    navigator.geolocation.getCurrentPosition(
      // Demo data is all in Kalyan, so keep the label/area there regardless of real position.
      () => done(DEFAULT_LOCATION.lat, DEFAULT_LOCATION.lng, DEFAULT_LOCATION.label),
      () => done(DEFAULT_LOCATION.lat, DEFAULT_LOCATION.lng, DEFAULT_LOCATION.label),
      { timeout: 4000 },
    )
  }

  return (
    <AppShell title={t('changeLocation')} onBack={onBack} onNavigate={onNavigate}>
      <div className="flex min-h-full flex-col px-5 pb-6 pt-6">
        <span className="flex size-14 items-center justify-center rounded-2xl bg-primary-soft text-primary">
          <MapPin className="size-7" aria-hidden />
        </span>
        <h1 className="mt-5 text-2xl font-bold text-ink">{t('locationTitle')}</h1>
        <p className="mt-2 text-base leading-relaxed text-muted">{t('locationBody')}</p>

        <Button className="mt-8 w-full" onClick={useGps} disabled={!!busy}>
          <LocateFixed className="size-5" aria-hidden />
          {busy === 'gps' ? t('locating') : t('useMyLocation')}
        </Button>

        <form
          className="mt-8"
          onSubmit={async (e) => {
            e.preventDefault()
            if (!area.trim()) return
            setBusy('area')
            const place = await resolveArea(area).catch(() => null)
            setBusy(null)
            if (place) {
              setLocation(place)
              onDone?.()
            }
          }}
        >
          <label htmlFor="area" className="text-base font-semibold text-ink">
            {t('orEnterArea')}
          </label>
          <div className="mt-2 flex gap-2">
            <input
              id="area"
              value={area}
              onChange={(e) => setArea(e.target.value)}
              placeholder={t('areaPlaceholder')}
              className="min-h-12 min-w-0 flex-1 rounded-2xl bg-surface px-4 text-base text-ink ring-1 ring-line focus:outline-none focus:ring-2 focus:ring-primary"
            />
            <Button type="submit" variant="secondary" disabled={!area.trim() || !!busy}>
              {t('continue')}
            </Button>
          </div>
        </form>

        {saved.length > 0 && (
          <section className="mt-8" aria-labelledby="saved-h">
            <h2 id="saved-h" className="mb-2 text-base font-semibold text-ink">
              {t('savedAddresses')}
            </h2>
            <ul className="divide-y divide-line rounded-2xl bg-surface ring-1 ring-line/70">
              {saved.map((a) => (
                <li key={a.tag}>
                  <button
                    onClick={() => {
                      setLocation(a)
                      onDone?.()
                    }}
                    className="flex min-h-14 w-full items-center gap-3 px-4 text-left hover:bg-soft"
                  >
                    <MapPin className="size-5 text-muted" aria-hidden />
                    <span className="min-w-0">
                      <span className="block text-base font-semibold text-ink">{localizeAddressTag(a.tag, lang)}</span>
                      <span className="block truncate text-sm text-muted">{localizeLocation(a.label, lang)}</span>
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </section>
        )}

        <button onClick={onDone} className="mt-auto min-h-12 pt-6 text-base font-semibold text-muted underline-offset-2 hover:underline">
          {t('skip')}
        </button>
      </div>
    </AppShell>
  )
}

export const args = {
  area: '',
}

export const argTypes = {
  area: { control: 'text' },
}
