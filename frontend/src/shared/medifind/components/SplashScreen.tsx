import React, { useEffect } from 'react'
import { BrandLogo } from '../../BrandLogo'
import { useT } from '../i18n/useT'
import { Button } from './Button'

/**
 * Brief entry splash for the MediFind patient app. Automatically advances
 * after a short pause or immediately when the user taps Continue.
 */
export function SplashScreen({ onDone }: { onDone: () => void }) {
  const t = useT()

  useEffect(() => {
    const timer = window.setTimeout(onDone, 1100)
    return () => window.clearTimeout(timer)
  }, [onDone])

  return (
    <div className="flex h-[100dvh] w-full flex-col items-center justify-center bg-canvas px-6 text-center">
      <BrandLogo size={80} radius={22} shadow />
      <h1 className="mt-6 text-3xl font-bold tracking-tight text-ink">{t('appName')}</h1>
      <p className="mt-2 max-w-md text-base leading-relaxed text-muted">{t('tagline')}</p>
      <div className="mt-8 w-full max-w-xs">
        <Button className="w-full" onClick={onDone}>
          {t('continue')}
        </Button>
      </div>
    </div>
  )
}
