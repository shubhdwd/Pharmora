import { usePharmacyStore } from './store'

export type Lang = 'en' | 'hi' | 'mr'

/** Navigation, titles and the shell are translated; page content stays in English for now. */
const STRINGS = {
  overview: { en: 'Overview', hi: 'सारांश', mr: 'आढावा' },
  inventory: { en: 'Inventory', hi: 'स्टॉक', mr: 'साठा' },
  alerts: { en: 'Alerts', hi: 'अलर्ट', mr: 'सूचना' },
  surplus: { en: 'Surplus & Requests', hi: 'अतिरिक्त स्टॉक', mr: 'अतिरिक्त साठा' },
  reservations: { en: 'Reservations', hi: 'आरक्षण', mr: 'आरक्षणे' },
  map: { en: 'Area & Demand', hi: 'क्षेत्र व मांग', mr: 'परिसर व मागणी' },
  settings: { en: 'Settings & Sync', hi: 'सेटिंग्स व सिंक', mr: 'सेटिंग्ज व सिंक' },
  search: { en: 'Search medicine or salt…', hi: 'दवा या साल्ट खोजें…', mr: 'औषध किंवा घटक शोधा…' },
  syncNow: { en: 'Sync now', hi: 'अभी सिंक करें', mr: 'आता सिंक करा' },
  syncing: { en: 'Syncing…', hi: 'सिंक हो रहा है…', mr: 'सिंक होत आहे…' },
  lastSynced: { en: 'Last synced', hi: 'आखिरी सिंक', mr: 'शेवटचा सिंक' },
  more: { en: 'More', hi: 'और', mr: 'अधिक' },
  signOut: { en: 'Sign out', hi: 'साइन आउट', mr: 'साइन आउट' },
} as const

export type StringKey = keyof typeof STRINGS

export function useT() {
  const lang = usePharmacyStore((s) => s.lang)
  return (k: StringKey) => STRINGS[k][lang]
}
