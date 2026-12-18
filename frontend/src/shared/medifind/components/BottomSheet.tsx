import React, { useEffect, useId, useRef } from 'react'
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion'
import { X } from 'lucide-react'

const EASE = [0.23, 1, 0.32, 1] as const

/**
 * Accessible bottom sheet: role="dialog", labelled by its title, closes on Escape
 * and backdrop tap, moves focus inside when opened. Positioned within the nearest
 * positioned ancestor (the app shell).
 */
export function BottomSheet({
  open,
  onClose,
  title,
  children,
  modal = true,
}: {
  open: boolean
  onClose: () => void
  title: string
  children: React.ReactNode
  /** Non-modal sheets (map preview) leave the content behind them interactive. */
  modal?: boolean
}) {
  const id = useId()
  const ref = useRef<HTMLDivElement>(null)
  const reduce = useReducedMotion()

  useEffect(() => {
    if (!open) return
    ref.current?.focus()
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, onClose])

  return (
    <AnimatePresence>
      {open && (
        <div className={`absolute inset-0 z-[1000] flex flex-col justify-end ${modal ? '' : 'pointer-events-none'}`}>
          {modal && (
            <motion.div
              className="absolute inset-0 bg-ink/30"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.2, ease: EASE }}
              onClick={onClose}
            />
          )}
          <motion.div
            ref={ref}
            tabIndex={-1}
            role="dialog"
            aria-modal={modal}
            aria-labelledby={id}
            className="pointer-events-auto relative max-h-[85%] overflow-y-auto rounded-t-3xl bg-surface px-5 pb-6 pt-3 shadow-[0_-8px_30px_rgba(19,32,30,0.12)] outline-none"
            initial={reduce ? { opacity: 0 } : { y: 40, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            exit={reduce ? { opacity: 0 } : { y: 40, opacity: 0 }}
            transition={{ duration: 0.25, ease: EASE }}
          >
            <div aria-hidden className="mx-auto mb-3 h-1.5 w-10 rounded-full bg-line" />
            <div className="mb-3 flex items-start justify-between gap-3">
              <h2 id={id} className="text-lg font-semibold text-ink">
                {title}
              </h2>
              <button
                onClick={onClose}
                aria-label="Close"
                className="-mr-2 -mt-1 flex size-11 shrink-0 items-center justify-center rounded-full text-muted hover:bg-soft"
              >
                <X className="size-5" aria-hidden />
              </button>
            </div>
            {children}
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  )
}
