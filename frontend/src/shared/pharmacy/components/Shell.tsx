import React, { useEffect, useMemo, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import {
  AlertTriangle,
  Bell,
  CalendarClock,
  ChevronDown,
  Cog,
  HeartHandshake,
  LayoutDashboard,
  LogOut,
  Map as MapIcon,
  Menu,
  MoreHorizontal,
  Package,
  RefreshCw,
  Search,
  X,
  type LucideIcon,
} from 'lucide-react'
import type { Navigate, PharmacyRoute } from '../nav'
import { BrandLogo } from '../../BrandLogo'
import { useT, type Lang, type StringKey } from '../i18n'
import { usePharmacyStore } from '../store'
import {
  getAlertsSync,
  getSettingsSync,
  getSyncStatusSync,
  medicineById,
  pendingReservationCount,
  runSync,
  searchMedicinesSync,
  signOut,
} from '../services/api'
import { cn, timeAgo } from './ui'
import { Toast } from './Toast'

const NAV: { route: PharmacyRoute; key: StringKey; icon: LucideIcon }[] = [
  { route: 'overview', key: 'overview', icon: LayoutDashboard },
  { route: 'inventory', key: 'inventory', icon: Package },
  { route: 'alerts', key: 'alerts', icon: AlertTriangle },
  { route: 'surplus', key: 'surplus', icon: HeartHandshake },
  { route: 'reservations', key: 'reservations', icon: CalendarClock },
  { route: 'map', key: 'map', icon: MapIcon },
  { route: 'settings', key: 'settings', icon: Cog },
]

const TABS: PharmacyRoute[] = ['overview', 'inventory', 'alerts', 'reservations']

export function Shell({ active, onNavigate, children }: { active: PharmacyRoute; onNavigate?: Navigate; children: React.ReactNode }) {
  const t = useT()
  const [drawer, setDrawer] = useState(false)
  const mainRef = useRef<HTMLElement>(null)
  const version = usePharmacyStore((s) => s.version)
  const counts = useMemo(() => {
    const alerts = getAlertsSync().filter((a) => a.state === 'open')
    return { alerts: alerts.filter((a) => a.risk === 'high').length, reservations: pendingReservationCount(), list: alerts.slice(0, 5) }
  }, [version])
  const badge: Partial<Record<PharmacyRoute, number>> = { alerts: counts.alerts, reservations: counts.reservations }
  const go: Navigate = (r, p) => {
    setDrawer(false)
    onNavigate?.(r, p)
  }

  useEffect(() => {
    if (typeof window !== 'undefined') window.scrollTo(0, 0)
    mainRef.current?.scrollTo(0, 0)
  }, [active])

  return (
    <div className="fixed inset-0 flex w-full overflow-hidden bg-bg text-text">
      {/* Sidebar, desktop */}
      <aside className="hidden h-full w-64 shrink-0 overflow-hidden lg:flex">
        <SidebarBody active={active} go={go} badge={badge} />
      </aside>

      {/* Sidebar, drawer below lg */}
      <AnimatePresence>
        {drawer && (
          <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true" aria-label="Navigation">
            <motion.div className="absolute inset-0 bg-text/40" onClick={() => setDrawer(false)} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.2 }} />
            <motion.div
              className="absolute inset-y-0 left-0 flex w-72 max-w-[85%]"
              initial={{ x: -40, opacity: 0 }}
              animate={{ x: 0, opacity: 1 }}
              exit={{ x: -40, opacity: 0 }}
              transition={{ duration: 0.25, ease: [0.23, 1, 0.32, 1] }}
            >
              <SidebarBody active={active} go={go} badge={badge} onClose={() => setDrawer(false)} />
            </motion.div>
          </div>
        )}
      </AnimatePresence>

      <div className="flex h-full min-h-0 min-w-0 flex-1 flex-col overflow-hidden">
        <TopBar onMenu={() => setDrawer(true)} go={go} alerts={counts.list} pending={counts.reservations} />
        <main ref={mainRef} className="min-h-0 flex-1 overflow-y-auto">
          <div className="w-full px-4 pb-24 pt-6 sm:px-6 lg:px-8 lg:pb-10">{children}</div>
        </main>

        {/* Bottom tabs, phone */}
        <nav className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-5 border-t border-border bg-surface md:hidden" aria-label="Primary">
          {TABS.map((r) => {
            const item = NAV.find((n) => n.route === r)!
            const on = active === r
            return (
              <button key={r} type="button" onClick={() => go(r)} aria-current={on ? 'page' : undefined} className={cn('relative flex flex-col items-center gap-0.5 py-2 text-[11px] font-medium', on ? 'text-primary' : 'text-muted')}>
                <item.icon className="size-5" aria-hidden />
                <span className="max-w-full truncate px-1">{t(item.key)}</span>
                {!!badge[r] && <span className="absolute right-[22%] top-1 min-w-4 rounded-full bg-danger px-1 text-[10px] font-semibold leading-4 text-white">{badge[r]}</span>}
              </button>
            )
          })}
          <button type="button" onClick={() => setDrawer(true)} className={cn('flex flex-col items-center gap-0.5 py-2 text-[11px] font-medium', !TABS.includes(active) ? 'text-primary' : 'text-muted')}>
            <MoreHorizontal className="size-5" aria-hidden />
            {t('more')}
          </button>
        </nav>
      </div>
      <Toast />
    </div>
  )
}

