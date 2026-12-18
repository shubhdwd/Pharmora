import React from 'react'
import { twMerge } from 'tailwind-merge'

type Variant = 'primary' | 'secondary' | 'ghost' | 'danger' | 'alert'

const VARIANTS: Record<Variant, string> = {
  primary: 'bg-primary text-white hover:bg-primary-strong disabled:bg-faint',
  secondary: 'bg-surface text-primary-strong border border-line hover:bg-primary-soft',
  ghost: 'text-primary-strong hover:bg-primary-soft',
  danger: 'bg-surface text-out border border-line hover:bg-out-soft',
  alert: 'bg-alert text-white hover:brightness-95',
}

export function Button({
  variant = 'primary',
  className,
  children,
  ...rest
}: React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant }) {
  return (
    <button
      {...rest}
      className={twMerge(
        'inline-flex min-h-12 items-center justify-center gap-2 whitespace-nowrap rounded-2xl px-5 text-base font-semibold transition-[background-color,color,transform] duration-150 ease-out active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-60',
        VARIANTS[variant],
        className,
      )}
    >
      {children}
    </button>
  )
}

/** Anchor styled like a Button — for tel: and maps links. */
export function LinkButton({
  variant = 'secondary',
  className,
  children,
  ...rest
}: React.AnchorHTMLAttributes<HTMLAnchorElement> & { variant?: Variant }) {
  return (
    <a
      {...rest}
      className={twMerge(
        'inline-flex min-h-12 items-center justify-center gap-2 whitespace-nowrap rounded-2xl px-5 text-base font-semibold transition-[background-color,color,transform] duration-150 ease-out active:scale-[0.98]',
        VARIANTS[variant],
        className,
      )}
    >
      {children}
    </a>
  )
}
