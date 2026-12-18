import React from 'react'

export function Skeleton({ className = '', style }: { className?: string; style?: React.CSSProperties }) {
  return <div aria-hidden style={style} className={`animate-pulse rounded-xl bg-soft ${className}`} />
}

export function PharmacyCardSkeleton() {
  return (
    <div aria-hidden className="space-y-3 rounded-2xl bg-surface p-4 shadow-sm ring-1 ring-line/60">
      <div className="flex justify-between gap-4">
        <Skeleton className="h-5 w-2/3" />
        <Skeleton className="h-5 w-12" />
      </div>
      <Skeleton className="h-4 w-1/3" />
      <div className="flex gap-1.5">
        {Array.from({ length: 5 }).map((_, i) => (
          <Skeleton key={i} className="size-5 rounded-full" />
        ))}
      </div>
      <Skeleton className="h-4 w-1/2" />
    </div>
  )
}

/** Screen-reader announcement + visual skeleton list. */
export function LoadingList({ count = 3, label }: { count?: number; label: string }) {
  return (
    <div role="status" aria-live="polite" className="space-y-3">
      <span className="sr-only">{label}</span>
      {Array.from({ length: count }).map((_, i) => (
        <PharmacyCardSkeleton key={i} />
      ))}
    </div>
  )
}