function SidebarBody({ active, go, badge, onClose }: { active: PharmacyRoute; go: Navigate; badge: Partial<Record<PharmacyRoute, number>>; onClose?: () => void }) {
  const t = useT()
  const version = usePharmacyStore((s) => s.version)
  const { settings, sync } = useMemo(() => ({ settings: getSettingsSync(), sync: getSyncStatusSync() }), [version])
  return (
    <div className="flex h-full w-full flex-col overflow-hidden bg-sidebar text-sidebar-text">
      <div className="flex items-center justify-between gap-2 px-5 py-3.5">
        <div className="flex items-center gap-2.5">
          <BrandLogo size={34} radius={10} />
          <span className="leading-tight">
            <span className="block text-[15px] font-semibold text-white">Pharmora</span>
            <span className="block text-xs text-sidebar-text/70">Pharmacy</span>
          </span>
        </div>
        {onClose && (
          <button type="button" aria-label="Close menu" onClick={onClose} className="rounded-lg p-1.5 text-sidebar-text/80 hover:bg-white/10">
            <X className="size-5" aria-hidden />
          </button>
        )}
      </div>
      <nav className={cn('min-h-0 flex-1 space-y-0.5 px-3', onClose ? 'overflow-y-auto' : 'overflow-hidden')} aria-label="Main">
        {NAV.map((n) => {
          const on = n.route === active
          return (
            <button
              key={n.route}
              type="button"
              onClick={() => go(n.route)}
              aria-current={on ? 'page' : undefined}
              className={cn(
                'flex w-full items-center gap-3 rounded-xl px-3 py-1.5 text-left text-sm transition-colors duration-150 focus-visible:outline-white',
                on ? 'bg-sidebar-active font-medium text-white' : 'text-sidebar-text/85 hover:bg-white/5 hover:text-white',
              )}
            >
              <n.icon className="size-[18px] shrink-0" aria-hidden />
              <span className="min-w-0 flex-1 truncate">{t(n.key)}</span>
              {!!badge[n.route] && (
                <span className="rounded-full bg-white/15 px-1.5 text-xs font-semibold tabular text-white" aria-label={`${badge[n.route]} need attention`}>
                  {badge[n.route]}
                </span>
              )}
            </button>
          )
        })}
      </nav>
      <div className="mx-3 mb-3 mt-2 rounded-xl bg-white/5 p-2.5">
        <p className="truncate text-sm font-medium text-white">{settings.pharmacyName}</p>
        <p className="truncate text-xs text-sidebar-text/70">{settings.address.split(',').slice(-2).join(',').trim()}</p>
        <p className="mt-2 inline-flex items-center gap-1.5 rounded-full bg-white/10 px-2 py-0.5 text-xs text-white">
          <span className={cn('size-1.5 rounded-full', sync.health === 'healthy' ? 'bg-[#4ade80]' : 'bg-[#fbbf24]')} aria-hidden />
          {sync.health === 'healthy' ? 'Synced' : 'Sync issues'} · {timeAgo(sync.lastSync)}
        </p>
      </div>
    </div>
  )
}

