import React, { useState } from 'react'
import { ArrowLeft, Loader2, ShieldCheck } from 'lucide-react'

import { BrandLogo } from '../shared/BrandLogo'
import { MedicalDoodleBg } from '../shared/MedicalDoodleBg'
import { LANGS, type Lang } from '../shared/medifind/i18n/strings'
import { getSession, sendOtp, verifyOtp } from '../shared/pharmacy/services/api'
import { usePharmacyStore } from '../shared/pharmacy/store'

type Props = Partial<typeof args> & { onSignedIn?: (onboarded: boolean) => void; onSignUp?: () => void }

export default function Login(props: Props) {
  const { step: initialStep, email: initialEmail, error: initialError, onSignedIn, onSignUp } = { ...args, ...props }
  const { lang, setLang } = usePharmacyStore()
  const [step, setStep] = useState<'email' | 'otp'>(initialStep as 'email' | 'otp')
  const [email, setEmail] = useState(initialEmail)
  const [otp, setOtp] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(initialError ? 'That code is not right. Use 123456 for this demo.' : '')
  const trimmedEmail = email.trim()
  const emailOk = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(trimmedEmail)

  const submitEmail = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!emailOk) return setError('Enter a valid email address.')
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
    try {
      const { ok, error: msg } = await verifyOtp(trimmedEmail, otp) as { ok: boolean; error?: string }
      setBusy(false)
      if (!ok) return setError(msg || 'Invalid or expired OTP code.')
      onSignedIn?.(getSession()?.onboarded ?? false)
    } catch (err) {
      setBusy(false)
      setError(err instanceof Error ? err.message : 'Login failed.')
    }
  }

  return (
    <main className="relative grid min-h-screen w-full bg-surface lg:grid-cols-[0.82fr_1.18fr]">
      {/* Left welcome panel matching patient sign-in & landing-page backdrop */}
      <section
        className="relative hidden flex-col justify-center overflow-hidden px-12 py-14 lg:flex"
        style={{
          background: 'linear-gradient(180deg, #e3f3f1 0%, #eef7f6 65%, #f6f8f7 100%)',
        }}
      >
        <MedicalDoodleBg />
        <div className="relative z-10 mx-auto flex w-full max-w-md flex-col items-center py-6 text-center">
          <BrandLogo size={64} radius={18} shadow />

          <p className="mt-6 text-2xl font-medium text-text">Welcome to</p>
          <h1 className="mt-1.5 text-5xl font-extrabold tracking-tight text-primary xl:text-6xl">Pharmora!</h1>
          <p className="mt-4 max-w-sm text-lg leading-relaxed text-muted xl:text-xl">
            Discover India&apos;s medicine availability &amp; retail pharmacy platform
          </p>
        </div>
      </section>

      {/* Right form panel */}
      <section className="flex flex-col px-8 py-8 sm:px-12 lg:px-14 xl:px-16">
        <div className="flex items-center justify-between gap-3">
          <a href="/" className="flex items-center gap-2 text-text no-underline lg:hidden">
            <BrandLogo size={32} radius={10} />
            <span className="text-base font-bold">Pharmora Pharmacy</span>
          </a>
          <div className="ml-auto">
            <label className="sr-only" htmlFor="pharmacy-login-lang">Language</label>
            <select
              id="pharmacy-login-lang"
              value={lang}
              onChange={(e) => setLang(e.target.value as Lang)}
              className="h-9 rounded-xl border border-border bg-surface px-2.5 text-sm font-medium text-text"
            >
              {LANGS.map((l) => (
                <option key={l.code} value={l.code}>{l.short}</option>
              ))}
            </select>
          </div>
        </div>

        <div className="mx-auto flex w-full max-w-2xl flex-1 flex-col justify-center py-8">
          {step === 'email' ? (
            <form onSubmit={submitEmail} noValidate className="space-y-5">
              <div>
                <h2 className="text-3xl font-bold text-text sm:text-4xl">Sign in</h2>
                <p className="mt-2 text-lg text-muted">
                  We&apos;ll send a one-time code to the pharmacy&apos;s registered email.
                </p>
              </div>

              <div>
                <label htmlFor="email" className="block text-base font-semibold text-text">
                  Email address
                </label>
                <input
                  id="email"
                  type="email"
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="rajesh@shreemedico.in"
                  aria-invalid={!!error}
                  aria-describedby={error ? 'login-error' : undefined}
                  className="mt-2.5 min-h-14 w-full rounded-2xl border border-border bg-surface px-4 text-base text-text focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
                />
              </div>

              {error && (
                <p id="login-error" role="alert" className="text-sm font-medium text-danger">
                  {error}
                </p>
              )}

              <button
                type="submit"
                disabled={busy}
                className="inline-flex min-h-13 w-full items-center justify-center gap-2 rounded-2xl bg-primary px-6 text-base font-semibold text-white transition-colors hover:bg-primary-dark disabled:opacity-60"
              >
                {busy && <Loader2 className="size-5 animate-spin" aria-hidden />}
                {busy ? 'Sending code…' : 'Send code'}
              </button>

              <p className="flex items-start gap-2 rounded-2xl bg-bg p-3.5 text-sm leading-relaxed text-muted">
                <ShieldCheck className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden />
                No patient names, bills or customer prices ever leave your shop.
              </p>

              {onSignUp && (
                <p className="pt-1 text-center text-base text-muted">
                  New pharmacy on Pharmora?{' '}
                  <button type="button" onClick={onSignUp} className="font-semibold text-primary hover:underline">
                    Sign up
                  </button>
                </p>
              )}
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
                className="inline-flex min-h-11 items-center gap-1.5 text-sm font-semibold text-muted hover:text-text"
              >
                <ArrowLeft className="size-4" aria-hidden />
                Change email
              </button>

              <div>
                <h2 className="text-3xl font-bold text-text sm:text-4xl">Enter the code</h2>
                <p className="mt-2 text-lg text-muted">Sent to {trimmedEmail}</p>
                <p className="mt-1 text-sm font-semibold text-primary">Demo code: 123456</p>
              </div>

              <div>
                <label htmlFor="otp" className="block text-base font-semibold text-text">
                  6-digit code
                </label>
                <input
                  id="otp"
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  maxLength={6}
                  value={otp}
                  onChange={(e) => setOtp(e.target.value.replace(/\D/g, ''))}
                  placeholder="123456"
                  autoFocus
                  aria-invalid={!!error}
                  aria-describedby={error ? 'otp-error' : undefined}
                  className="mt-2.5 min-h-14 w-full rounded-2xl border border-border bg-surface px-4 text-center text-xl font-semibold tracking-[0.4em] text-text focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20"
                />
              </div>

              {error && (
                <p id="otp-error" role="alert" className="text-sm font-medium text-danger">
                  {error}
                </p>
              )}

              <button
                type="submit"
                disabled={busy || otp.length !== 6}
                className="inline-flex min-h-13 w-full items-center justify-center gap-2 rounded-2xl bg-primary px-6 text-base font-semibold text-white transition-colors hover:bg-primary-dark disabled:opacity-60"
              >
                {busy && <Loader2 className="size-5 animate-spin" aria-hidden />}
                {busy ? 'Checking…' : 'Verify and continue'}
              </button>

              <button
                type="button"
                onClick={() => sendOtp(trimmedEmail)}
                className="w-full text-center text-sm font-semibold text-primary hover:underline"
              >
                Resend code
              </button>
            </form>
          )}
        </div>
      </section>
    </main>
  )
}

export const args = {
  step: 'email',
  email: '',
  error: false,
}

export const argTypes = {
  step: { control: 'radio', options: ['email', 'otp'] },
  email: { control: 'text' },
  error: { control: 'boolean' },
}
