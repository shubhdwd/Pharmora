import React from 'react'
import { ChevronRight, Clock } from 'lucide-react'
import { localizeBrand, localizeLocation, localizePharmacyName } from '../i18n/medicineLocale'
import { useT } from '../i18n/useT'
import { useAppStore } from '../store/useAppStore'
import { formatKm } from '../lib/geo'
import type { PharmacyMatch } from '../types'
import { ConfidenceTag } from './ConfidenceTag'
import { StatusDot } from './StatusBadge'

export function PharmacyCard({ match, onOpen }: { match: PharmacyMatch; onOpen?: () => void }) {
  const t = useT()
  const lang = useAppStore((s) => s.lang)
  const { pharmacy, distanceKm, isOpen, items, availableCount, totalCount } = match
  const all = availableCount === totalCount
  return (
    <button
      onClick={onOpen}
      className="group w-full rounded-2xl bg-surface p-4 text-left shadow-sm ring-1 ring-line/70 transition-[box-shadow] duration-150 ease-out hover:shadow-md"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="text-base font-semibold leading-snug text-ink">{localizePharmacyName(pharmacy.name, lang)}</h3>
          <p className="mt-0.5 flex flex-wrap items-center gap-x-2 text-sm text-muted">
            <span>{formatKm(distanceKm)}</span>
            <span aria-hidden>·</span>
            <span className={`inline-flex items-center gap-1 font-medium ${isOpen ? 'text-ok' : 'text-out'}`}>
              <Clock className="size-3.5" aria-hidden />
              {isOpen ? t('open') : t('closed')}
            </span>
            <span aria-hidden>·</span>
            <span className="truncate">{localizeLocation(pharmacy.area, lang)}</span>
          </p>
        </div>
        <ChevronRight className="mt-1 size-5 shrink-0 text-faint" aria-hidden />
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-2">
        <span
          className={`rounded-full px-2.5 py-1 text-sm font-semibold ${all ? 'bg-ok-soft text-ok' : 'bg-soft text-ink'}`}
        >
          {t('hasXofY', { n: `${availableCount}/${totalCount}` })}
        </span>
        <span className="flex flex-wrap gap-1" aria-label={t('yourMedicines')}>
          {items.map((i) => (
            <StatusDot key={i.medicineId} status={i.stock?.status ?? 'out'} label={localizeBrand(i.name, lang)} />
          ))}
        </span>
      </div>

      <div className="mt-2.5">
        <ConfidenceTag confidence={match.confidence} lastSynced={match.lastSynced} />
      </div>
    </button>
  )
}
