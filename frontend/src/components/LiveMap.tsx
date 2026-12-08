import { useEffect, useRef, useState } from 'react'
import L from 'leaflet'
import { AlertTriangle, ExternalLink, WifiOff } from 'lucide-react'
import type { RouteItem, RouteStop, Trip } from '../types'
import { formatAgeSeconds } from '../lib/format'

interface BusMarkerData {
  trip: Trip
  route?: RouteItem | null
}

interface LiveMapProps {
  buses?: BusMarkerData[]
  route?: RouteItem | null
  routes?: RouteItem[]
  highlightStopId?: number | null
  heightClass?: string
  onMapClick?: (lat: number, lng: number) => void
  clickToAddHint?: string
}

const DEFAULT_TILE_URL =
  import.meta.env.VITE_MAP_TILE_URL || 'https://tile.openstreetmap.org/{z}/{x}/{y}.png'
const DEFAULT_ATTRIBUTION =
  import.meta.env.VITE_MAP_ATTRIBUTION || '&copy; OpenStreetMap contributors'

const JECRC_CENTER: [number, number] = [26.825, 75.815]

function buildGoogleMapsUrl(route?: RouteItem | null, busTrip?: Trip | null): string | null {
  if (route?.stops && route.stops.length >= 2) {
    const stops = route.stops
    const origin = busTrip?.current_lat && busTrip?.current_lng
      ? `${busTrip.current_lat},${busTrip.current_lng}`
      : `${stops[0].latitude},${stops[0].longitude}`
    const dest = `${stops[stops.length - 1].latitude},${stops[stops.length - 1].longitude}`
    const mids = stops
      .slice(busTrip?.current_lat ? 0 : 1, -1)
      .map((s) => `${s.latitude},${s.longitude}`)
      .join('|')
    const wp = mids ? `&waypoints=${encodeURIComponent(mids)}` : ''
    return `https://www.google.com/maps/dir/?api=1&origin=${origin}&destination=${dest}${wp}&travelmode=driving`
  }
  if (busTrip?.current_lat && busTrip?.current_lng) {
    return `https://www.google.com/maps/search/?api=1&query=${busTrip.current_lat},${busTrip.current_lng}`
  }
  return null
}

