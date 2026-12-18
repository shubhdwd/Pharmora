import React from 'react'

/** Shared Pharmora logo badge backed by /logo1.png (inline styles avoid Tailwind cross-app purge gaps). */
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
        backgroundColor: '#0d5650',
        border: '1px solid rgba(255, 255, 255, 0.14)',
        boxShadow: shadow ? '0 4px 12px rgba(15, 118, 110, 0.22)' : '0 1px 2px rgba(19, 32, 30, 0.1)',
      }}
    >
      <img
        src="/logo1.png"
        alt="Pharmora"
        style={{
          width: '100%',
          height: '100%',
          objectFit: 'cover',
          objectPosition: 'center',
          transform: 'scale(1.72)',
          display: 'block',
        }}
      />
    </span>
  )
}
