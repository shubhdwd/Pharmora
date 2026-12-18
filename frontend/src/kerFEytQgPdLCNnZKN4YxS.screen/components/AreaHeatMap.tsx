import React, { useEffect, useMemo } from 'react'
import 'leaflet/dist/leaflet.css'
import L from 'leaflet'
import { CircleMarker, MapContainer, TileLayer, Tooltip, useMap } from 'react-leaflet'

import type { Pharmacy, StockStatus } from '../../shared/pharmacy/types'

export type HeatMode = 'shortage' | 'coverage'

export interface HeatPoint {
  lat: number
  lng: number
  intensity: number
}

export interface AreaPharmacyEntry {
  pharmacy: Pharmacy
  distanceKm: number
  status: StockStatus | null
  listings: number
  criticalOut: number
}

const SHORTAGE_STOPS: [number, [number, number, number, number]][] = [
  [0.0, [16, 185, 129, 0]],
  [0.25, [16, 185, 129, 130]],
  [0.5, [245, 158, 11, 180]],
  [0.75, [249, 115, 22, 215]],
  [1.0, [220, 38, 38, 240]],
]

const COVERAGE_STOPS: [number, [number, number, number, number]][] = [
  [0.0, [14, 165, 233, 0]],
  [0.3, [45, 212, 191, 130]],
  [0.65, [15, 118, 110, 190]],
  [1.0, [21, 128, 61, 230]],
]

function buildPalette(stops: [number, [number, number, number, number]][]): Uint8ClampedArray {
  const lut = new Uint8ClampedArray(256 * 4)
  for (let i = 0; i < 256; i++) {
    const t = i / 255
    let lo = stops[0]
    let hi = stops[stops.length - 1]
    for (let s = 0; s < stops.length - 1; s++) {
      if (t >= stops[s][0] && t <= stops[s + 1][0]) {
        lo = stops[s]
        hi = stops[s + 1]
        break
      }
    }
    const span = hi[0] - lo[0] || 1
    const f = (t - lo[0]) / span
    lut[i * 4] = Math.round(lo[1][0] + (hi[1][0] - lo[1][0]) * f)
    lut[i * 4 + 1] = Math.round(lo[1][1] + (hi[1][1] - lo[1][1]) * f)
    lut[i * 4 + 2] = Math.round(lo[1][2] + (hi[1][2] - lo[1][2]) * f)
    lut[i * 4 + 3] = Math.round(lo[1][3] + (hi[1][3] - lo[1][3]) * f)
  }
  return lut
}

const PALETTES: Record<HeatMode, Uint8ClampedArray> = {
  shortage: buildPalette(SHORTAGE_STOPS),
  coverage: buildPalette(COVERAGE_STOPS),
}

function HeatCanvasOverlay({ points, mode }: { points: HeatPoint[]; mode: HeatMode }) {
  const map = useMap()

  useEffect(() => {
    const pane = map.getPane('overlayPane') ?? map.getContainer()
    const canvas = document.createElement('canvas')
    canvas.style.position = 'absolute'
    canvas.style.pointerEvents = 'none'
    canvas.style.zIndex = '250'
    pane.appendChild(canvas)

    const offscreen = document.createElement('canvas')

    const draw = () => {
      const size = map.getSize()
      if (size.x === 0 || size.y === 0) return

      const topLeft = map.containerPointToLayerPoint([0, 0])
      L.DomUtil.setPosition(canvas, topLeft)

      canvas.width = size.x
      canvas.height = size.y
      offscreen.width = size.x
      offscreen.height = size.y

      const octx = offscreen.getContext('2d')
      const ctx = canvas.getContext('2d')
      if (!octx || !ctx) return

      octx.clearRect(0, 0, size.x, size.y)
      const radius = Math.max(46, Math.min(84, (map.getZoom() - 10) * 16))

      for (const p of points) {
        const pt = map.latLngToContainerPoint([p.lat, p.lng])
        const alpha = Math.max(0.12, Math.min(1, p.intensity))
        const grad = octx.createRadialGradient(pt.x, pt.y, 0, pt.x, pt.y, radius)
        grad.addColorStop(0, `rgba(0, 0, 0, ${alpha * 0.92})`)
        grad.addColorStop(0.5, `rgba(0, 0, 0, ${alpha * 0.42})`)
        grad.addColorStop(1, 'rgba(0, 0, 0, 0)')
        octx.fillStyle = grad
        octx.beginPath()
        octx.arc(pt.x, pt.y, radius, 0, Math.PI * 2)
        octx.fill()
      }

      const img = octx.getImageData(0, 0, size.x, size.y)
      const data = img.data
      const lut = PALETTES[mode]
      for (let i = 0; i < data.length; i += 4) {
        const a = data[i + 3]
        if (a > 0) {
          const idx = a * 4
          data[i] = lut[idx]
          data[i + 1] = lut[idx + 1]
          data[i + 2] = lut[idx + 2]
          data[i + 3] = lut[idx + 3]
        }
      }
      ctx.clearRect(0, 0, size.x, size.y)
      ctx.putImageData(img, 0, 0)
    }

    draw()
    map.on('moveend zoomend viewreset resize', draw)
    return () => {
      map.off('moveend zoomend viewreset resize', draw)
      canvas.remove()
    }
  }, [map, points, mode])

  return null
}

