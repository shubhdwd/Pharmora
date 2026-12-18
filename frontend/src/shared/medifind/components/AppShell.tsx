import React, { useState } from 'react'
import {
  ArrowLeft,
  Bell,
  CalendarClock,
  ChevronDown,
  FileText,
  Home,
  MapPin,
  Menu,
  Siren,
  User,
  X,
} from 'lucide-react'
import { localizeLocation } from '../i18n/medicineLocale'
import { useT } from '../i18n/useT'
import { BrandLogo } from '../../BrandLogo'
import { useAppStore } from '../store/useAppStore'
import type { Navigate, RouteName } from '../nav'
import { LanguageSwitcher } from './LanguageSwitcher'
import { Toast } from './Toast'

export type Tab = 'home' | 'alerts' | 'reservations' | 'profile'

/**
 * Full-screen patient app frame: responsive desktop side panel (slide-over
 * drawer on smaller viewports), header, scrolling content, optional sticky
 * action bar, and mobile bottom navigation.
 */
export function AppShell({
  tab,
  title,
  onBack,
  onNavigate,
  header = 'title',
  bottomBar,
  disclaimer = false,
  children,
  headerAction,
}: {
  tab?: Tab | null
  title?: string
  onBack?: () => void
  onNavigate?: Navigate
  header?: 'home' | 'title' | 'none'
  bottomBar?: React.ReactNode
  disclaimer?: boolean
  children: React.ReactNode
  headerAction?: React.ReactNode
}) {
  const t = useT()
  const lang = useAppStore((s) => s.lang)
  const location = useAppStore((s) => s.location)
  const [drawer, setDrawer] = useState(false)
  const showSidebar = !!onNavigate

  const go: Navigate = (to, params) => {
    setDrawer(false)
    onNavigate?.(to, params)
  }

  return (
    <div className="fixed inset-0 flex w-full overflow-hidden bg-canvas">
      {showSidebar && (
        <>
          {/* Side panel, desktop */}
          <aside className="hidden h-full w-64 shrink-0 overflow-hidden border-r border-line bg-surface lg:flex">
            <SidebarBody active={tab ?? null} go={go} />
          </aside>

          {/* Side panel, drawer below lg */}
          {drawer && (
            <div className="fixed inset-0 z-[1100] lg:hidden" role="dialog" aria-modal="true" aria-label="Navigation">
              <div className="absolute inset-0 bg-ink/35" onClick={() => setDrawer(false)} />
              <div className="absolute inset-y-0 left-0 flex w-72 max-w-[85%] border-r border-line bg-surface shadow-xl">
                <SidebarBody active={tab ?? null} go={go} onClose={() => setDrawer(false)} />
              </div>
            </div>
          )}
        </>
      )}

      <div className="relative flex min-w-0 flex-1 flex-col overflow-hidden">
        {header === 'home' && (
          <header className="flex items-center justify-between gap-3 border-b border-line/70 bg-canvas px-4 py-2.5 sm:px-6">
            <div className="flex min-w-0 items-center gap-2">
              {showSidebar && (
                <button
                  type="button"
                  onClick={() => setDrawer(true)}
                  aria-label="Open menu"
                  className="flex size-11 shrink-0 items-center justify-center rounded-full text-ink hover:bg-soft lg:hidden"
                >
                  <Menu className="size-6" aria-hidden />
                </button>
              )}
              <button
                onClick={() => go('location')}
                aria-label={`${t('changeLocation')}: ${location.label}`}
                className="flex min-h-11 min-w-0 items-center gap-2 rounded-full bg-surface px-3 text-left ring-1 ring-line hover:bg-soft"
              >
                <MapPin className="size-5 shrink-0 text-primary" aria-hidden />
                <span className="truncate text-base font-semibold text-ink">{localizeLocation(location.label, lang)}</span>
                <ChevronDown className="size-4 shrink-0 text-muted" aria-hidden />
              </button>
            </div>
            <LanguageSwitcher />
          </header>
        )}

        {header === 'title' && (
          <header className="flex items-center gap-1 border-b border-line/70 bg-canvas px-2 py-2 sm:px-4">
            {onBack ? (
              <button
                onClick={onBack}
                aria-label={t('back')}
                className="flex size-11 shrink-0 items-center justify-center rounded-full text-ink hover:bg-soft"
              >
                <ArrowLeft className="size-6" aria-hidden />
              </button>
            ) : showSidebar ? (
              <button
                type="button"
                onClick={() => setDrawer(true)}
                aria-label="Open menu"
                className="flex size-11 shrink-0 items-center justify-center rounded-full text-ink hover:bg-soft lg:hidden"
              >
                <Menu className="size-6" aria-hidden />
              </button>
            ) : (
              <span className="w-2" />
            )}
            <h1 className="min-w-0 flex-1 truncate text-lg font-semibold text-ink">{title}</h1>
            {headerAction}
            <LanguageSwitcher />
          </header>
        )}

        <main className="min-h-0 flex-1 overflow-y-auto">
          {children}
          {disclaimer && (
            <p className="mx-4 mb-6 mt-2 border-t border-line pt-4 text-sm leading-relaxed text-muted">{t('disclaimer')}</p>
          )}
        </main>

        {bottomBar && <div className="border-t border-line bg-surface px-4 py-3 sm:px-6">{bottomBar}</div>}

        {tab !== undefined && <BottomNav active={tab} onNavigate={go} />}
        <Toast />
      </div>
    </div>
  )
}

