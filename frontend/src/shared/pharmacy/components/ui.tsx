import React, { useEffect, useRef } from 'react'
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion'
import {
  AlertOctagon,
  AlertTriangle,
  CheckCircle2,
  CircleSlash,
  Info,
  RefreshCw,
  X,
  type LucideIcon,
} from 'lucide-react'
import { twMerge } from 'tailwind-merge'
import type { Confidence, MoverType, Risk, StockStatus } from '../types'

const EASE = [0.23, 1, 0.32, 1] as const

export const cn = (...c: (string | false | null | undefined)[]) => twMerge(c.filter(Boolean).join(' '))

/* ── Layout ── */

export function PageHeader({ title, helper, actions }: { title: string; helper?: string; actions?: React.ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-4">
      <div className="min-w-0">
        <h1 className="text-2xl font-semibold tracking-tight text-text">{title}</h1>
        {helper && <p className="mt-1 max-w-2xl text-sm text-muted">{helper}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  )
}

export function Card({ className, children, ...rest }: React.HTMLAttributes<HTMLDivElement>) {
  return (
    <div className={cn('rounded-2xl border border-border bg-surface shadow-[var(--shadow-card)]', className)} {...rest}>
      {children}
    </div>
  )
}

export function CardHeader({ title, helper, action }: { title: string; helper?: string; action?: React.ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-3 px-5 pt-4">
      <div className="min-w-0">
        <h2 className="text-base font-semibold text-text">{title}</h2>
        {helper && <p className="mt-0.5 text-sm text-muted">{helper}</p>}
      </div>
      {action}
    </div>
  )
}

/* ── Buttons ── */

type ButtonProps = React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger'
  size?: 'sm' | 'md'
  icon?: LucideIcon
}

export function Button({ variant = 'secondary', size = 'md', icon: Icon, className, children, ...rest }: ButtonProps) {
  return (
    <button
      type="button"
      className={cn(
        'inline-flex shrink-0 items-center justify-center gap-2 whitespace-nowrap rounded-xl font-medium transition-[background-color,color,border-color,transform] duration-150 ease-out active:scale-[0.98] disabled:pointer-events-none disabled:opacity-50',
        size === 'sm' ? 'h-8 px-3 text-sm' : 'h-10 px-4 text-sm',
        variant === 'primary' && 'bg-primary text-white hover:bg-primary-dark',
        variant === 'secondary' && 'border border-border bg-surface text-text hover:bg-bg',
        variant === 'ghost' && 'text-primary hover:bg-primary-tint',
        variant === 'danger' && 'border border-danger/30 bg-surface text-danger hover:bg-danger-tint',
        className,
      )}
      {...rest}
    >
      {Icon && <Icon className="size-4" aria-hidden />}
      {children}
    </button>
  )
}

/* ── Chips: always icon + text, never colour alone ── */

type Tone = 'success' | 'warning' | 'danger' | 'info' | 'neutral' | 'primary'
const TONE: Record<Tone, string> = {
  success: 'bg-success-tint text-success',
  warning: 'bg-warning-tint text-warning',
  danger: 'bg-danger-tint text-danger',
  info: 'bg-info-tint text-info',
  neutral: 'bg-bg text-muted border border-border',
  primary: 'bg-primary-tint text-primary-dark',
}

export function Chip({ tone, icon: Icon, children, className }: { tone: Tone; icon?: LucideIcon; children: React.ReactNode; className?: string }) {
  return (
    <span className={cn('inline-flex items-center gap-1 whitespace-nowrap rounded-full px-2 py-0.5 text-xs font-medium', TONE[tone], className)}>
      {Icon && <Icon className="size-3.5" aria-hidden />}
      {children}
    </span>
  )
}

export function StatusChip({ status }: { status: StockStatus }) {
  if (status === 'in_stock') return <Chip tone="success" icon={CheckCircle2}>In stock</Chip>
  if (status === 'low') return <Chip tone="warning" icon={AlertTriangle}>Low</Chip>
  return <Chip tone="danger" icon={CircleSlash}>Out</Chip>
}