export function LiveMap({
  buses = [],
  route,
  routes = [],
  highlightStopId,
  heightClass = 'h-[420px]',
  onMapClick,
  clickToAddHint,
}: LiveMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null)
  const mapRef = useRef<L.Map | null>(null)
  const layerGroupRef = useRef<L.LayerGroup | null>(null)
  const [tileError, setTileError] = useState(false)
  const onMapClickRef = useRef(onMapClick)
  onMapClickRef.current = onMapClick

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return

    const map = L.map(containerRef.current, {
      center: JECRC_CENTER,
      zoom: 12,
      zoomControl: true,
    })

    const tileLayer = L.tileLayer(DEFAULT_TILE_URL, {
      attribution: DEFAULT_ATTRIBUTION,
      maxZoom: 19,
    })

    tileLayer.on('tileerror', () => setTileError(true))
    tileLayer.on('tileload', () => setTileError(false))
    tileLayer.addTo(map)

    const group = L.layerGroup().addTo(map)
    map.on('click', (e: L.LeafletMouseEvent) => {
      if (onMapClickRef.current) {
        onMapClickRef.current(Number(e.latlng.lat.toFixed(6)), Number(e.latlng.lng.toFixed(6)))
      }
    })

    mapRef.current = map
    layerGroupRef.current = group

    return () => {
      map.remove()
      mapRef.current = null
      layerGroupRef.current = null
    }
  }, [])

  useEffect(() => {
    const map = mapRef.current
    const group = layerGroupRef.current
    if (!map || !group) return

    group.clearLayers()
    const boundsPoints: [number, number][] = []

    const drawRoute = (r: RouteItem, color: string) => {
      const poly =
        r.polyline && r.polyline.length >= 2
          ? r.polyline
          : (r.stops || []).map((s) => [s.latitude, s.longitude] as [number, number])

      if (poly.length >= 2) {
        L.polyline(poly, {
          color,
          weight: 5,
          opacity: 0.88,
        }).addTo(group)
        poly.forEach((p) => boundsPoints.push(p))
      }

      ;(r.stops || []).forEach((stop: RouteStop) => {
        const isHighlighted = highlightStopId === stop.id
        const isCampus = stop.name.toLowerCase().includes('jecrc')
        const circle = L.circleMarker([stop.latitude, stop.longitude], {
          radius: isHighlighted ? 9 : isCampus ? 8 : 6,
          color: isHighlighted ? '#d97706' : isCampus ? '#8B1E24' : '#1e293b',
          fillColor: isHighlighted ? '#fbbf24' : isCampus ? '#8B1E24' : '#ffffff',
          fillOpacity: 1,
          weight: isHighlighted ? 3 : 2,
        })
        circle.bindPopup(
          `<div style="min-width:165px">
            <div style="font-weight:700;color:#0f172a">#${stop.stop_order} ${stop.name}</div>
            ${stop.landmark ? `<div style="font-size:12px;color:#475569">${stop.landmark}</div>` : ''}
            ${isHighlighted ? '<div style="margin-top:4px;font-size:11px;font-weight:600;color:#b45309">Your Pickup Stop</div>' : ''}
          </div>`
        )
        circle.addTo(group)
        boundsPoints.push([stop.latitude, stop.longitude])
      })
    }

    if (route) {
      drawRoute(route, '#DE1819')
    } else if (routes.length > 0) {
      const palette = ['#DE1819', '#0d9488', '#2563eb', '#d97706', '#7c3aed']
      routes.forEach((r, idx) => drawRoute(r, palette[idx % palette.length]))
    } else {
      const seenRoutes = new Set<number>()
      const palette = ['#DE1819', '#0d9488', '#2563eb', '#d97706', '#7c3aed']
      buses.forEach((item, idx) => {
        if (item.route && !seenRoutes.has(item.route.id)) {
          seenRoutes.add(item.route.id)
          drawRoute(item.route, palette[idx % palette.length])
        }
      })
    }

    buses.forEach(({ trip }) => {
      if (trip.current_lat == null || trip.current_lng == null) return
      const pos: [number, number] = [trip.current_lat, trip.current_lng]
      boundsPoints.push(pos)

      const heading = trip.current_heading ?? 0
      const bg = trip.is_deviated
        ? '#dc2626'
        : trip.is_gps_stale
        ? '#64748b'
        : trip.is_demo
        ? '#7c3aed'
        : '#8B1E24'

      const icon = L.divIcon({
        className: 'custom-bus-marker',
        html: `
          <div style="position:relative;width:38px;height:38px;display:flex;align-items:center;justify-content:center;">
            ${!trip.is_gps_stale ? `<span class="bus-pulse-ring" style="position:absolute;inset:0;border-radius:9999px;background:${bg};opacity:0.45;"></span>` : ''}
            <div style="position:relative;width:32px;height:32px;border-radius:9999px;background:${bg};border:2.5px solid #ffffff;box-shadow:0 3px 10px rgba(0,0,0,0.35);display:flex;align-items:center;justify-content:center;transform:rotate(${heading}deg);">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="white" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                <polygon points="12 2 19 21 12 17 5 21 12 2"></polygon>
              </svg>
            </div>
          </div>
        `,
        iconSize: [38, 38],
        iconAnchor: [19, 19],
      })

      const marker = L.marker(pos, { icon })
      marker.bindPopup(
        `<div style="min-width:190px;font-size:12px;">
          <div style="font-weight:700;font-size:13px;color:#0f172a;">
            ${trip.bus_number || 'Bus'} ${trip.bus_type ? `(${trip.bus_type})` : ''} ${trip.is_demo ? '<span style="color:#7c3aed">[DEMO MODE]</span>' : ''}
          </div>
          <div style="color:#475569;">Route: <b>${trip.route_code || ''}</b></div>
          <div style="color:#475569;">Speed: <b>${trip.current_speed_kmh ?? 0} km/h</b></div>
          <div style="color:${trip.is_gps_stale ? '#dc2626' : '#059669'};font-weight:600;">
            ${trip.is_gps_stale ? 'STALE SIGNAL' : 'LIVE'} (${formatAgeSeconds(trip.gps_age_sec)})
          </div>
          ${trip.is_deviated ? `<div style="color:#dc2626;font-weight:700;margin-top:3px;">DEVIATION: ${Math.round(trip.current_deviation_m)}m off route</div>` : ''}
        </div>`
      )
      marker.addTo(group)
    })

    if (boundsPoints.length >= 2) {
      map.fitBounds(L.latLngBounds(boundsPoints), { padding: [36, 36], maxZoom: 15 })
    } else if (boundsPoints.length === 1) {
      map.setView(boundsPoints[0], 14)
    }
  }, [buses, route, routes, highlightStopId])

  const gmapsUrl = buildGoogleMapsUrl(route || buses[0]?.route, buses[0]?.trip)

  return (
    <div className="relative rounded-xl overflow-hidden border border-slate-200 bg-slate-100">
      <div ref={containerRef} className={`w-full ${heightClass}`} />

      {clickToAddHint && (
        <div className="absolute top-3 left-14 z-[400] bg-white/95 backdrop-blur px-3 py-1.5 rounded-lg shadow text-xs font-medium text-slate-700 border border-slate-200">
          {clickToAddHint}
        </div>
      )}

      {gmapsUrl && (
        <a
          href={gmapsUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="absolute bottom-3 right-3 z-[400] bg-white hover:bg-slate-50 text-slate-800 px-3 py-1.5 rounded-lg shadow-md border border-slate-200 text-xs font-semibold flex items-center gap-1.5"
        >
          <ExternalLink className="w-3.5 h-3.5 text-[#8B1E24]" />
          Open in Google Maps
        </a>
      )}

      {tileError && (
        <div className="absolute bottom-3 left-3 z-[400] bg-amber-50 border border-amber-300 text-amber-900 px-3 py-2 rounded-lg shadow text-xs flex items-center gap-2 max-w-sm">
          <WifiOff className="w-4 h-4 shrink-0 text-amber-600" />
          <span>Map tiles unavailable offline. Live coordinates, routes &amp; stops remain active.</span>
        </div>
      )}

      {buses.some((b) => b.trip.is_deviated) && (
        <div className="absolute top-3 right-3 z-[400] bg-red-600 text-white px-3 py-1.5 rounded-lg shadow-lg text-xs font-semibold flex items-center gap-1.5">
          <AlertTriangle className="w-4 h-4" />
          Route Deviation Detected
        </div>
      )}
    </div>
  )
}
