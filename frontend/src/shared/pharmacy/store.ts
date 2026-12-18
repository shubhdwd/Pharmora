import { create } from 'zustand'
import type { Lang } from './i18n'
import { readShared, writeShared } from '../medifind/storageKeys'

type Toast = { id: number; message: string; tone?: 'success' | 'info' | 'danger' }

interface PharmacyState {
  lang: Lang
  setLang: (l: Lang) => void
  toast: Toast | null
  notify: (message: string, tone?: Toast['tone']) => void
  clearToast: () => void
  /** Bumped after every write so open screens reload their data. */
  version: number
  bump: () => void
}

export const usePharmacyStore = create<PharmacyState>((set) => ({
  lang: readShared<Lang>('medifind.pharmacy.lang', 'en'),
  setLang: (lang) => {
    writeShared('medifind.pharmacy.lang', lang)
    set({ lang })
  },
  toast: null,
  notify: (message, tone = 'success') => set({ toast: { id: Date.now(), message, tone } }),
  clearToast: () => set({ toast: null }),
  version: 0,
  bump: () => set((s) => ({ version: s.version + 1 })),
}))