export function RiskChip({ risk }: { risk: Risk }) {
  if (risk === 'high') return <Chip tone="danger" icon={AlertOctagon}>High risk</Chip>
  if (risk === 'medium') return <Chip tone="warning" icon={AlertTriangle}>Medium risk</Chip>
  return <Chip tone="info" icon={Info}>Low risk</Chip>
}

export function ConfidenceChip({ confidence }: { confidence: Confidence }) {
  const label = { high: 'High confidence', medium: 'Medium confidence', low: 'Low confidence' }[confidence]
  const bars = { high: 3, medium: 2, low: 1 }[confidence]
  return (
    <span className="inline-flex items-center gap-1.5 whitespace-nowrap text-xs font-medium text-muted" title={label}>
      <span className="flex items-end gap-0.5" aria-hidden>
        {[1, 2, 3].map((i) => (
          <span key={i} className={cn('w-1 rounded-sm', i <= bars ? 'bg-primary' : 'bg-border')} style={{ height: 4 + i * 3 }} />
        ))}
      </span>
      {label}
    </span>
  )
}

export function MoverChip({ mover }: { mover: MoverType }) {
  if (mover === 'fast') return <Chip tone="primary">Fast</Chip>
  if (mover === 'slow') return <Chip tone="neutral">Slow</Chip>
  return <Chip tone="warning" icon={CircleSlash}>Dead</Chip>
}

/* ── States ── */

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn('animate-pulse rounded-lg bg-border/70', className)} aria-hidden />
}

export function SkeletonRows({ rows = 6 }: { rows?: number }) {
  return (
    <div className="space-y-3 p-5" role="status" aria-label="Loading">
      {Array.from({ length: rows }, (_, i) => (
        <Skeleton key={i} className="h-10" />
      ))}
    </div>
  )
}

export function ErrorState({ onRetry, message = 'Could not load this page.' }: { onRetry?: () => void; message?: string }) {
  return (
    <div className="flex flex-col items-center gap-3 px-6 py-12 text-center" role="alert">
      <AlertTriangle className="size-6 text-danger" aria-hidden />
      <p className="text-sm text-text">{message}</p>
      {onRetry && (
        <Button size="sm" icon={RefreshCw} onClick={onRetry}>
          Try again
        </Button>
      )}
    </div>
  )
}

export function EmptyState({ icon: Icon = CheckCircle2, title, body }: { icon?: LucideIcon; title: string; body?: string }) {
  return (
    <div className="flex flex-col items-center gap-2 px-6 py-12 text-center">
      <Icon className="size-6 text-primary" aria-hidden />
      <p className="text-sm font-medium text-text">{title}</p>
      {body && <p className="max-w-sm text-sm text-muted">{body}</p>}
    </div>
  )
}

/* ── Form fields ── */

export function Field({ label, hint, children, htmlFor }: { label: string; hint?: string; htmlFor?: string; children: React.ReactNode }) {
  return (
    <label className="block" htmlFor={htmlFor}>
      <span className="mb-1.5 block text-sm font-medium text-text">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-muted">{hint}</span>}
    </label>
  )
}

export const inputCls =
  'h-10 w-full rounded-xl border border-border bg-surface px-3 text-sm text-text placeholder:text-muted/70 focus:border-primary focus:outline-none focus:ring-2 focus:ring-primary/20'

/* ── Overlays ── */

