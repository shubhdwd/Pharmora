import React from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { CheckCircle2 } from 'lucide-react'
import { useAppStore } from '../store/useAppStore'

export function Toast() {
  const toast = useAppStore((s) => s.toast)
  return (
    <div aria-live="polite" className="pointer-events-none absolute inset-x-4 bottom-24 z-[1200] flex justify-center">
      <AnimatePresence>
        {toast && (
          <motion.div
            key={toast}
            initial={{ opacity: 0, y: 8, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 8 }}
            transition={{ duration: 0.2, ease: [0.23, 1, 0.32, 1] }}
            className="flex items-center gap-2 rounded-2xl bg-ink px-4 py-3 text-base font-medium text-white shadow-lg"
          >
            <CheckCircle2 className="size-5 text-[#7dd3c8]" aria-hidden />
            {toast}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