function TopBar({ onMenu, go, alerts, pending }: { onMenu: () => void; go: Navigate; alerts: ReturnType<typeof getAlertsSync>; pending: number }) {
  const t = useT()
  const { lang, setLang, version, bump, notify } = usePharmacyStore()
  const sync = useMemo(() => getSyncStatusSync(), [version])
  const [syncing, setSyncing] = useState(false)
  const [menu, setMenu] = useState<'bell' | 'profile' | null>(null)

  const doSync = async () => {
    setSyncing(true)
    await runSync()
    setSyncing(false)
    bump()
    notify('Sync complete — stock updated from your billing software')
  }

  return (
    <header className="relative z-20 flex h-16 shrink-0 items-center gap-2 border-b border-border bg-surface px-3 sm:gap-3 sm:px-6">
      <button type="button" onClick={onMenu} aria-label="Open menu" className="rounded-xl p-2 text-muted hover:bg-bg lg:hidden">
        <Menu className="size-5" aria-hidden />
      </button>
      <GlobalSearch go={go} placeholder={t('search')} />
      <div className="ml-auto flex items-center gap-1 sm:gap-2">
        <div className="hidden items-center gap-2 rounded-xl border border-border py-1 pl-3 pr-1 md:flex">
          <span className="whitespace-nowrap text-sm text-muted">
            {t('lastSynced')} <span className="font-medium text-text">{timeAgo(sync.lastSync)}</span>
          </span>
          <button type="button" onClick={doSync} disabled={syncing} className="inline-flex h-7 items-center gap-1.5 whitespace-nowrap rounded-lg bg-primary-tint px-2.5 text-sm font-medium text-primary-dark hover:bg-primary hover:text-white disabled:opacity-70">
            <RefreshCw className={cn('size-3.5', syncing && 'animate-spin')} aria-hidden />
            {syncing ? t('syncing') : t('syncNow')}
          </button>
        </div>
        <button type="button" onClick={doSync} disabled={syncing} aria-label={t('syncNow')} className="rounded-xl p-2 text-muted hover:bg-bg md:hidden">
          <RefreshCw className={cn('size-5', syncing && 'animate-spin')} aria-hidden />
        </button>

        <div className="relative">
          <button type="button" aria-label={`Notifications, ${alerts.length + pending} new`} aria-expanded={menu === 'bell'} onClick={() => setMenu(menu === 'bell' ? null : 'bell')} className="relative rounded-xl p-2 text-muted hover:bg-bg">
            <Bell className="size-5" aria-hidden />
            {alerts.length + pending > 0 && <span className="absolute right-1.5 top-1.5 size-2 rounded-full bg-danger ring-2 ring-surface" aria-hidden />}
          </button>
          <Popover open={menu === 'bell'} onClose={() => setMenu(null)} className="w-[min(22rem,calc(100vw-1.5rem))]">
            <p className="px-4 pb-2 pt-3 text-sm font-semibold">Notifications</p>
            {pending > 0 && (
              <button type="button" onClick={() => { setMenu(null); go('reservations') }} className="flex w-full items-start gap-3 px-4 py-2.5 text-left hover:bg-bg">
                <CalendarClock className="mt-0.5 size-4 shrink-0 text-info" aria-hidden />
                <span className="text-sm">{pending} reservation{pending > 1 ? 's' : ''} waiting for your reply</span>
              </button>
            )}
            {alerts.map((a) => (
              <button key={a.id} type="button" onClick={() => { setMenu(null); go('alerts') }} className="flex w-full items-start gap-3 px-4 py-2.5 text-left hover:bg-bg">
                <AlertTriangle className={cn('mt-0.5 size-4 shrink-0', a.risk === 'high' ? 'text-danger' : 'text-warning')} aria-hidden />
                <span className="min-w-0 text-sm">
                  <span className="font-medium">{medicineById(a.medicineId).brand}</span> — {a.kind === 'shortage' ? 'shortage risk' : `expires in ${a.daysToExpiry} days`}
                </span>
              </button>
            ))}
            <button type="button" onClick={() => { setMenu(null); go('alerts') }} className="w-full border-t border-border px-4 py-2.5 text-left text-sm font-medium text-primary hover:bg-bg">
              View all alerts
            </button>
          </Popover>
        </div>

        <label className="sr-only" htmlFor="lang">Language</label>
        <select id="lang" value={lang} onChange={(e) => setLang(e.target.value as Lang)} className="h-9 rounded-xl border border-border bg-surface px-2 text-sm text-text">
          <option value="en">EN</option>
          <option value="hi">हिं</option>
          <option value="mr">मरा</option>
        </select>

        <div className="relative">
          <button type="button" aria-expanded={menu === 'profile'} aria-label="Profile menu" onClick={() => setMenu(menu === 'profile' ? null : 'profile')} className="flex items-center gap-1 rounded-xl p-1 hover:bg-bg">
            <span className="flex size-8 items-center justify-center rounded-full bg-primary text-sm font-semibold text-white">RP</span>
            <ChevronDown className="hidden size-4 text-muted sm:block" aria-hidden />
          </button>
          <Popover open={menu === 'profile'} onClose={() => setMenu(null)} className="w-56">
            <div className="border-b border-border px-4 py-3">
              <p className="text-sm font-medium">Rajesh Patil</p>
              <p className="text-xs text-muted">Owner</p>
            </div>
            <button type="button" onClick={() => { setMenu(null); go('settings') }} className="flex w-full items-center gap-2 px-4 py-2.5 text-sm hover:bg-bg">
              <Cog className="size-4 text-muted" aria-hidden /> {t('settings')}
            </button>
            <button type="button" onClick={() => { setMenu(null); signOut(); window.location.assign('/') }} className="flex w-full items-center gap-2 px-4 py-2.5 text-sm text-danger hover:bg-bg">
              <LogOut className="size-4" aria-hidden /> {t('signOut')}
            </button>
          </Popover>
        </div>
      </div>
    </header>
  )
}

