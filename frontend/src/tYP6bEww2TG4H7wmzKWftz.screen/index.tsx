import React, { useState } from 'react'
import { ChevronRight, FileText, HelpCircle, History, LogOut, MapPin, ScrollText, ShieldCheck, Trash2, User } from 'lucide-react'
import { format } from 'date-fns'

import { AppShell } from '../shared/medifind/components/AppShell'
import { BottomSheet } from '../shared/medifind/components/BottomSheet'
import { Button } from '../shared/medifind/components/Button'
import { localizeAddressTag, localizeBrand, localizeLocation } from '../shared/medifind/i18n/medicineLocale'
import { LANGS } from '../shared/medifind/i18n/strings'
import { useT } from '../shared/medifind/i18n/useT'
import type { Navigate } from '../shared/medifind/nav'
import { STORAGE_KEYS, writeShared } from '../shared/medifind/storageKeys'
import { useAppStore } from '../shared/medifind/store/useAppStore'

type Props = Partial<typeof args> & { onNavigate?: Navigate }

export default function Profile(props: Props) {
  const { onNavigate } = { ...args, ...props }
  const t = useT()
  const s = useAppStore()
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [info, setInfo] = useState<null | 'privacy' | 'disclaimer' | 'help'>(null)

  return (
    <AppShell title={t('profileTitle')} tab="profile" onNavigate={onNavigate}>
      <div className="space-y-7 px-4 pb-8 pt-4">
        {/* Auto-created profile identity */}
        <div className="flex items-center gap-3.5 rounded-2xl bg-surface p-4 ring-1 ring-line/70">
          <span className="flex size-12 shrink-0 items-center justify-center rounded-full bg-primary text-base font-bold text-white">
            {s.name
              .split(/\s+/)
              .slice(0, 2)
              .map((w) => w[0]?.toUpperCase() ?? '')
              .join('') || <User className="size-6" aria-hidden />}
          </span>
          <div className="min-w-0 flex-1">
            <p className="truncate text-lg font-bold text-ink">{s.name}</p>
            <p className="truncate text-sm text-muted">
              {t('signedInAs')}: {s.email}
            </p>
          </div>
        </div>

        <Section title={t('savedAddresses')}>
          {s.savedAddresses.map((a) => (
            <Item key={a.tag} icon={<MapPin className="size-5" aria-hidden />} label={localizeAddressTag(a.tag, s.lang)} sub={localizeLocation(a.label, s.lang)} onClick={() => onNavigate?.('location')} />
          ))}
        </Section>

        <section aria-labelledby="lang-h">
          <h2 id="lang-h" className="mb-2.5 text-base font-semibold text-ink">
            {t('language')}
          </h2>
          <div role="radiogroup" aria-labelledby="lang-h" className="grid grid-cols-3 gap-2">
            {LANGS.map((l) => (
              <button
                key={l.code}
                role="radio"
                aria-checked={s.lang === l.code}
                onClick={() => s.setLang(l.code)}
                className={`min-h-12 rounded-2xl border text-base font-semibold ${
                  s.lang === l.code ? 'border-primary bg-primary-soft text-primary-strong' : 'border-line bg-surface text-ink hover:bg-soft'
                }`}
              >
                {l.label}
              </button>
            ))}
          </div>
        </section>

        <Section title={t('notifications')}>
          <Toggle label={t('notifStock')} on={s.notif.stock} onChange={(v) => s.setNotif('stock', v)} />
          <Toggle label={t('notifReservation')} on={s.notif.reservation} onChange={(v) => s.setNotif('reservation', v)} />
        </Section>

        <section aria-labelledby="hist-h">
          <h2 id="hist-h" className="mb-2.5 text-base font-semibold text-ink">
            {t('history')}
          </h2>
          <div className="rounded-2xl bg-surface p-4 ring-1 ring-line/70">
            <p className="flex items-center gap-2 text-sm font-semibold text-muted">
              <History className="size-4" aria-hidden />
              {t('searchHistory')}
            </p>
            <p className="mt-1 text-base text-ink">{s.recentSearches.length ? s.recentSearches.map((r) => localizeBrand(r, s.lang)).join(', ') : '—'}</p>
            <p className="mt-4 flex items-center gap-2 text-sm font-semibold text-muted">
              <FileText className="size-4" aria-hidden />
              {t('rxHistory')}
            </p>
            {s.prescriptionHistory.length ? (
              <ul className="mt-1 space-y-1">
                {s.prescriptionHistory.map((p) => (
                  <li key={p.id} className="text-base text-ink">
                    {p.id} · {p.issuedBy} <span className="text-sm text-muted">· {format(new Date(p.loadedAt), 'd MMM')}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-1 text-base text-ink">—</p>
            )}
            <Button variant="danger" className="mt-5 w-full" onClick={() => setConfirmDelete(true)}>
              <Trash2 className="size-5" aria-hidden />
              {t('deleteData')}
            </Button>
          </div>
        </section>

        <Section title={t('help')}>
          <Item icon={<ShieldCheck className="size-5" aria-hidden />} label={t('privacy')} onClick={() => setInfo('privacy')} />
          <Item icon={<ScrollText className="size-5" aria-hidden />} label={t('disclaimerTitle')} onClick={() => setInfo('disclaimer')} />
          <Item icon={<HelpCircle className="size-5" aria-hidden />} label={t('help')} onClick={() => setInfo('help')} />
        </Section>

        <Section title="Account">
          <Item
            icon={<LogOut className="size-5" aria-hidden />}
            label="Sign out"
            onClick={() => {
              writeShared(STORAGE_KEYS.patientSession, null)
              window.location.assign('/')
            }}
          />
        </Section>
      </div>

      <BottomSheet open={confirmDelete} onClose={() => setConfirmDelete(false)} title={t('deleteData')}>
        <p className="text-base text-muted">{t('deleteConfirm')}</p>
        <div className="mt-5 grid grid-cols-2 gap-2">
          <Button variant="secondary" onClick={() => setConfirmDelete(false)}>
            {t('cancel')}
          </Button>
          <Button
            className="bg-out hover:bg-out"
            onClick={() => {
              s.deleteMyData()
              setConfirmDelete(false)
              s.showToast(t('deleted'))
            }}
          >
            {t('delete')}
          </Button>
        </div>
      </BottomSheet>

      <BottomSheet open={!!info} onClose={() => setInfo(null)} title={info === 'privacy' ? t('privacy') : info === 'disclaimer' ? t('disclaimerTitle') : t('help')}>
        <div className="space-y-3 text-base leading-relaxed text-ink">
          {info === 'privacy' && (
            <>
              <p>{t('privacyNote')}</p>
              <p className="text-muted">We store only a masked phone number, your saved areas, and the medicine lists you search. Location is used to sort pharmacies and is not saved with prescriptions.</p>
            </>
          )}
          {info === 'disclaimer' && (
            <>
              <p>{t('disclaimer')}</p>
              <p className="text-muted">Same-salt options are shown for information only. They are not a prescription or a recommendation to switch.</p>
            </>
          )}
          {info === 'help' && (
            <p className="text-muted">Search by brand or salt, or upload a digital prescription. Stock shown is reported by pharmacies and may be out of date — check the confidence label and call before you go.</p>
          )}
        </div>
      </BottomSheet>
    </AppShell>
  )
}

export const args = {}

export const argTypes = {}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section>
      <h2 className="mb-2.5 text-base font-semibold text-ink">{title}</h2>
      <div className="divide-y divide-line overflow-hidden rounded-2xl bg-surface ring-1 ring-line/70">{children}</div>
    </section>
  )
}

function Item({ icon, label, sub, onClick }: { icon: React.ReactNode; label: string; sub?: string; onClick?: () => void }) {
  return (
    <button onClick={onClick} className="flex min-h-14 w-full items-center gap-3 px-4 py-2 text-left hover:bg-soft">
      <span className="text-primary">{icon}</span>
      <span className="min-w-0 flex-1">
        <span className="block text-base font-medium text-ink">{label}</span>
        {sub && <span className="block truncate text-sm text-muted">{sub}</span>}
      </span>
      <ChevronRight className="size-5 text-faint" aria-hidden />
    </button>
  )
}

function Toggle({ label, on, onChange }: { label: string; on: boolean; onChange: (v: boolean) => void }) {
  return (
    <div className="flex min-h-14 items-center justify-between gap-3 px-4">
      <span className="text-base text-ink">{label}</span>
      <button
        role="switch"
        aria-checked={on}
        aria-label={label}
        onClick={() => onChange(!on)}
        className={`relative h-8 w-14 shrink-0 rounded-full p-1 transition-[background-color] duration-150 ease-out ${on ? 'bg-primary' : 'bg-[#c9d3d0]'}`}
      >
        <span className={`block size-6 rounded-full bg-white shadow transition-transform duration-150 ease-out ${on ? 'translate-x-6' : ''}`} />
      </button>
    </div>
  )
}
