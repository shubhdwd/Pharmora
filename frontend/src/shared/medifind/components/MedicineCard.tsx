import React, { useId } from 'react'
import { Pill, Trash2 } from 'lucide-react'
import { useT } from '../i18n/useT'
import type { PrescriptionItem } from '../types'

/** Editable prescription line. Every field is labelled for screen readers. */
export function MedicineCard({
  item,
  onChange,
  onRemove,
}: {
  item: PrescriptionItem
  onChange: (next: PrescriptionItem) => void
  onRemove: () => void
}) {
  const t = useT()
  const id = useId()
  const field = (key: keyof PrescriptionItem, label: string, className = '') => (
    <label className={`flex flex-col gap-1 ${className}`} htmlFor={`${id}-${key}`}>
      <span className="text-sm font-medium text-muted">{label}</span>
      <input
        id={`${id}-${key}`}
        value={(item[key] as string) ?? ''}
        onChange={(e) => onChange({ ...item, [key]: e.target.value, ...(key === 'name' ? { medicineId: null } : {}) })}
        className="min-h-11 w-full min-w-0 rounded-xl border border-line bg-surface px-3 text-base text-ink focus:border-primary focus:outline-none"
      />
    </label>
  )
  return (
    <div className="rounded-2xl bg-surface p-4 shadow-sm ring-1 ring-line/70">
      <div className="mb-3 flex items-center gap-3">
        <span className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-primary-soft text-primary">
          <Pill className="size-5" aria-hidden />
        </span>
        <p className="min-w-0 flex-1 truncate text-base font-semibold text-ink">{item.name || t('addMedicine')}</p>
        <button
          onClick={onRemove}
          aria-label={`${t('remove')} ${item.name}`}
          className="flex size-11 shrink-0 items-center justify-center rounded-full text-muted hover:bg-out-soft hover:text-out"
        >
          <Trash2 className="size-5" aria-hidden />
        </button>
      </div>
      <div className="grid grid-cols-2 gap-3">
        {field('name', t('name'), 'col-span-2')}
        {field('strength', t('strength'))}
        {field('form', t('form'))}
        {field('quantity', t('quantity'))}
        {field('duration', t('duration'))}
      </div>
    </div>
  )
}