function GlobalSearch({ go, placeholder }: { go: Navigate; placeholder: string }) {
  const [q, setQ] = useState('')
  const [hi, setHi] = useState(0)
  const results = useMemo(() => searchMedicinesSync(q), [q])
  const pick = (id: string) => {
    setQ('')
    go('inventory', { medicineId: id })
  }
  return (
    <div className="relative min-w-0 flex-1 sm:max-w-md">
      <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" aria-hidden />
      <input
        type="search"
        value={q}
        onChange={(e) => { setQ(e.target.value); setHi(0) }}
        onKeyDown={(e) => {
          if (e.key === 'ArrowDown') { e.preventDefault(); setHi((h) => Math.min(h + 1, results.length - 1)) }
          if (e.key === 'ArrowUp') { e.preventDefault(); setHi((h) => Math.max(h - 1, 0)) }
          if (e.key === 'Enter' && results[hi]) pick(results[hi].id)
          if (e.key === 'Escape') setQ('')
        }}
        placeholder={placeholder}
        aria-label="Search medicines"
        role="combobox"
        aria-expanded={results.length > 0}
        aria-controls="global-search-results"
        className="h-10 w-full rounded-xl border border-border bg-bg pl-9 pr-3 text-sm placeholder:text-muted focus:border-primary focus:bg-surface focus:outline-none focus:ring-2 focus:ring-primary/20"
      />
      {results.length > 0 && (
        <ul id="global-search-results" role="listbox" className="absolute left-0 right-0 top-12 overflow-hidden rounded-xl border border-border bg-surface py-1 shadow-lg">
          {results.map((m, i) => (
            <li key={m.id} role="option" aria-selected={i === hi}>
              <button type="button" onMouseEnter={() => setHi(i)} onClick={() => pick(m.id)} className={cn('flex w-full items-baseline justify-between gap-3 px-3 py-2 text-left', i === hi && 'bg-bg')}>
                <span className="min-w-0 truncate text-sm font-medium">{m.brand} <span className="font-normal text-muted">{m.strength}</span></span>
                <span className="shrink-0 truncate text-xs text-muted">{m.salt}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

function Popover({ open, onClose, className, children }: { open: boolean; onClose: () => void; className?: string; children: React.ReactNode }) {
  const ref = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!open) return
    const h = (e: MouseEvent) => ref.current && !ref.current.parentElement?.contains(e.target as Node) && onClose()
    const k = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    document.addEventListener('mousedown', h)
    document.addEventListener('keydown', k)
    return () => {
      document.removeEventListener('mousedown', h)
      document.removeEventListener('keydown', k)
    }
  }, [open, onClose])
  return (
    <AnimatePresence>
      {open && (
        <motion.div
          ref={ref}
          initial={{ opacity: 0, scale: 0.96, y: -4 }}
          animate={{ opacity: 1, scale: 1, y: 0 }}
          exit={{ opacity: 0, scale: 0.96, y: -4 }}
          transition={{ duration: 0.15, ease: [0.23, 1, 0.32, 1] }}
          style={{ transformOrigin: 'top right' }}
          className={cn('absolute right-0 top-11 overflow-hidden rounded-xl border border-border bg-surface pb-1 shadow-lg', className)}
        >
          {children}
        </motion.div>
      )}
    </AnimatePresence>
  )
}
