import React, { useState } from 'react'
import { ArrowLeft, Loader2, ShieldCheck, UserCheck } from 'lucide-react'
import { BrandLogo } from '../../BrandLogo'
import { MedicalDoodleBg } from '../../MedicalDoodleBg'
import { useT } from '../i18n/useT'
import { sendOtp, verifyOtp } from '../services/api'
import { nameFromEmail, useAppStore } from '../store/useAppStore'
import { Button } from './Button'
import { LanguageSwitcher } from './LanguageSwitcher'
import { Toast } from './Toast'

/**
 * Patient email sign-up / sign-in screen (demo OTP: 123456).
 * Split-screen layout with the landing-page floating medical backdrop on the
 * left and automatically derives the patient's profile name from their email.
 */
export function PatientLoginScreen({ onSignedIn }: { onSignedIn: () => void }) {
  const t = useT()
  const setEmailInStore = useAppStore((s) => s.setEmail)
  const showToast = useAppStore((s) => s.showToast)
  const [step, setStep] = useState<'email' | 'otp'>('email')
  const [email, setEmail] = useState('')
  const [otp, setOtp] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const trimmedEmail = email.trim()
  const emailOk = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmedEmail)
  const derivedName = emailOk ? nameFromEmail(trimmedEmail) : ''

  const submitEmail = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!emailOk) {
      setError('Enter a valid email address.')
      return
    }
    setError('')
    setBusy(true)
    await sendOtp(trimmedEmail)
    setBusy(false)
    setStep('otp')
  }

  const submitOtp = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setBusy(true)
    const { ok } = await verifyOtp(trimmedEmail, otp)
    setBusy(false)
    if (!ok) {
      setError(t('otpWrong'))
      return
    }
    const profileName = nameFromEmail(trimmedEmail)
    setEmailInStore(trimmedEmail)
    showToast(`Profile created for ${profileName}`)
    onSignedIn()
  }

  return (
    <main className="relative grid min-h-screen w-full bg-surface lg:grid-cols-[0.82fr_1.18fr]">
      {/* Left welcome panel matching landing-page floating medical background */}
      <section
        className="relative hidden flex-col justify-center overflow-hidden px-14 py-16 lg:flex"
        style={{
          background: 'linear-gradient(180deg, #e3f3f1 0%, #eef7f6 65%, #f6f8f7 100%)',
        }}
      >
        <MedicalDoodleBg />
        <div className="relative z-10 mx-auto flex w-full max-w-md flex-col items-center py-6 text-center">
          <BrandLogo size={64} radius={18} shadow />

          <p className="mt-6 text-2xl font-medium text-ink">Welcome to</p>
          <h1 className="mt-1.5 text-5xl font-extrabold tracking-tight text-primary xl:text-6xl">{t('appName')}!</h1>
          <p className="mt-4 max-w-sm text-lg leading-relaxed text-muted xl:text-xl">{t('tagline')}</p>
        </div>
      </section>

      {/* Right form panel */}
      <section className="flex flex-col px-8 py-8 sm:px-12 lg:px-14 xl:px-16">
        <div className="flex items-center justify-between gap-3">
          <a href="/" className="flex items-center gap-2 text-ink no-underline lg:hidden">
            <BrandLogo size={32} radius={10} />
            <span className="text-base font-bold">{t('appName')}</span>
          </a>
          <div className="ml-auto">
            <LanguageSwitcher />
          </div>
        </div>

        <div className="mx-auto flex w-full max-w-2xl flex-1 flex-col justify-center py-8">
          {step === 'email' ? (
            <form onSubmit={submitEmail} noValidate className="space-y-5">
              <div>
                <h2 className="text-3xl font-bold text-ink sm:text-4xl">{t('enterEmail')}</h2>
                <p className="mt-2 text-lg text-muted">
                  {t('emailHint')} We&apos;ll automatically create your profile from your email.
                </p>
              </div>

              <div>
                <label htmlFor="patient-email" className="block text-base font-semibold text-ink">
                  {t('emailLabel')}
                </label>
                <input
                  id="patient-email"
                  type="email"
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="rahul.sharma@example.com"
                  className="mt-2.5 min-h-14 w-full rounded-2xl border border-line bg-surface px-4 text-base text-ink focus:outline-none focus:ring-2 focus:ring-primary"
                />
                {derivedName && (
                  <p className="mt-2 inline-flex items-center gap-1.5 rounded-xl bg-primary-soft px-3 py-1.5 text-sm font-medium text-primary-strong">
                    <UserCheck className="size-4 shrink-0" aria-hidden />
                    Profile name: <span className="font-semibold">{derivedName}</span>
                  </p>
                )}
              </div>

              {error && (
                <p role="alert" className="text-sm font-medium text-out">
                  {error}
                </p>
              )}

              <Button type="submit" className="w-full" disabled={busy}>
                {busy && <Loader2 className="size-5 animate-spin" aria-hidden />}
                {t('sendOtp')}
              </Button>

              <p className="flex items-start gap-2 rounded-2xl bg-soft p-3.5 text-sm leading-relaxed text-muted">
                <ShieldCheck className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden />
                {t('privacyNote')}
              </p>
            </form>
          ) : (
            <form onSubmit={submitOtp} noValidate className="space-y-5">
              <button
                type="button"
                onClick={() => {
                  setStep('email')
                  setError('')
                  setOtp('')
                }}
                className="inline-flex min-h-11 items-center gap-1.5 text-sm font-semibold text-muted hover:text-ink"
              >
                <ArrowLeft className="size-4" aria-hidden />
                {t('changeEmail')}
              </button>

              <div>
                <h2 className="text-2xl font-bold text-ink">{t('enterOtp')}</h2>
                <p className="mt-1.5 text-base text-muted">{t('otpSentTo', { n: trimmedEmail })}</p>
                <p className="mt-1 text-sm font-semibold text-primary">{t('demoOtp')}</p>
              </div>

              <div>
                <label htmlFor="patient-otp" className="block text-sm font-semibold text-ink">
                  {t('otpLabel')}
                </label>
                <input
                  id="patient-otp"
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  maxLength={6}
                  value={otp}
                  onChange={(e) => setOtp(e.target.value.replace(/\D/g, ''))}
                  placeholder="123456"
                  autoFocus
                  className="mt-2 min-h-12 w-full rounded-2xl border border-line bg-surface px-4 text-center text-xl font-semibold tracking-[0.4em] text-ink focus:outline-none focus:ring-2 focus:ring-primary"
                />
              </div>

              {error && (
                <p role="alert" className="text-sm font-medium text-out">
                  {error}
                </p>
              )}

              <Button type="submit" className="w-full" disabled={busy || otp.length !== 6}>
                {busy && <Loader2 className="size-5 animate-spin" aria-hidden />}
                {t('verify')}
              </Button>
            </form>
          )}
        </div>
      </section>
      <Toast />
    </main>
  )
}
