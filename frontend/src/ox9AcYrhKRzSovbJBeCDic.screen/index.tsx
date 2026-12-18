import React, { useEffect, useMemo, useState } from 'react'
import { BellPlus, BellRing, Bell, PackageCheck, Trash2 } from 'lucide-react'

import { AppShell } from '../shared/medifind/components/AppShell'
import { BottomSheet } from '../shared/medifind/components/BottomSheet'
import { Button } from '../shared/medifind/components/Button'
import { EmptyState } from '../shared/medifind/components/EmptyState'
import { localizeBrand, localizePharmacyName, localizeSalt } from '../shared/medifind/i18n/medicineLocale'
import { timeAgo, useT } from '../shared/medifind/i18n/useT'
import type { Navigate } from '../shared/medifind/nav'
import { markNotificationRead, medicineById, pharmacyById, removeAlert, saveAlert, suggestMedicines } from '../shared/medifind/services/api'
import { useAppStore } from '../shared/medifind/store/useAppStore'

type Props = Partial<typeof args> & { onNavigate?: Navigate }

export default function Alerts(props: Props) {
  const { state, createFor, onNavigate } = { ...args, ...props }
  const t = useT()
  const stored = useAppStore((s) => s.alerts)
  const location = useAppStore((s) => s.location)
  const addAlert = useAppStore((s) => s.addAlert)
  const deleteAlert = useAppStore((s) => s.removeAlert)
  const syncFromBackend = useAppStore((s) => s.syncFromBackend)
  const showToast = useAppStore((s) => s.showToast)
  useEffect(() => {
    void syncFromBackend()
  }, [syncFromBackend])
  const alerts = state === 'empty' ? [] : stored
  const triggered = alerts.filter((a) => a.triggered)

  // Create sheet — opened directly when arriving from "Notify me".
  const [sheet, setSheet] = useState(!!createFor)
  const [query, setQuery] = useState(medicineById(createFor)?.brand ?? '')
  const [picked, setPicked] = useState<string | null>(createFor || null)
  const [radius, setRadius] = useState(3)
  useEffect(() => {
    if (!createFor) return
    setSheet(true)
    setPicked(createFor)
    setQuery(medicineById(createFor)?.brand ?? '')
  }, [createFor])
  const matches = useMemo(() => (picked ? [] : suggestMedicines(query)), [query, picked])

  const create = async () => {
    const m = medicineById(picked)
    if (!m) return
    const areaCode = `${location.lat.toFixed(2)}:${location.lng.toFixed(2)}`
    const res = await saveAlert({ medicineId: m.id, areaCode }).catch(() => null)
    addAlert({ medicineId: m.id, medicineName: m.brand, radiusKm: radius }, res?.id)
    setSheet(false)
    setPicked(null)
    setQuery('')
    showToast(t('alertCreated'))
  }

  return (
    <AppShell
      title={t('alertsTitle')}
      tab="alerts"
      onNavigate={onNavigate}
      headerAction={
        <button
          onClick={() => setSheet(true)}
          aria-label={t('createAlert')}
          className="flex size-11 items-center justify-center rounded-full text-primary hover:bg-primary-soft"
        >
          <BellPlus className="size-6" aria-hidden />
        </button>
      }
    >
      {alerts.length === 0 ? (
        <EmptyState icon={<Bell className="size-7" aria-hidden />} title={t('noAlerts')} body={t('noAlertsBody')}>
          <Button onClick={() => setSheet(true)}>
            <BellPlus className="size-5" aria-hidden />
            {t('createAlert')}
          </Button>
        </EmptyState>
      ) : (
        <div className="space-y-5 px-4 pb-6 pt-4">
          {/* Back-in-stock notifications */}
          {triggered.map((a) => {
            const p = pharmacyById(a.triggered!.pharmacyId)
            return (
              <article key={`n-${a.id}`} role="status" className="rounded-2xl bg-ok-soft p-4 ring-1 ring-ok/25">
                <p className="flex items-center gap-2 text-sm font-semibold text-ok">
                  <PackageCheck className="size-5" aria-hidden />
                  {t('backInStock')} · {timeAgo(a.triggered!.at, t)}
                </p>
                <p className="mt-1.5 text-lg font-semibold text-ink">{t('backInStockBody', { n: localizeBrand(a.medicineName, useAppStore.getState().lang) })}</p>
                <p className="text-base text-muted">{p ? localizePharmacyName(p.name, useAppStore.getState().lang) : ''}</p>
                <div className="mt-3 flex gap-2">
                  <Button className="flex-1" onClick={() => onNavigate?.('pharmacy', { id: a.triggered!.pharmacyId })}>
                    {t('viewDetails')}
                  </Button>
                  {a.triggered!.notificationId && !a.triggered!.isRead && (
                    <Button
                      variant="secondary"
                      onClick={async () => {
                        await markNotificationRead(a.triggered!.notificationId!)
                        void syncFromBackend()
                      }}
                    >
                      Mark read
                    </Button>
                  )}
                </div>
              </article>
            )
          })}

          <ul className="divide-y divide-line rounded-2xl bg-surface ring-1 ring-line/70">
            {alerts.map((a) => (
              <li key={a.id} className="flex items-center gap-3 py-3 pl-4 pr-2">
                <span className={`flex size-10 shrink-0 items-center justify-center rounded-xl ${a.triggered ? 'bg-ok-soft text-ok' : 'bg-primary-soft text-primary'}`}>
                  {a.triggered ? <BellRing className="size-5" aria-hidden /> : <Bell className="size-5" aria-hidden />}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block text-base font-semibold text-ink">{localizeBrand(a.medicineName, useAppStore.getState().lang)}</span>
                  <span className="block text-sm text-muted">{t('watching', { n: a.radiusKm })}</span>
                </span>
                <button
                  onClick={async () => {
                    await removeAlert(a.id).catch(() => null)
                    deleteAlert(a.id)
                  }}
                  aria-label={`${t('deleteAlert')}: ${a.medicineName}`}
                  className="flex size-11 shrink-0 items-center justify-center rounded-full text-muted hover:bg-out-soft hover:text-out"
                >
                  <Trash2 className="size-5" aria-hidden />
                </button>
              </li>
            ))}
          </ul>
        </div>
      )}

      <BottomSheet open={sheet} onClose={() => setSheet(false)} title={t('createAlert')}>
        <label htmlFor="alert-med" className="text-sm font-medium text-muted">
          {t('alertMedicine')}
        </label>
        <input
          id="alert-med"
          value={query}
          onChange={(e) => {
            setQuery(e.target.value)
            setPicked(null)
          }}
          placeholder={t('searchPlaceholder')}
          className="mt-1 min-h-12 w-full rounded-xl border border-line px-3 text-base focus:border-primary focus:outline-none"
        />
        {matches.length > 0 && (
          <ul className="mt-2 divide-y divide-line rounded-xl ring-1 ring-line">
            {matches.slice(0, 4).map((m) => (
              <li key={m.id}>
                <button
                  onClick={() => {
                    setPicked(m.id)
                    setQuery(localizeBrand(m.brand, useAppStore.getState().lang))
                  }}
                  className="flex min-h-12 w-full flex-col justify-center px-3 text-left hover:bg-soft"
                >
                  <span className="text-base font-medium text-ink">{localizeBrand(m.brand, useAppStore.getState().lang)}</span>
                  <span className="text-sm text-muted">{localizeSalt(m.salt, useAppStore.getState().lang)} · {m.strength}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
        <fieldset className="mt-4">
          <legend className="mb-2 text-sm font-medium text-muted">{t('alertRadius')}</legend>
          <div role="radiogroup" className="grid grid-cols-3 gap-2">
            {[1, 3, 5].map((km) => (
              <button
                key={km}
                role="radio"
                aria-checked={radius === km}
                onClick={() => setRadius(km)}
                className={`min-h-12 rounded-2xl border text-base font-semibold ${
                  radius === km ? 'border-primary bg-primary-soft text-primary-strong' : 'border-line bg-surface text-ink hover:bg-soft'
                }`}
              >
                {km} km
              </button>
            ))}
          </div>
        </fieldset>
        <Button className="mt-5 w-full" disabled={!picked} onClick={create}>
          {t('createAlert')}
        </Button>
      </BottomSheet>
    </AppShell>
  )
}

export const args = {
  state: 'default',
  createFor: '',
}

export const argTypes = {
  state: { control: 'radio', options: ['default', 'empty'] },
  createFor: { control: 'select', options: ['', 'm17', 'm29', 'm26'] },
}
