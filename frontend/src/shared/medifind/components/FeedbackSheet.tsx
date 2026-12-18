import React, { useState } from 'react'
import { useT } from '../i18n/useT'
import { submitFeedback } from '../services/api'
import { useAppStore } from '../store/useAppStore'
import { BottomSheet } from './BottomSheet'
import { Button } from './Button'

/** "Was it available?" prompt after a reservation or visit. */
export function FeedbackSheet({
  open,
  onClose,
  pharmacyId,
  reservationId,
}: {
  open: boolean
  onClose: () => void
  pharmacyId: string
  reservationId?: string
}) {
  const t = useT()
  const addFeedback = useAppStore((s) => s.addFeedback)
  const showToast = useAppStore((s) => s.showToast)
  const [answer, setAnswer] = useState<'yes' | 'no' | 'partly' | null>(null)
  const [note, setNote] = useState('')
  const [sending, setSending] = useState(false)

  const send = async () => {
    if (!answer) return
    setSending(true)
    const f = { pharmacyId, reservationId, answer, note: note.trim() || undefined }
    await submitFeedback(f).catch(() => null)
    addFeedback(f)
    setSending(false)
    setAnswer(null)
    setNote('')
    onClose()
    showToast(t('thanks'))
  }

  return (
    <BottomSheet open={open} onClose={onClose} title={t('wasAvailable')}>
      <div role="radiogroup" aria-label={t('wasAvailable')} className="grid grid-cols-3 gap-2">
        {(['yes', 'partly', 'no'] as const).map((a) => (
          <button
            key={a}
            role="radio"
            aria-checked={answer === a}
            onClick={() => setAnswer(a)}
            className={`min-h-12 rounded-2xl border text-base font-semibold transition-[background-color,border-color] duration-150 ease-out ${
              answer === a ? 'border-primary bg-primary-soft text-primary-strong' : 'border-line bg-surface text-ink hover:bg-soft'
            }`}
          >
            {t(a)}
          </button>
        ))}
      </div>
      <label className="mt-4 block">
        <span className="text-sm font-medium text-muted">{t('optionalNote')}</span>
        <textarea
          value={note}
          onChange={(e) => setNote(e.target.value)}
          rows={3}
          maxLength={280}
          className="mt-1 w-full rounded-xl border border-line bg-surface p-3 text-base focus:border-primary focus:outline-none"
        />
      </label>
      <Button className="mt-4 w-full" disabled={!answer || sending} onClick={send}>
        {t('submit')}
      </Button>
    </BottomSheet>
  )
}