function statusColor(status: StockStatus | null, criticalOut: number): string {
  if (status === 'in_stock') return '#15803d'
  if (status === 'low') return '#b45309'
  if (status === 'out') return '#b91c1c'
  return criticalOut >= 3 ? '#b91c1c' : criticalOut >= 1 ? '#b45309' : '#0f766e'
}

export function AreaHeatMap({
  self,
  selfStatus,
  selfCriticalOut,
  pharmacies,
  mode,
  selectedId,
  onSelect,
}: {
  self: Pharmacy
  selfStatus: StockStatus | null
  selfCriticalOut: number
  pharmacies: AreaPharmacyEntry[]
  mode: HeatMode
  selectedId: string | null
  onSelect: (id: string) => void
}) {
  const points = useMemo<HeatPoint[]>(() => {
    const score = (status: StockStatus | null, criticalOut: number, listings: number): number => {
      if (mode === 'shortage') {
        if (status === 'out') return 0.98
        if (status === 'low') return 0.62
        if (status === 'in_stock') return 0.22
        return Math.min(1, 0.2 + criticalOut * 0.22)
      }
      if (status === 'in_stock') return Math.min(1, 0.78 + listings * 0.1)
      if (status === 'low') return 0.45
      if (status === 'out') return 0.14
      return Math.min(1, Math.max(0.25, 0.9 - criticalOut * 0.16 + listings * 0.1))
    }

    return [
      { lat: self.lat, lng: self.lng, intensity: score(selfStatus, selfCriticalOut, 1) },
      ...pharmacies.map((p) => ({
        lat: p.pharmacy.lat,
        lng: p.pharmacy.lng,
        intensity: score(p.status, p.criticalOut, p.listings),
      })),
    ]
  }, [self, selfStatus, selfCriticalOut, pharmacies, mode])

  return (
    <div className="relative z-0 isolate h-[380px] w-full overflow-hidden rounded-b-2xl bg-[#eef3f2] sm:h-[430px]">
      <MapContainer center={[self.lat, self.lng]} zoom={13} scrollWheelZoom className="h-full w-full" attributionControl>
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <HeatCanvasOverlay points={points} mode={mode} />

        {/* Your pharmacy */}
        <CircleMarker
          center={[self.lat, self.lng]}
          radius={9}
          pathOptions={{ color: '#ffffff', weight: 3, fillColor: '#0f766e', fillOpacity: 1 }}
        >
          <Tooltip direction="top" offset={[0, -6]}>
            <div className="text-xs">
              <p className="font-semibold">{self.name} (You)</p>
              <p>{self.area}</p>
            </div>
          </Tooltip>
        </CircleMarker>

        {/* Neighbouring pharmacies */}
        {pharmacies.map((p) => {
          const selected = selectedId === p.pharmacy.id
          const fill = statusColor(p.status, p.criticalOut)
          return (
            <CircleMarker
              key={p.pharmacy.id}
              center={[p.pharmacy.lat, p.pharmacy.lng]}
              radius={selected ? 10 : 7}
              pathOptions={{
                color: selected ? '#0f172a' : '#ffffff',
                weight: selected ? 3 : 2,
                fillColor: fill,
                fillOpacity: 0.95,
              }}
              eventHandlers={{ click: () => onSelect(p.pharmacy.id) }}
            >
              <Tooltip direction="top" offset={[0, -6]}>
                <div className="text-xs">
                  <p className="font-semibold">{p.pharmacy.name}</p>
                  <p>
                    {p.pharmacy.area} · {p.distanceKm} km
                  </p>
                  <p>
                    {p.status
                      ? p.status === 'in_stock'
                        ? 'In stock'
                        : p.status === 'low'
                          ? 'Low stock'
                          : 'Out of stock'
                      : `${p.criticalOut} critical item${p.criticalOut === 1 ? '' : 's'} out`}
                    {p.listings > 0 ? ` · ${p.listings} surplus` : ''}
                  </p>
                </div>
              </Tooltip>
            </CircleMarker>
          )
        })}
      </MapContainer>

      {/* Thermal legend */}
      <div className="pointer-events-none absolute bottom-3 left-3 z-[450] rounded-xl border border-border bg-surface/95 px-3 py-2 text-xs shadow-sm backdrop-blur-xs">
        <p className="font-semibold text-text">
          {mode === 'shortage' ? 'Shortage intensity' : 'Stock availability'}
        </p>
        <div className="mt-1.5 flex items-center gap-2 text-[11px] text-muted">
          <span>Low</span>
          <span
            className="h-2 w-24 rounded-full"
            style={{
              background:
                mode === 'shortage'
                  ? 'linear-gradient(90deg, #10b981 0%, #f59e0b 50%, #dc2626 100%)'
                  : 'linear-gradient(90deg, #7dd3fc 0%, #2dd4bf 45%, #15803d 100%)',
            }}
          />
          <span>High</span>
        </div>
      </div>
    </div>
  )
}
