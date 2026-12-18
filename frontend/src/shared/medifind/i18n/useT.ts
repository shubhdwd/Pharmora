import { useCallback } from 'react'
import { useAppStore } from '../store/useAppStore'
import { FALLBACK, STRINGS, type StringKey } from './strings'

/** Translate a key in the current language, falling back to English. */
export function useT() {
  const lang = useAppStore((s) => s.lang)
  return useCallback(
    (key: StringKey, vars?: { n?: string | number }) => {
      const raw = STRINGS[lang][key] ?? FALLBACK[key]
      return vars?.n !== undefined ? raw.replace('{n}', String(vars.n)) : raw
    },
    [lang],
  )
}

export type T = ReturnType<typeof useT>

/** "10 min ago" / "3 hr ago", localised. */
export function timeAgo(iso: string, t: T) {
  const mins = Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60000))
  if (mins < 1) return t('justNow')
  if (mins < 60) return t('minAgo', { n: mins })
  return t('hrAgo', { n: Math.round(mins / 60) })
}
