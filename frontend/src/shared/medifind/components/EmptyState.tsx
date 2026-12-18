import React from 'react'
import { WifiOff, AlertCircle } from 'lucide-react'
import { useT } from '../i18n/useT'
import { Button } from './Button'

export function EmptyState({
  icon,
  title,
  body,
  children,
  tone = 'neutral',
}: {
  icon: React.ReactNode
  title: string
  body?: string
  children?: React.ReactNode
  tone?: 'neutral' | 'error'
}) {
  return (
    <div role={tone === 'error' ? 'alert' : undefined} className="flex flex-col items-center px-6 py-10 text-center">
      <div
        className={`mb-4 flex size-14 items-center justify-center rounded-2xl ${
          tone === 'error' ? 'bg-out-soft text-out' : 'bg-primary-soft text-primary'
        }`}
      >
        {icon}
      </div>
      <h2 className="text-lg font-semibold text-ink">{title}</h2>
      {body && <p className="mt-1.5 max-w-xs text-base text-muted">{body}</p>}
      {children && <div className="mt-6 flex w-full max-w-xs flex-col gap-2.5">{children}</div>}
    </div>
  )
}

/** Error / offline variant with a retry action. */
export function ErrorState({ kind, onRetry }: { kind: 'error' | 'offline'; onRetry?: () => void }) {
  const t = useT()
  return (
    <EmptyState
      tone="error"
      icon={kind === 'offline' ? <WifiOff className="size-7" aria-hidden /> : <AlertCircle className="size-7" aria-hidden />}
      title={kind === 'offline' ? t('offlineTitle') : t('errorTitle')}
      body={kind === 'offline' ? t('offlineBody') : t('errorBody')}
    >
      {onRetry && <Button onClick={onRetry}>{t('retry')}</Button>}
    </EmptyState>
  )
}