function SidebarBody({
  active,
  go,
  onClose,
}: {
  active: Tab | null
  go: Navigate
  onClose?: () => void
}) {
  const t = useT()
  const lang = useAppStore((s) => s.lang)
  const location = useAppStore((s) => s.location)
  const patientName = useAppStore((s) => s.name)
  const alerts = useAppStore((s) => s.alerts.filter((a) => a.triggered).length)
  const activeHolds = useAppStore((s) => s.reservations.filter((r) => ['requested', 'confirmed', 'ready'].includes(r.status)).length)

  const navItems: { route: RouteName; label: string; Icon: typeof Home; badge?: number; urgent?: boolean }[] = [
    { route: 'home', label: t('navHome'), Icon: Home },
    { route: 'prescription', label: t('uploadRx'), Icon: FileText },
    { route: 'alerts', label: t('navAlerts'), Icon: Bell, badge: alerts },
    { route: 'reservations', label: t('navReservations'), Icon: CalendarClock, badge: activeHolds },
    { route: 'profile', label: t('navProfile'), Icon: User },
    { route: 'emergency', label: t('emergencyTitle'), Icon: Siren, urgent: true },
  ]

  return (
    <div className="flex h-full w-full flex-col overflow-hidden bg-surface text-ink">
      <div className="flex items-center justify-between gap-2 px-5 py-5">
        <button type="button" onClick={() => go('home')} className="flex items-center gap-2.5 text-left">
          <BrandLogo size={36} radius={11} />
          <span className="leading-tight">
            <span className="block text-[15px] font-bold text-ink">{t('appName')}</span>
            <span className="block max-w-[140px] truncate text-xs text-muted">{patientName}</span>
          </span>
        </button>
        {onClose && (
          <button
            type="button"
            aria-label="Close menu"
            onClick={onClose}
            className="rounded-xl p-1.5 text-muted hover:bg-soft hover:text-ink"
          >
            <X className="size-5" aria-hidden />
          </button>
        )}
      </div>

      <nav className={`min-h-0 flex-1 space-y-1 px-3 ${onClose ? 'overflow-y-auto' : 'overflow-hidden'}`} aria-label="Patient navigation">
        {navItems.map(({ route, label, Icon, badge, urgent }) => {
          const on = active === route
          return (
            <button
              key={route}
              type="button"
              onClick={() => go(route)}
              aria-current={on ? 'page' : undefined}
              className={`flex min-h-11 w-full items-center gap-3 rounded-xl px-3 py-2 text-left text-sm font-medium transition-colors duration-150 ${
                on
                  ? 'bg-primary-soft font-semibold text-primary-strong'
                  : urgent
                    ? 'text-alert hover:bg-alert-soft'
                    : 'text-ink/85 hover:bg-soft hover:text-ink'
              }`}
            >
              <Icon className={`size-[18px] shrink-0 ${on ? 'text-primary' : urgent ? 'text-alert' : 'text-muted'}`} aria-hidden />
              <span className="min-w-0 flex-1 truncate">{label}</span>
              {!!badge && (
                <span className="rounded-full bg-out px-1.5 py-0.5 text-xs font-semibold leading-none text-white">
                  {badge}
                </span>
              )}
            </button>
          )
        })}
      </nav>

      <div className="border-t border-line p-3">
        <button
          type="button"
          onClick={() => go('location')}
          className="flex w-full items-start gap-2.5 rounded-xl bg-canvas p-3 text-left ring-1 ring-line/80 hover:bg-soft"
        >
          <MapPin className="mt-0.5 size-4 shrink-0 text-primary" aria-hidden />
          <span className="min-w-0 flex-1">
            <span className="block truncate text-sm font-semibold text-ink">{localizeLocation(location.label, useAppStore.getState().lang)}</span>
            <span className="block text-xs text-primary">{t('changeLocation')}</span>
          </span>
        </button>
      </div>
    </div>
  )
}

function BottomNav({ active, onNavigate }: { active: Tab | null; onNavigate?: Navigate }) {
  const t = useT()
  const alerts = useAppStore((s) => s.alerts.filter((a) => a.triggered).length)
  const activeHolds = useAppStore((s) => s.reservations.filter((r) => ['requested', 'confirmed', 'ready'].includes(r.status)).length)
  const items: { id: Tab; label: string; Icon: typeof Home; badge?: number }[] = [
    { id: 'home', label: t('navHome'), Icon: Home },
    { id: 'alerts', label: t('navAlerts'), Icon: Bell, badge: alerts },
    { id: 'reservations', label: t('navReservations'), Icon: CalendarClock, badge: activeHolds },
    { id: 'profile', label: t('navProfile'), Icon: User },
  ]
  return (
    <nav aria-label="Main" className="grid grid-cols-4 border-t border-line bg-surface pb-[max(0.25rem,env(safe-area-inset-bottom))] lg:hidden">
      {items.map(({ id, label, Icon, badge }) => {
        const on = active === id
        return (
          <button
            key={id}
            onClick={() => onNavigate?.(id)}
            aria-current={on ? 'page' : undefined}
            className={`relative flex min-h-16 flex-col items-center justify-center gap-0.5 text-xs font-semibold ${
              on ? 'text-primary' : 'text-muted hover:text-ink'
            }`}
          >
            <span className={`relative flex h-8 w-14 items-center justify-center rounded-full ${on ? 'bg-primary-soft' : ''}`}>
              <Icon className="size-[22px]" aria-hidden />
              {!!badge && (
                <span className="absolute -top-0.5 right-2 flex min-w-4 items-center justify-center rounded-full bg-out px-1 text-[11px] leading-4 text-white">
                  {badge}
                  <span className="sr-only"> new</span>
                </span>
              )}
            </span>
            <span className="max-w-full truncate px-1">{label}</span>
          </button>
        )
      })}
    </nav>
  )
}
