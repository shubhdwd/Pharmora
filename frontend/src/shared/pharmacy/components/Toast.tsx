import React, { useEffect } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { AlertTriangle, CheckCircle2, Info } from 'lucide-react'
import { usePharmacyStore } from '../store'

export function Toast() {
  const { toast, clearToast } = usePharmacyStore()
  useEffect(() => {
    if (!toast) return
    const t = setTimeout(clearToast, 3200)
    return () => clearTimeout(t)
  }, [toast, clearToast])
  const Icon = toast?.tone === 'danger' ? AlertTriangle : toast?.tone === 'info' ? Info : CheckCircle2
  return (
    <div className="pointer-events-none fixed inset-x-0 bottom-20 z-50 flex justify-center px-4 md:bottom-6" aria-live="polite">
      <AnimatePresence>
        {toast && (
          <motion.div
            key={toast.id}
            initial={{ opacity: 0, y: 8, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 8 }}
            transition={{ duration: 0.2, ease: [0.23, 1, 0.32, 1] }}
            className="pointer-events-auto flex max-w-md items-center gap-2.5 rounded-xl bg-text px-4 py-3 text-sm text-white shadow-lg"
          >
            <Icon className="size-4 shrink-0" aria-hidden />
            {toast.message}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
