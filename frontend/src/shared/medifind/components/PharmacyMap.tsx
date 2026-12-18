import React, { useMemo } from 'react'
import 'leaflet/dist/leaflet.css'
import L from 'leaflet'
import { CircleMarker, MapContainer, Marker, TileLayer } from 'react-leaflet'
import type { PharmacyMatch } from '../types'

/**
 * OpenStreetMap via Leaflet (no API key). Pins are coloured by availability AND
 * carry a glyph (✓ all, n/m partial) so colour is never the only signal.
 */
export function PharmacyMap({
  center,
  matches,
  selectedId,
  onSelect,
}: {
  center: { lat: number; lng: number }
  matches: PharmacyMatch[]
  selectedId?: string | null
  onSelect: (id: string) => void
}) {
  return (
    <MapContainer
      center={[center.lat, center.lng]}
      zoom={14}
      scrollWheelZoom
      className="h-full w-full"
      attributionControl
    >
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      <CircleMarker
        center={[center.lat, center.lng]}
        radius={9}
        pathOptions={{ color: '#ffffff', weight: 3, fillColor: '#2563eb', fillOpacity: 1 }}
      />
      {matches.map((m) => (
        <Pin key={m.pharmacy.id} match={m} selected={m.pharmacy.id === selectedId} onSelect={onSelect} />
      ))}
    </MapContainer>
  )
}

function Pin({ match, selected, onSelect }: { match: PharmacyMatch; selected: boolean; onSelect: (id: string) => void }) {
  const { availableCount: a, totalCount: n } = match
  const tone = a === n ? '#15803d' : a / n >= 0.5 ? '#b45309' : '#b91c1c'
  const icon = useMemo(
    () =>
      L.divIcon({
        className: '',
        iconSize: [44, 52],
        iconAnchor: [22, 50],
        html: `<div style="display:flex;flex-direction:column;align-items:center;filter:drop-shadow(0 2px 4px rgba(0,0,0,.25))">
          <div style="min-width:40px;height:32px;padding:0 6px;border-radius:16px;background:${tone};color:#fff;
            font:600 13px/32px 'Noto Sans',sans-serif;text-align:center;border:${selected ? '3px solid #13201e' : '2px solid #fff'}">
            ${a === n ? '✓ ' + n : a + '/' + n}
          </div>
          <div style="width:0;height:0;border-left:7px solid transparent;border-right:7px solid transparent;border-top:9px solid ${tone};margin-top:-1px"></div>
        </div>`,
      }),
    [a, n, tone, selected],
  )
  return (
    <Marker
      position={[match.pharmacy.lat, match.pharmacy.lng]}
      icon={icon}
      title={`${match.pharmacy.name}: ${a} of ${n}`}
      alt={`${match.pharmacy.name}: ${a} of ${n}`}
      keyboard
      eventHandlers={{ click: () => onSelect(match.pharmacy.id) }}
    />
  )
}
