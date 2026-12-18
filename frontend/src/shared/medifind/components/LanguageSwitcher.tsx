import React, { useEffect, useRef, useState } from 'react'
import { Languages, Check } from 'lucide-react'
import { LANGS } from '../i18n/strings'
import { useAppStore } from '../store/useAppStore'
import { useT } from '../i18n/useT'

export function LanguageSwitcher() {
  const t = useT()
  const lang = useAppStore((s) => s.lang)
  const setLang = useAppStore((s) => s.setLang)
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  const current = LANGS.find((l) => l.code === lang)!

  useEffect(() => {
    if (!open) return
    const close = (e: MouseEvent) => !ref.current?.contains(e.target as Node) && setOpen(false)
    const esc = (e: KeyboardEvent) => e.key === 'Escape' && setOpen(false)
    document.addEventListener('mousedown', close)
    document.addEventListener('keydown', esc)
    return () => {
      document.removeEventListener('mousedown', close)
      document.removeEventListener('keydown', esc)
    }
  }, [open])

  return (
    <div ref={ref} className="relative shrink-0">
      <button
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-label={`${t('language')}: ${current.label}`}
        onClick={() => setOpen((o) => !o)}
        className="flex min-h-11 items-center gap-1.5 rounded-full border border-line bg-surface px-3 text-sm font-semibold text-ink hover:bg-soft"
      >
        <Languages className="size-4 text-primary" aria-hidden />
        {current.short}
      </button>
      {open && (
        <ul
          role="listbox"
          aria-label={t('language')}
          className="absolute right-0 top-full z-[1100] mt-2 w-40 overflow-hidden rounded-2xl border border-line bg-surface py-1 shadow-lg"
        >
          {LANGS.map((l) => (
            <li key={l.code}>
              <button
                role="option"
                aria-selected={l.code === lang}
                onClick={() => {
                  setLang(l.code)
                  setOpen(false)
                }}
                className="flex min-h-11 w-full items-center justify-between px-4 text-left text-base hover:bg-soft"
              >
                {l.label}
                {l.code === lang && <Check className="size-4 text-primary" aria-hidden />}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
