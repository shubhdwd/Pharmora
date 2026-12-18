import React, { useRef, useState } from 'react'
import { CheckCircle2, Eye, EyeOff, Info, Loader2, Upload, XCircle } from 'lucide-react'

import { BrandLogo } from '../../BrandLogo'
import { apiFetch } from '../../apiClient'
import { MedicalDoodleBg } from '../../MedicalDoodleBg'
import { registerPharmacy } from '../services/api'
import { usePharmacyStore } from '../store'
import { cn } from './ui'

interface Props {
  onLogin?: () => void
  onRegistered?: () => void
}

const AREAS = ['Kalyan West', 'Kalyan East', 'Khadakpada', 'Dombivli', 'Thane West', 'Other']
const CITIES = ['Kalyan', 'Thane', 'Mumbai', 'Navi Mumbai', 'Pune']
const STATES = ['Maharashtra', 'Gujarat', 'Karnataka', 'Delhi', 'Other']

const fieldBoxCls =
  'h-14 w-full rounded-xl border border-border bg-bg px-4 text-base text-text placeholder:text-muted/60 focus:border-primary focus:bg-surface focus:outline-none focus:ring-2 focus:ring-primary/20'

export function PharmacySignup({ onLogin, onRegistered }: Props) {
  const { notify } = usePharmacyStore()
  const [step, setStep] = useState<1 | 2 | 3>(1)
  const [showPw, setShowPw] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [otpSent, setOtpSent] = useState(false)
  const [otpCode, setOtpCode] = useState('')
  const [otpBusy, setOtpBusy] = useState(false)
  const [otpMsg, setOtpMsg] = useState('')
  const [emailVerified, setEmailVerified] = useState(false)

  const lic20Ref = useRef<HTMLInputElement>(null)
  const lic21Ref = useRef<HTMLInputElement>(null)

  const [form, setForm] = useState({
    businessType: 'Retail Pharmacy',
    shopName: '',
    ownerName: '',
    address: '',
    pincode: '',
    area: '',
    city: '',
    state: '',
    lic20: '',
    lic20File: '',
    lic20Expiry: '',
    lic21: '',
    lic21File: '',
    lic21Expiry: '',
    gst: '',
    pan: '',
    referral: '',
    email: '',
    mobile: '',
    pharmacistName: '',
    pharmacistNumber: '',
    password: '',
    agreeTerms: false,
    whatsappUpdates: false,
  })

  const set = (patch: Partial<typeof form>) => {
    setError('')
    setForm((f) => ({ ...f, ...patch }))
  }

  const pw = form.password
  const pwChecks = {
    len: pw.length >= 8,
    mix: /[0-9]/.test(pw) && /[A-Z]/.test(pw) && /[a-z]/.test(pw),
    special: /[^A-Za-z0-9\s]/.test(pw),
    noSpace: pw.length > 0 && !/\s/.test(pw),
  }
  const pwValid = pwChecks.len && pwChecks.mix && pwChecks.special && pwChecks.noSpace

  const step1Ok =
    !!form.businessType &&
    form.shopName.trim().length > 1 &&
    form.ownerName.trim().length > 1 &&
    form.address.trim().length > 3 &&
    /^\d{6}$/.test(form.pincode.trim()) &&
    !!form.area &&
    !!form.city &&
    !!form.state

  const step2Ok =
    form.lic20.trim().length > 2 &&
    !!form.lic20File &&
    !!form.lic20Expiry &&
    form.lic21.trim().length > 2 &&
    !!form.lic21File &&
    !!form.lic21Expiry

  const emailOk = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim())
  const mobileOk = form.mobile.replace(/\D/g, '').length === 10
  const step3Ok = emailOk && emailVerified && mobileOk && pwValid && form.agreeTerms

  const handleSendOtp = async () => {
    if (!emailOk) {
      setError('Enter a valid email address first.')
      return
    }
    setOtpBusy(true)
    setError('')
    setOtpMsg('')
    try {
      const res = await apiFetch<{ ok: boolean; email_sent?: boolean; demo_otp?: string; delivery_note?: string }>(
        '/api/v1/auth/otp/send',
        { method: 'POST', body: JSON.stringify({ email: form.email.trim(), portal: 'pharmacy' }) },
      )
      setOtpSent(true)
      if (res.email_sent) {
        setOtpMsg('Verification code sent to your email via Resend.')
      } else if (res.demo_otp) {
        setOtpMsg(`Demo fallback code: ${res.demo_otp}`)
      } else {
        setOtpMsg('Verification code issued.')
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not send OTP.')
    } finally {
      setOtpBusy(false)
    }
  }

  const handleVerifyOtp = async () => {
    if (!otpCode.trim()) return
    setOtpBusy(true)
    setError('')
    try {
      const res = await apiFetch<{ ok: boolean }>('/api/v1/auth/otp/check', {
        method: 'POST',
        body: JSON.stringify({ email: form.email.trim(), otp: otpCode.trim(), portal: 'pharmacy' }),
      })
      if (res.ok) {
        setEmailVerified(true)
        setOtpMsg('Email verified!')
      } else {
        setError('Invalid or expired OTP code.')
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'OTP verification failed.')
    } finally {
      setOtpBusy(false)
    }
  }

  const handleNext = () => {
    if (step === 1) {
      if (!step1Ok) {
        setError('Please fill all required shop details and a valid 6-digit pincode.')
        return
      }
      setStep(2)
      return
    }
    if (step === 2) {
      if (!step2Ok) {
        setError('Please enter both 20/20B and 21/21B licence numbers, uploads, and expiry dates.')
        return
      }
      setStep(3)
    }
  }

  const handleRegister = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!step3Ok) {
      setError('Please verify your email via OTP, enter a 10-digit mobile, valid password, and accept Terms & Conditions.')
      return
    }
    setBusy(true)
    try {
      await registerPharmacy({
        shopName: form.shopName.trim(),
        ownerName: form.ownerName.trim(),
        address: form.address.trim(),
        pincode: form.pincode.trim(),
        area: form.area,
        city: form.city,
        state: form.state,
        licenseNo: `${form.lic20.trim()} / ${form.lic21.trim()}`,
        email: form.email.trim(),
        phone: form.mobile.trim(),
        password: form.password,
      })
      setBusy(false)
      notify('Pharmacy account registered')
      onRegistered?.()
    } catch (err) {
      setBusy(false)
      setError(err instanceof Error ? err.message : 'Registration failed. Check email or details.')
    }
  }

  return (
    <main className="grid min-h-screen w-full bg-surface lg:grid-cols-[0.82fr_1.18fr]">
      {/* Left welcome panel matching landing-page floating medical background */}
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

      {/* Right multi-step sign-up form */}
      <section className="flex items-center px-8 py-8 sm:px-12 lg:px-14 xl:px-16">
        <div className="w-full max-w-4xl">
          <div className="mb-6 flex items-center gap-2.5 lg:hidden">
            <BrandLogo size={36} radius={11} />
            <span className="text-lg font-bold text-text">Pharmora Pharmacy</span>
          </div>

          <h2 className="text-4xl font-bold tracking-tight text-text">Sign up</h2>

          {/* Stepper */}
          <nav aria-label="Sign up steps" className="mt-4 flex items-center gap-3.5 text-base font-semibold tracking-wide">
            {[
              { n: 1 as const, label: 'STEP 1' },
              { n: 2 as const, label: 'STEP 2' },
              { n: 3 as const, label: 'STEP 3' },
            ].map((s, idx) => (
              <React.Fragment key={s.n}>
                {idx > 0 && <span className="text-muted">&rsaquo;</span>}
                <button
                  type="button"
                  disabled={s.n > step}
                  onClick={() => s.n < step && setStep(s.n)}
                  className={cn(
                    'transition-colors',
                    step === s.n ? 'text-primary' : s.n < step ? 'text-primary-dark hover:underline' : 'cursor-default text-muted',
                  )}
                >
                  {s.label}
                </button>
              </React.Fragment>
            ))}
          </nav>

          <form onSubmit={handleRegister} noValidate className="mt-8">
            {step === 1 && (
              <div className="grid gap-6 sm:grid-cols-2">
                <FormLabel label="Type of business" required htmlFor="su-btype">
                  <input id="su-btype" value={form.businessType} readOnly className={cn(fieldBoxCls, 'cursor-default font-medium text-text')} />
                </FormLabel>

                <FormLabel label="Name of the Shop/Firm" required htmlFor="su-shop">
                  <input id="su-shop" value={form.shopName} onChange={(e) => set({ shopName: e.target.value })} placeholder="Shree Medico" className={fieldBoxCls} />
                </FormLabel>

                <FormLabel label="Name of the owner" required htmlFor="su-owner">
                  <input id="su-owner" value={form.ownerName} onChange={(e) => set({ ownerName: e.target.value })} placeholder="Rajesh Patil" className={fieldBoxCls} />
                </FormLabel>

                <FormLabel label="Shop Address" required htmlFor="su-addr">
                  <input id="su-addr" value={form.address} onChange={(e) => set({ address: e.target.value })} placeholder="Shop 7, Gandhare Road" className={fieldBoxCls} />
                </FormLabel>

                <FormLabel label="Pincode" required htmlFor="su-pin">
                  <input id="su-pin" inputMode="numeric" maxLength={6} value={form.pincode} onChange={(e) => set({ pincode: e.target.value.replace(/\D/g, '') })} placeholder="421301" className={fieldBoxCls} />
                </FormLabel>

                <FormLabel label="Area" required htmlFor="su-area">
                  <select id="su-area" value={form.area} onChange={(e) => set({ area: e.target.value })} className={fieldBoxCls}>
                    <option value="">Select</option>
                    {AREAS.map((a) => (
                      <option key={a} value={a}>{a}</option>
                    ))}
                  </select>
                </FormLabel>

                <FormLabel label="City" required htmlFor="su-city">
                  <select id="su-city" value={form.city} onChange={(e) => set({ city: e.target.value })} className={fieldBoxCls}>
                    <option value="">Select</option>
                    {CITIES.map((c) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>
                </FormLabel>

                <FormLabel label="State" required htmlFor="su-state">
                  <select id="su-state" value={form.state} onChange={(e) => set({ state: e.target.value })} className={fieldBoxCls}>
                    <option value="">Select</option>
                    {STATES.map((s) => (
                      <option key={s} value={s}>{s}</option>
                    ))}
                  </select>
                </FormLabel>
              </div>
            )}

            {step === 2 && (
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <FormLabel label="Form 20 (Retail Drug License)" required htmlFor="su-20">
                    <input id="su-20" value={form.lic20} onChange={(e) => set({ lic20: e.target.value })} placeholder="MH-THN-20-1024" className={fieldBoxCls} />
                  </FormLabel>
                  <p className="mt-1.5 flex items-center gap-1.5 text-xs text-muted">
                    <Info className="size-3.5 shrink-0" aria-hidden /> This is required to activate your retail account
                  </p>
                </div>

                <FormLabel label="Upload Drug License (Form 20)" required htmlFor="su-20-file">
                  <input
                    ref={lic20Ref}
                    id="su-20-file"
                    type="file"
                    accept=".pdf,image/*"
                    className="sr-only"
                    onChange={(e) => set({ lic20File: e.target.files?.[0]?.name ?? 'form_20.pdf' })}
                  />
                  <button
                    type="button"
                    onClick={() => lic20Ref.current?.click()}
                    className={cn(fieldBoxCls, 'flex items-center justify-between text-left')}
                  >
                    <span className={cn('truncate', !form.lic20File && 'text-muted/70')}>
                      {form.lic20File || 'Choose file'}
                    </span>
                    <Upload className="size-4 shrink-0 text-primary" aria-hidden />
                  </button>
                </FormLabel>

                <FormLabel label="Expiry date" required htmlFor="su-20-exp">
                  <input id="su-20-exp" type="date" value={form.lic20Expiry} onChange={(e) => set({ lic20Expiry: e.target.value })} className={fieldBoxCls} />
                </FormLabel>

                <div>
                  <FormLabel label="Form 21 (Retail Drug License)" required htmlFor="su-21">
                    <input id="su-21" value={form.lic21} onChange={(e) => set({ lic21: e.target.value })} placeholder="MH-THN-21-1024" className={fieldBoxCls} />
                  </FormLabel>
                  <p className="mt-1.5 flex items-center gap-1.5 text-xs text-muted">
                    <Info className="size-3.5 shrink-0" aria-hidden /> This is required to activate your retail account
                  </p>
                </div>

                <FormLabel label="Upload Drug License (Form 21)" required htmlFor="su-21-file">
                  <input
                    ref={lic21Ref}
                    id="su-21-file"
                    type="file"
                    accept=".pdf,image/*"
                    className="sr-only"
                    onChange={(e) => set({ lic21File: e.target.files?.[0]?.name ?? 'form_21.pdf' })}
                  />
                  <button
                    type="button"
                    onClick={() => lic21Ref.current?.click()}
                    className={cn(fieldBoxCls, 'flex items-center justify-between text-left')}
                  >
                    <span className={cn('truncate', !form.lic21File && 'text-muted/70')}>
                      {form.lic21File || 'Choose file'}
                    </span>
                    <Upload className="size-4 shrink-0 text-primary" aria-hidden />
                  </button>
                </FormLabel>

                <FormLabel label="Expiry date" required htmlFor="su-21-exp">
                  <input id="su-21-exp" type="date" value={form.lic21Expiry} onChange={(e) => set({ lic21Expiry: e.target.value })} className={fieldBoxCls} />
                </FormLabel>

                <div>
                  <FormLabel label="GST Number (Optional)" htmlFor="su-gst">
                    <input id="su-gst" value={form.gst} onChange={(e) => set({ gst: e.target.value })} placeholder="27AABCU9603R1ZM" className={fieldBoxCls} />
                  </FormLabel>
                  <p className="mt-1.5 flex items-start gap-1.5 text-xs text-muted">
                    <Info className="mt-0.5 size-3.5 shrink-0" aria-hidden /> You can enter PAN number if GST is not available
                  </p>
                </div>

                <FormLabel label="PAN Number (Optional)" htmlFor="su-pan">
                  <input id="su-pan" value={form.pan} onChange={(e) => set({ pan: e.target.value.toUpperCase() })} placeholder="AABCU9603R" className={fieldBoxCls} />
                </FormLabel>

                <FormLabel label="Referral Code (Optional)" htmlFor="su-ref">
                  <input id="su-ref" value={form.referral} onChange={(e) => set({ referral: e.target.value })} className={fieldBoxCls} />
                </FormLabel>
              </div>
            )}

            {step === 3 && (
              <div className="space-y-4">
                <div className="grid gap-4 sm:grid-cols-2">
                  <FormLabel label="Email" required htmlFor="su-email">
                    <div className="flex flex-col gap-2 sm:flex-row">
                      <input
                        id="su-email"
                        type="email"
                        value={form.email}
                        onChange={(e) => {
                          set({ email: e.target.value })
                          setEmailVerified(false)
                          setOtpSent(false)
                          setOtpCode('')
                          setOtpMsg('')
                        }}
                        placeholder="pharmacy@example.com"
                        className={fieldBoxCls}
                      />
                      <button
                        type="button"
                        disabled={!emailOk || otpBusy || emailVerified}
                        onClick={handleSendOtp}
                        className="h-14 shrink-0 rounded-xl bg-primary-tint px-4 text-sm font-semibold text-primary-dark hover:bg-primary/15 disabled:opacity-50"
                      >
                        {emailVerified ? 'Verified' : otpBusy ? 'Sending…' : otpSent ? 'Resend' : 'Send OTP'}
                      </button>
                    </div>
                    {otpSent && !emailVerified && (
                      <div className="mt-2 flex gap-2">
                        <input
                          inputMode="numeric"
                          maxLength={6}
                          value={otpCode}
                          onChange={(e) => setOtpCode(e.target.value.replace(/\D/g, ''))}
                          placeholder="Enter 6-digit OTP"
                          aria-label="Email OTP code"
                          className={fieldBoxCls + ' h-11'}
                        />
                        <button
                          type="button"
                          disabled={otpCode.length < 6 || otpBusy}
                          onClick={handleVerifyOtp}
                          className="h-11 shrink-0 rounded-xl bg-primary px-4 text-sm font-semibold text-white hover:bg-primary-dark disabled:opacity-50"
                        >
                          Verify
                        </button>
                      </div>
                    )}
                    {otpMsg && (
                      <p className={cn('mt-1.5 text-xs font-medium', emailVerified ? 'text-success' : 'text-primary')}>
                        {otpMsg}
                      </p>
                    )}
                  </FormLabel>

                  <FormLabel label="Mobile Number" required htmlFor="su-mobile">
                    <input id="su-mobile" inputMode="numeric" maxLength={10} value={form.mobile} onChange={(e) => set({ mobile: e.target.value.replace(/\D/g, '') })} placeholder="9820011200" className={fieldBoxCls} />
                  </FormLabel>

                  <FormLabel label="Pharmacist Name (Optional)" htmlFor="su-pname">
                    <input id="su-pname" value={form.pharmacistName} onChange={(e) => set({ pharmacistName: e.target.value })} className={fieldBoxCls} />
                  </FormLabel>

                  <FormLabel label="Pharmacist Number (Optional)" htmlFor="su-pnum">
                    <input id="su-pnum" inputMode="numeric" maxLength={10} value={form.pharmacistNumber} onChange={(e) => set({ pharmacistNumber: e.target.value.replace(/\D/g, '') })} className={fieldBoxCls} />
                  </FormLabel>

                  <div className="sm:col-span-1">
                    <FormLabel label="Password" required htmlFor="su-pw">
                      <div className="relative">
                        <input
                          id="su-pw"
                          type={showPw ? 'text' : 'password'}
                          value={form.password}
                          onChange={(e) => set({ password: e.target.value })}
                          className={fieldBoxCls + ' pr-10'}
                        />
                        <button
                          type="button"
                          onClick={() => setShowPw((v) => !v)}
                          aria-label={showPw ? 'Hide password' : 'Show password'}
                          className="absolute right-2.5 top-1/2 -translate-y-1/2 text-muted hover:text-text"
                        >
                          {showPw ? <EyeOff className="size-4" aria-hidden /> : <Eye className="size-4" aria-hidden />}
                        </button>
                      </div>
                    </FormLabel>
                  </div>
                </div>

                <div className="pt-1">
                  <p className="text-xs font-semibold text-text">Your Password must contain</p>
                  <ul className="mt-2 space-y-1.5 text-xs">
                    <PwRule ok={pwChecks.len} label="At least 8 letters" />
                    <PwRule ok={pwChecks.mix} label="At least a number, an uppercase & a lowercase letter" />
                    <PwRule ok={pwChecks.special} label="At least one special character (For ex: @, -, _, .)" />
                    <PwRule ok={pwChecks.noSpace} label="No space allow" />
                  </ul>
                </div>

                <div className="space-y-2.5 pt-2 text-xs text-muted">
                  <label className="flex cursor-pointer items-start gap-2.5">
                    <input
                      type="checkbox"
                      checked={form.agreeTerms}
                      onChange={(e) => set({ agreeTerms: e.target.checked })}
                      className="mt-0.5 size-4 accent-[#0F766E]"
                    />
                    <span>
                      By clicking Register, you have read and agreed to the{' '}
                      <span className="font-semibold text-primary">Terms and Conditions</span> and{' '}
                      <span className="font-semibold text-primary">Privacy Policy</span> of Pharmora
                    </span>
                  </label>
                  <label className="flex cursor-pointer items-start gap-2.5">
                    <input
                      type="checkbox"
                      checked={form.whatsappUpdates}
                      onChange={(e) => set({ whatsappUpdates: e.target.checked })}
                      className="mt-0.5 size-4 accent-[#0F766E]"
                    />
                    <span>Yes, I would like to receive Transactional and Promotional updates on Whatsapp</span>
                  </label>
                </div>
              </div>
            )}

            {error && (
              <p role="alert" className="mt-4 text-sm font-medium text-danger">
                {error}
              </p>
            )}

            <div className="mt-9 flex items-center gap-3 sm:gap-4">
              <button
                type="button"
                onClick={() => (step === 1 ? onLogin?.() : setStep((s) => (s - 1) as 1 | 2))}
                className="h-14 flex-1 rounded-xl bg-primary-tint px-4 text-base font-semibold text-primary-dark transition-colors hover:bg-primary/15 sm:flex-none sm:min-w-36 sm:px-8"
              >
                {step === 1 ? 'Back' : 'BACK'}
              </button>

              {step < 3 ? (
                <button
                  type="button"
                  onClick={handleNext}
                  className={cn(
                    'h-14 flex-1 rounded-xl px-4 text-base font-semibold text-white transition-colors sm:flex-none sm:min-w-36 sm:px-8',
                    (step === 1 ? step1Ok : step2Ok) ? 'bg-primary hover:bg-primary-dark' : 'bg-muted/70 hover:bg-muted',
                  )}
                >
                  NEXT
                </button>
              ) : (
                <button
                  type="submit"
                  disabled={busy}
                  className={cn(
                    'inline-flex h-14 flex-1 items-center justify-center gap-2 rounded-xl px-4 text-base font-semibold text-white transition-colors disabled:opacity-60 sm:flex-none sm:min-w-40 sm:px-8',
                    step3Ok ? 'bg-primary hover:bg-primary-dark' : 'bg-muted/70 hover:bg-muted',
                  )}
                >
                  {busy && <Loader2 className="size-4 animate-spin" aria-hidden />}
                  REGISTER
                </button>
              )}
            </div>

            <p className="mt-6 text-base text-muted">
              Already have an account?{' '}
              <button type="button" onClick={onLogin} className="font-semibold text-primary hover:underline">
                LOGIN NOW
              </button>
            </p>
          </form>
        </div>
      </section>
    </main>
  )
}

function FormLabel({ label, required, htmlFor, children }: { label: string; required?: boolean; htmlFor?: string; children: React.ReactNode }) {
  return (
    <label className="block" htmlFor={htmlFor}>
      <span className="mb-2 block text-base font-medium text-muted">
        {label}
        {required && <span className="ml-0.5 text-danger">*</span>}
      </span>
      {children}
    </label>
  )
}

function PwRule({ ok, label }: { ok: boolean; label: string }) {
  return (
    <li className={cn('flex items-center gap-2', ok ? 'text-success' : 'text-muted')}>
      {ok ? <CheckCircle2 className="size-4 shrink-0 text-success" aria-hidden /> : <XCircle className="size-4 shrink-0 text-muted/60" aria-hidden />}
      {label}
    </li>
  )
}