export function Drawer({ open, onClose, title, children, footer }: { open: boolean; onClose: () => void; title: string; children: React.ReactNode; footer?: React.ReactNode }) {
  const reduce = useReducedMotion()
  useEscape(open, onClose)
  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-40" role="dialog" aria-modal="true" aria-label={title}>
          <motion.div className="absolute inset-0 bg-text/30" onClick={onClose} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.2 }} />
          <motion.aside
            className="absolute inset-y-0 right-0 flex w-full max-w-xl flex-col bg-surface shadow-xl"
            initial={reduce ? { opacity: 0 } : { x: 40, opacity: 0 }}
            animate={{ x: 0, opacity: 1 }}
            exit={reduce ? { opacity: 0 } : { x: 40, opacity: 0 }}
            transition={{ duration: 0.25, ease: EASE }}
          >
            <div className="flex items-center justify-between gap-3 border-b border-border px-5 py-4">
              <h2 className="truncate text-lg font-semibold">{title}</h2>
              <IconButton label="Close" icon={X} onClick={onClose} autoFocus />
            </div>
            <div className="min-h-0 flex-1 overflow-y-auto">{children}</div>
            {footer && <div className="border-t border-border px-5 py-3">{footer}</div>}
          </motion.aside>
        </div>
      )}
    </AnimatePresence>
  )
}

export function Modal({ open, onClose, title, children, footer }: { open: boolean; onClose: () => void; title: string; children: React.ReactNode; footer?: React.ReactNode }) {
  useEscape(open, onClose)
  return (
    <AnimatePresence>
      {open && (
        <div className="fixed inset-0 z-50 flex items-end justify-center p-0 sm:items-center sm:p-4" role="dialog" aria-modal="true" aria-label={title}>
          <motion.div className="absolute inset-0 bg-text/30" onClick={onClose} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.2 }} />
          <motion.div
            className="relative flex max-h-[90dvh] w-full max-w-md flex-col rounded-t-2xl bg-surface shadow-xl sm:rounded-2xl"
            initial={{ opacity: 0, scale: 0.96, y: 8 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96, y: 8 }}
            transition={{ duration: 0.2, ease: EASE }}
          >
            <div className="flex shrink-0 items-center justify-between gap-3 px-5 pt-4">
              <h2 className="text-lg font-semibold">{title}</h2>
              <IconButton label="Close" icon={X} onClick={onClose} />
            </div>
            <div className="min-h-0 flex-1 overflow-y-auto px-5 py-4">{children}</div>
            {footer && <div className="flex shrink-0 justify-end gap-2 border-t border-border px-5 py-3">{footer}</div>}
          </motion.div>
        </div>
      )}
    </AnimatePresence>
  )
}

export function IconButton({ label, icon: Icon, className, ...rest }: React.ButtonHTMLAttributes<HTMLButtonElement> & { label: string; icon: LucideIcon }) {
  return (
    <button
      type="button"
      aria-label={label}
      title={label}
      className={cn('inline-flex size-9 shrink-0 items-center justify-center rounded-xl text-muted transition-colors duration-150 hover:bg-bg hover:text-text', className)}
      {...rest}
    >
      <Icon className="size-[18px]" aria-hidden />
    </button>
  )
}

function useEscape(open: boolean, onClose: () => void) {
  const ref = useRef(onClose)
  ref.current = onClose
  useEffect(() => {
    if (!open) return
    const h = (e: KeyboardEvent) => e.key === 'Escape' && ref.current()
    window.addEventListener('keydown', h)
    return () => window.removeEventListener('keydown', h)
  }, [open])
}

/* ── Formatting ── */

export const fmtRs = (n: number) => '₹' + Math.round(n).toLocaleString('en-IN')
export const fmtNum = (n: number) => Math.round(n).toLocaleString('en-IN')
export const fmtDate = (iso: string) => new Date(iso.length === 10 ? iso + 'T00:00:00' : iso).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })
export function timeAgo(iso: string) {
  const m = Math.round((Date.now() - new Date(iso).getTime()) / 60000)
  if (m < 1) return 'just now'
  if (m < 60) return `${m} min ago`
  const h = Math.round(m / 60)
  if (h < 24) return `${h} h ago`
  return `${Math.round(h / 24)} d ago`
}
