import React from 'react'

/** Shared Pharmora logo badge backed by /logo.png (inline styles avoid Tailwind cross-app purge gaps). */
export function BrandLogo({ size = 36, radius = 11, shadow = false }: { size?: number; radius?: number; shadow?: boolean }) {
  return (
    <span
      aria-hidden="true"
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        width: size,
        height: size,
        flexShrink: 0,
        overflow: 'hidden',
        borderRadius: radius,
        backgroundColor: '#ffffff',
        border: '1px solid rgba(19, 32, 30, 0.1)',
        boxShadow: shadow ? '0 4px 12px rgba(15, 118, 110, 0.14)' : '0 1px 2px rgba(19, 32, 30, 0.06)',
      }}
    >
      <img
        src="/logo.png"
        alt="Pharmora"
        style={{
          width: '100%',
          height: '100%',
          objectFit: 'contain',
          transform: 'scale(1.28)',
          display: 'block',
        }}
      />
    </span>
  )
}
