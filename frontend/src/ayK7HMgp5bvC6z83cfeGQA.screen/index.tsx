import React, { useId, useMemo, useState } from 'react'
import { ChevronRight, FileText, History, Search, Siren, X } from 'lucide-react'

import { AppShell } from '../shared/medifind/components/AppShell'
import { Skeleton } from '../shared/medifind/components/Skeleton'
import { localizeBrand, localizeForm, localizeSalt } from '../shared/medifind/i18n/medicineLocale'
import { useT } from '../shared/medifind/i18n/useT'
import { useAsync } from '../shared/medifind/lib/useAsync'
import type { Navigate } from '../shared/medifind/nav'
import { getCriticalMedicines, suggestMedicines } from '../shared/medifind/services/api'
import { useAppStore } from '../shared/medifind/store/useAppStore'
import type { Medicine } from '../shared/medifind/types'

type Props = Partial<typeof args> & { onNavigate?: Navigate }

export default function Home(props: Props) {
  const { query: initialQuery, onNavigate } = { ...args, ...props }
  const t = useT()
  const lang = useAppStore((s) => s.lang)
  const listId = useId()
  const [query, setQuery] = useState(initialQuery)
  const [active, setActive] = useState(0)
  const recent = useAppStore((s) => s.recentSearches)
  const addRecentSearch = useAppStore((s) => s.addRecentSearch)
  const setItems = useAppStore((s) => s.setItems)
  const critical = useAsync(getCriticalMedicines, [])

  const suggestions = useMemo(() => suggestMedicines(query), [query])
  const showList = query.trim().length >= 2

  /** A single-medicine search becomes a one-item list, same flow as a prescription. */
  const pick = (m: Medicine) => {
    addRecentSearch(m.brand)
    setItems([{ id: 'q1', medicineId: m.id, name: m.brand, strength: m.strength, form: m.form, quantity: '1 strip', duration: '—' }])
    onNavigate?.('results', { q: m.brand })
  }
  const searchText = (text: string) => {
    const hit = suggestMedicines(text)[0]
    if (hit) pick(hit)
    else setQuery(text)
  }

  return (
    <AppShell header="home" tab="home" onNavigate={onNavigate} disclaimer>
      <div className="px-4 pb-4 pt-3">
        <h1 className="text-[26px] font-bold leading-tight text-ink">{t('tagline')}</h1>

        {/* Search with typo-tolerant auto-suggest (ARIA combobox) */}
        <div className="relative mt-5">
          <label htmlFor={`${listId}-input`} className="sr-only">
            {t('searchLabel')}
          </label>
          <div className="flex items-center gap-2 rounded-2xl bg-surface px-4 shadow-sm ring-1 ring-line focus-within:ring-2 focus-within:ring-primary">
            <Search className="size-6 shrink-0 text-primary" aria-hidden />
            <input
              id={`${listId}-input`}
              role="combobox"
              aria-expanded={showList}
              aria-controls={listId}
              aria-autocomplete="list"
              aria-activedescendant={showList && suggestions[active] ? `${listId}-${active}` : undefined}
              value={query}
              onChange={(e) => {
                setQuery(e.target.value)
                setActive(0)
              }}
              onKeyDown={(e) => {
                if (e.key === 'ArrowDown') setActive((a) => Math.min(a + 1, suggestions.length - 1))
                if (e.key === 'ArrowUp') setActive((a) => Math.max(a - 1, 0))
                if (e.key === 'Enter' && suggestions[active]) pick(suggestions[active])
                if (e.key === 'Escape') setQuery('')
              }}
              placeholder={t('searchPlaceholder')}
              className="min-h-14 min-w-0 flex-1 bg-transparent text-lg text-ink placeholder:text-faint focus:outline-none"
              autoComplete="off"
            />
            {query && (
              <button
                onClick={() => setQuery('')}
                aria-label={t('clear')}
                className="-mr-2 flex size-11 items-center justify-center rounded-full text-muted hover:bg-soft"
              >
                <X className="size-5" aria-hidden />
              </button>
            )}
          </div>

          {showList && (
            <ul
              id={listId}
              role="listbox"
              aria-label={t('didYouMean')}
              className="absolute inset-x-0 top-full z-20 mt-2 overflow-hidden rounded-2xl bg-surface py-1 shadow-xl ring-1 ring-line"
            >
              {suggestions.length === 0 && (
                <li className="px-4 py-4 text-base text-muted">{t('noSuggestions', { n: query })}</li>
              )}
              {suggestions.map((m, i) => (
                <li key={m.id} id={`${listId}-${i}`} role="option" aria-selected={i === active}>
                  <button
                    onClick={() => pick(m)}
                    onMouseEnter={() => setActive(i)}
                    className={`flex min-h-14 w-full items-center justify-between gap-3 px-4 py-2 text-left ${i === active ? 'bg-primary-soft' : ''}`}
                  >
                    <span className="min-w-0">
                      <span className="block truncate text-base font-semibold text-ink">{localizeBrand(m.brand, lang)}</span>
                      <span className="block truncate text-sm text-muted">
                        {localizeSalt(m.salt, lang)} · {m.strength} · {localizeForm(m.form, lang)}
                      </span>
                    </span>
                    <ChevronRight className="size-5 shrink-0 text-faint" aria-hidden />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>

        {/* Primary actions */}
        <div className="mt-4 grid gap-3">
          <button
            onClick={() => onNavigate?.('prescription')}
            className="flex min-h-16 items-center gap-4 rounded-2xl bg-primary px-4 py-3 text-left text-white shadow-sm transition-[background-color] duration-150 ease-out hover:bg-primary-strong"
          >
            <span className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-white/15">
              <FileText className="size-6" aria-hidden />
            </span>
            <span className="min-w-0 flex-1">
              <span className="block text-base font-semibold">{t('uploadRx')}</span>
              <span className="block text-sm text-white/85">{t('uploadRxSub')}</span>
            </span>
            <ChevronRight className="size-5 shrink-0" aria-hidden />
          </button>

          <div className="flex min-h-16 items-center gap-4 rounded-2xl bg-alert-soft px-4 py-3 ring-1 ring-alert/20">
            <span className="flex size-11 shrink-0 items-center justify-center rounded-xl bg-alert text-white">
              <Siren className="size-6" aria-hidden />
            </span>
            <span className="min-w-0 flex-1">
              <span id="em-label" className="block text-base font-semibold text-ink">
                {t('emergency')}
              </span>
              <span className="block text-sm text-muted">{t('emergencySub')}</span>
            </span>
            <button
              role="switch"
              aria-checked={false}
              aria-labelledby="em-label"
              onClick={() => onNavigate?.('emergency')}
              className="relative h-8 w-14 shrink-0 rounded-full bg-[#c9d3d0] p-1"
            >
              <span className="block size-6 rounded-full bg-white shadow" />
            </button>
          </div>
        </div>

        {/* Recent searches */}
        {recent.length > 0 && (
          <section className="mt-7" aria-labelledby="recent-h">
            <h2 id="recent-h" className="mb-2.5 flex items-center gap-2 text-base font-semibold text-ink">
              <History className="size-4 text-muted" aria-hidden />
              {t('recentSearches')}
            </h2>
            <div className="flex flex-wrap gap-2">
              {recent.map((r) => (
                <button
                  key={r}
                  onClick={() => searchText(r)}
                  className="min-h-11 rounded-full bg-surface px-4 text-base text-ink ring-1 ring-line hover:bg-soft"
                >
                  {localizeBrand(r, lang)}
                </button>
              ))}
            </div>
          </section>
        )}

        {/* Critical medicines */}
        <section className="mt-7" aria-labelledby="crit-h">
          <h2 id="crit-h" className="mb-2.5 text-base font-semibold text-ink">
            {t('criticalMedicines')}
          </h2>
          {critical.state === 'loading' && (
            <div role="status" className="flex flex-wrap gap-2">
              <span className="sr-only">{t('loading')}</span>
              {[96, 120, 88, 132, 104].map((w, i) => (
                <Skeleton key={i} className="h-11 rounded-full" style={{ width: w }} />
              ))}
            </div>
          )}
          {(critical.state === 'error' || critical.state === 'offline') && (
            <button onClick={critical.reload} className="min-h-11 text-base font-semibold text-primary underline">
              {t('retry')}
            </button>
          )}
          {critical.state === 'ready' && (
            <div className="flex flex-wrap gap-2">
              {critical.data!.slice(0, 8).map((m) => (
                <button
                  key={m.id}
                  onClick={() => pick(m)}
                  className="min-h-11 rounded-full bg-primary-soft px-4 text-base font-medium text-primary-strong hover:bg-[#d2ebe8]"
                >
                  {localizeBrand(m.brand, lang)}
                </button>
              ))}
            </div>
          )}
        </section>
      </div>
    </AppShell>
  )
}

export const args = {
  query: '',
}

export const argTypes = {
  query: { control: 'text' },
}
