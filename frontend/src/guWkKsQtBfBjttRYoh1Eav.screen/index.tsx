import React, { useEffect, useState } from 'react'
import { Check, Cog, Database, Trash2 } from 'lucide-react'

import { Shell } from '../shared/pharmacy/components/Shell'
import { Button, Card, CardHeader, ErrorState, Field, Modal, PageHeader, SkeletonRows, cn, inputCls } from '../shared/pharmacy/components/ui'
import type { Navigate } from '../shared/pharmacy/nav'
import { disconnectAndDelete, getSettings, saveSettings } from '../shared/pharmacy/services/api'
import { usePharmacyStore } from '../shared/pharmacy/store'
import type { Settings as SettingsType } from '../shared/pharmacy/types'
import { useAsync } from '../shared/pharmacy/useAsync'
import { DataSyncPanel } from './components/DataSyncPanel'

type Props = Partial<typeof args> & { onNavigate?: Navigate; initialTab?: 'general' | 'sync' }

export default function Settings(props: Props) {
  const { state, onNavigate, initialTab } = { ...args, ...props }
  const { state: load, data, reload } = useAsync(getSettings, [], state === 'default' ? null : state)
  const { bump, notify } = usePharmacyStore()
  const [tab, setTab] = useState<'general' | 'sync'>(initialTab ?? 'general')
  const [form, setForm] = useState<SettingsType | null>(null)
  const [saving, setSaving] = useState(false)
  const [confirmReset, setConfirmReset] = useState(false)

  useEffect(() => {
    if (initialTab) setTab(initialTab)
  }, [initialTab])

  useEffect(() => {
    if (data) setForm(data)
  }, [data])

  const save = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!form) return
    setSaving(true)
    await saveSettings(form)
    setSaving(false)
    bump()
    notify('Settings saved')
  }

  return (
    <Shell active="settings" onNavigate={onNavigate}>
      <PageHeader title="Settings & sync" helper="Manage your pharmacy profile, timings, and billing software data sync." />

      <div className="mt-5 inline-flex gap-1 rounded-xl border border-border bg-surface p-1" role="tablist" aria-label="Settings sections">
        <button
          type="button"
          role="tab"
          aria-selected={tab === 'general'}
          onClick={() => setTab('general')}
          className={cn(
            'inline-flex h-9 items-center gap-2 rounded-lg px-4 text-sm font-medium transition-colors',
            tab === 'general' ? 'bg-primary text-white' : 'text-muted hover:text-text',
          )}
        >
          <Cog className="size-4" aria-hidden />
          General
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === 'sync'}
          onClick={() => setTab('sync')}
          className={cn(
            'inline-flex h-9 items-center gap-2 rounded-lg px-4 text-sm font-medium transition-colors',
            tab === 'sync' ? 'bg-primary text-white' : 'text-muted hover:text-text',
          )}
        >
          <Database className="size-4" aria-hidden />
          Data sync
        </button>
      </div>

      {tab === 'sync' ? (
        <DataSyncPanel forcedState={state} />
      ) : load === 'error' ? (
        <Card className="mt-6"><ErrorState onRetry={reload} /></Card>
      ) : load === 'loading' || !form ? (
        <Card className="mt-6"><SkeletonRows rows={6} /></Card>
      ) : (
        <form onSubmit={save} className="mt-6 space-y-6">
          <Card className="p-6">
            <CardHeader title="Pharmacy profile" helper="Shown to patients searching nearby." />
            <div className="mt-4 grid gap-4 sm:grid-cols-2">
              <Field label="Pharmacy name" htmlFor="set-name">
                <input id="set-name" value={form.pharmacyName} onChange={(e) => setForm({ ...form, pharmacyName: e.target.value })} className={inputCls} />
              </Field>
              <Field label="Licence number" htmlFor="set-lic">
                <input id="set-lic" value={form.licence} onChange={(e) => setForm({ ...form, licence: e.target.value })} className={inputCls} />
              </Field>
              <div className="sm:col-span-2">
                <Field label="Address" htmlFor="set-addr">
                  <input id="set-addr" value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} className={inputCls} />
                </Field>
              </div>
              <Field label="Opens at" htmlFor="set-open">
                <input id="set-open" type="time" value={form.opensAt} onChange={(e) => setForm({ ...form, opensAt: e.target.value })} className={inputCls} />
              </Field>
              <Field label="Closes at" htmlFor="set-close">
                <input id="set-close" type="time" value={form.closesAt} onChange={(e) => setForm({ ...form, closesAt: e.target.value })} className={inputCls} />
              </Field>
            </div>
            <div className="mt-5 flex justify-end">
              <Button type="submit" variant="primary" icon={Check} disabled={saving}>
                {saving ? 'Saving…' : 'Save changes'}
              </Button>
            </div>
          </Card>

          <Card className="flex flex-wrap items-center justify-between gap-4 border-danger/30 p-6">
            <div>
              <h2 className="text-base font-semibold text-danger">Disconnect and delete</h2>
              <p className="mt-0.5 text-sm text-muted">Clears pharmacy-side settings and session from this device.</p>
            </div>
            <Button variant="danger" icon={Trash2} onClick={() => setConfirmReset(true)}>
              Disconnect &amp; reset
            </Button>
          </Card>
        </form>
      )}

      <Modal
        open={confirmReset}
        onClose={() => setConfirmReset(false)}
        title="Disconnect pharmacy?"
        footer={
          <>
            <Button onClick={() => setConfirmReset(false)}>Cancel</Button>
            <Button
              variant="danger"
              onClick={async () => {
                await disconnectAndDelete()
                setConfirmReset(false)
                window.location.assign('/')
              }}
            >
              Disconnect
            </Button>
          </>
        }
      >
        <p className="text-sm text-muted">This removes your pharmacy session and local changes and returns you to the landing page.</p>
      </Modal>
    </Shell>
  )
}

export const args = {
  state: 'default',
}
