import { FormEvent, useEffect, useRef, useState } from 'react'
import {
  AlertTriangle,
  Compass,
  Navigation,
  Play,
  Radio,
  ShieldAlert,
  Square,
  WifiOff,
} from 'lucide-react'
import { apiRequest } from '../lib/api'
import { getSocket } from '../lib/socket'
import { formatDateTime } from '../lib/format'
import { LiveMap } from '../components/LiveMap'
import { StatusBadge } from '../components/StatusBadge'
import type { Bus, RouteItem, ScheduleItem, Trip } from '../types'

export function DriverDashboard() {
  const [trips, setTrips] = useState<Trip[]>([])
  const [schedules, setSchedules] = useState<ScheduleItem[]>([])
  const [routes, setRoutes] = useState<RouteItem[]>([])
  const [buses, setBuses] = useState<Bus[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [infoMsg, setInfoMsg] = useState('')

  // New trip creation
  const [newRouteId, setNewRouteId] = useState('')
  const [newBusId, setNewBusId] = useState('')

  // GPS tracking state
  const [gpsSharing, setGpsSharing] = useState(false)
  const [gpsError, setGpsError] = useState('')
  const [lastFix, setLastFix] = useState<{
    lat: number
    lng: number
    speedKmh: number
    accuracy: number
    seq: number
    sentAt: string
  } | null>(null)
  const watchIdRef = useRef<number | null>(null)
  const seqRef = useRef(0)
  const lastSendMsRef = useRef(0)
  const wakeLockRef = useRef<any>(null)

  // Incident report state
  const [eventType, setEventType] = useState<'delay' | 'breakdown' | 'route_change' | 'resumed'>('delay')
  const [eventDesc, setEventDesc] = useState('')

  const loadData = async () => {
    try {
      const [tRes, sRes, rRes, bRes] = await Promise.all([
        apiRequest<{ trips: Trip[] }>('/api/trips'),
        apiRequest<{ schedules: ScheduleItem[] }>('/api/schedules'),
        apiRequest<{ routes: RouteItem[] }>('/api/routes'),
        apiRequest<{ buses: Bus[] }>('/api/buses'),
      ])
      setTrips(tRes.trips || [])
      setSchedules(sRes.schedules || [])
      setRoutes(rRes.routes || [])
      setBuses(bRes.buses || [])
      if (!newRouteId && rRes.routes?.length) setNewRouteId(String(rRes.routes[0].id))
      if (!newBusId && bRes.buses?.length) setNewBusId(String(bRes.buses[0].id))
      setError('')
    } catch (err: any) {
      setError(err.message || 'Failed to load driver console.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadData()
    return () => {
      stopGpsBroadcast()
    }
  }, [])

  const activeTrip = trips.find(
    (t) => t.tracking_mode === 'real_gps' && ['in_progress', 'paused', 'delayed', 'breakdown'].includes(t.status)
  )
  const activeRoute = routes.find((r) => r.id === activeTrip?.route_id) || null

  const stopGpsBroadcast = () => {
    if (watchIdRef.current !== null && 'geolocation' in navigator) {
      navigator.geolocation.clearWatch(watchIdRef.current)
      watchIdRef.current = null
    }
    if (wakeLockRef.current) {
      wakeLockRef.current.release?.().catch(() => {})
      wakeLockRef.current = null
    }
    setGpsSharing(false)
  }

  const sendGpsFix = async (tripId: number, pos: GeolocationPosition) => {
    const nowMs = Date.now()
    if (nowMs - lastSendMsRef.current < 2500) return // throttle to ~2.5s
    lastSendMsRef.current = nowMs

    const lat = pos.coords.latitude
    const lng = pos.coords.longitude
    const speedKmh = pos.coords.speed != null && pos.coords.speed >= 0 ? pos.coords.speed * 3.6 : 0
    const heading = pos.coords.heading != null && !Number.isNaN(pos.coords.heading) ? pos.coords.heading : null
    const accuracy = pos.coords.accuracy || 20
    const seq = ++seqRef.current

    const payload = {
      trip_id: tripId,
      latitude: lat,
      longitude: lng,
      speed_kmh: Number(speedKmh.toFixed(1)),
      heading,
      accuracy_m: Number(accuracy.toFixed(1)),
      sequence_no: seq,
      recorded_at: new Date(pos.timestamp || nowMs).toISOString(),
    }

    setLastFix({
      lat,
      lng,
      speedKmh: payload.speed_kmh,
      accuracy: payload.accuracy_m,
      seq,
      sentAt: new Date().toLocaleTimeString(),
    })

    const sock = getSocket()
    if (sock && sock.connected) {
      sock.emit('driver:gps_update', payload, (ack: any) => {
        if (ack?.ok && ack.trip) {
          setTrips((prev) => prev.map((t) => (t.id === ack.trip.id ? ack.trip : t)))
        }
      })
    } else {
      // Automatic REST fallback if Socket.IO is temporarily reconnecting
      try {
        const res = await apiRequest<{ trip: Trip }>(`/api/trips/${tripId}/location`, {
          method: 'POST',
          body: JSON.stringify(payload),
        })
        if (res.trip) {
          setTrips((prev) => prev.map((t) => (t.id === res.trip.id ? res.trip : t)))
        }
      } catch (err: any) {
        setGpsError(err.message || 'Network error sending GPS update. Retrying on next fix...')
      }
    }
  }

  const startGpsBroadcast = async (tripId: number) => {
    setGpsError('')
    if (!('geolocation' in navigator)) {
      setGpsError('Geolocation API is not supported on this browser/device.')
      return
    }
    try {
      if ('wakeLock' in navigator) {
        wakeLockRef.current = await (navigator as any).wakeLock.request('screen')
      }
    } catch {
      // Wake lock optional
    }

    seqRef.current = activeTrip?.last_sequence_no || 0
    setGpsSharing(true)

    watchIdRef.current = navigator.geolocation.watchPosition(
      (pos) => {
        setGpsError('')
        sendGpsFix(tripId, pos)
      },
      (err) => {
        if (err.code === err.PERMISSION_DENIED) {
          setGpsError('Location permission denied. Enable GPS permission in browser settings and retry.')
          stopGpsBroadcast()
        } else if (err.code === err.POSITION_UNAVAILABLE) {
          setGpsError('GPS position unavailable. Move outdoors or check device location services.')
        } else if (err.code === err.TIMEOUT) {
          setGpsError('GPS fix timed out. Waiting for satellite/network lock...')
        } else {
          setGpsError(err.message)
        }
      },
      {
        enableHighAccuracy: true,
        maximumAge: 3000,
        timeout: 15000,
      }
    )
  }

  const handleCreateAndStart = async (routeId: number, busId: number, scheduleId?: number) => {
    setError('')
    setInfoMsg('')
    try {
      const created = await apiRequest<{ trip: Trip }>('/api/trips', {
        method: 'POST',
        body: JSON.stringify({ route_id: routeId, bus_id: busId, schedule_id: scheduleId }),
      })
      const started = await apiRequest<{ trip: Trip }>(`/api/trips/${created.trip.id}/start`, {
        method: 'POST',
      })
      await loadData()
      setInfoMsg(`Trip #${started.trip.id} started. Tap "Share Smartphone GPS" to broadcast location.`)
    } catch (err: any) {
      setError(err.message || 'Could not start trip.')
    }
  }

  const handleEndTrip = async (tripId: number) => {
    stopGpsBroadcast()
    try {
      await apiRequest(`/api/trips/${tripId}/end`, { method: 'POST' })
      setInfoMsg(`Trip #${tripId} ended and GPS sharing stopped.`)
      await loadData()
    } catch (err: any) {
      setError(err.message || 'Could not end trip.')
    }
  }

  const handleReportEvent = async (e: FormEvent) => {
    e.preventDefault()
    if (!activeTrip) return
    try {
      const res = await apiRequest<{ trip: Trip }>(`/api/trips/${activeTrip.id}/events`, {
        method: 'POST',
        body: JSON.stringify({ event_type: eventType, description: eventDesc }),
      })
      setTrips((prev) => prev.map((t) => (t.id === res.trip.id ? res.trip : t)))
      setEventDesc('')
      setInfoMsg(`Reported ${eventType.replace('_', ' ')} to students and transport admin.`)
    } catch (err: any) {
      setError(err.message || 'Failed to report event.')
    }
  }

  if (loading) return <div className="p-8 text-center text-sm text-slate-500">Loading Driver Console...</div>

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900 flex items-center gap-2">
          <Compass className="w-5 h-5 text-blue-600" />
          Driver Trip &amp; Smartphone GPS Console
        </h2>
        <p className="text-sm text-slate-500">Start your assigned trip, broadcast real-time GPS, and report delays or breakdowns.</p>
      </div>

      {error && (
        <div className="p-3 bg-red-50 border border-red-200 rounded-xl text-sm text-red-700 flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}
      {infoMsg && (
        <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-xl text-sm text-emerald-800">
          {infoMsg}
        </div>
      )}

      {activeTrip ? (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Active Trip & GPS Controls */}
          <div className="lg:col-span-2 space-y-4">
            <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-slate-900 text-lg">
                      Trip #{activeTrip.id} — {activeTrip.route_code}
                    </span>
                    <StatusBadge status={activeTrip.status} />
                  </div>
                  <p className="text-xs text-slate-500">
                    Bus {activeTrip.bus_number} • Started {formatDateTime(activeTrip.started_at)}
                  </p>
                </div>

                <div className="flex flex-wrap gap-2">
                  {!gpsSharing ? (
                    <button
                      onClick={() => startGpsBroadcast(activeTrip.id)}
                      className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-semibold flex items-center gap-2"
                    >
                      <Radio className="w-4 h-4" />
                      Share Smartphone GPS
                    </button>
                  ) : (
                    <button
                      onClick={stopGpsBroadcast}
                      className="px-4 py-2 rounded-lg bg-amber-600 hover:bg-amber-700 text-white text-sm font-semibold flex items-center gap-2"
                    >
                      <Square className="w-4 h-4" />
                      Pause GPS Sharing
                    </button>
                  )}

                  <button
                    onClick={() => handleEndTrip(activeTrip.id)}
                    className="px-4 py-2 rounded-lg bg-red-600 hover:bg-red-700 text-white text-sm font-semibold"
                  >
                    End Trip
                  </button>
                </div>
              </div>

              {gpsError && (
                <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-xs flex items-center gap-2">
                  <WifiOff className="w-4 h-4 shrink-0" />
                  <span>{gpsError}</span>
                </div>
              )}

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 p-3 rounded-lg bg-slate-50 border border-slate-200 text-xs">
                <div>
                  <span className="text-slate-500">GPS Broadcast</span>
                  <p className={`font-bold mt-0.5 ${gpsSharing ? 'text-emerald-700' : 'text-slate-600'}`}>
                    {gpsSharing ? 'ACTIVE' : 'STOPPED'}
                  </p>
                </div>
                <div>
                  <span className="text-slate-500">Last Coordinates</span>
                  <p className="font-mono font-semibold text-slate-800 mt-0.5">
                    {lastFix ? `${lastFix.lat.toFixed(5)}, ${lastFix.lng.toFixed(5)}` : 'Waiting...'}
                  </p>
                </div>
                <div>
                  <span className="text-slate-500">Speed / Accuracy</span>
                  <p className="font-semibold text-slate-800 mt-0.5">
                    {lastFix ? `${lastFix.speedKmh} km/h (±${lastFix.accuracy}m)` : '—'}
                  </p>
                </div>
                <div>
                  <span className="text-slate-500">Last Ping Sent</span>
                  <p className="font-semibold text-slate-800 mt-0.5">
                    {lastFix ? `${lastFix.sentAt} (#${lastFix.seq})` : '—'}
                  </p>
                </div>
              </div>
            </div>

            <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
              <h3 className="text-sm font-bold text-slate-900 mb-3 flex items-center gap-2">
                <Navigation className="w-4 h-4 text-blue-600" />
                Assigned Route Map
              </h3>
              <LiveMap
                route={activeRoute}
                buses={[{ trip: activeTrip, route: activeRoute }]}
                heightClass="h-[360px]"
              />
            </div>
          </div>

          {/* Incident Report & Stops */}
          <div className="space-y-4">
            <form onSubmit={handleReportEvent} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
              <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <ShieldAlert className="w-4 h-4 text-orange-600" />
                Report Delay / Breakdown / Route Change
              </h3>
              <select
                value={eventType}
                onChange={(e) => setEventType(e.target.value as any)}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
              >
                <option value="delay">Traffic / Schedule Delay</option>
                <option value="breakdown">Bus Breakdown (Critical)</option>
                <option value="route_change">Route Diversion / Change</option>
                <option value="resumed">Normal Operations Resumed</option>
              </select>
              <textarea
                required
                rows={3}
                placeholder="Describe reason & estimated impact..."
                value={eventDesc}
                onChange={(e) => setEventDesc(e.target.value)}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
              />
              <button
                type="submit"
                className="w-full py-2 rounded-lg bg-orange-600 hover:bg-orange-700 text-white text-sm font-semibold"
              >
                Broadcast Alert
              </button>
            </form>

            <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
              <h3 className="text-sm font-bold text-slate-900 mb-3">Route Stops</h3>
              <ol className="space-y-2 text-xs">
                {(activeRoute?.stops || []).map((s) => (
                  <li key={s.id} className="flex items-center justify-between py-1.5 border-b border-slate-100 last:border-0">
                    <span className="font-medium text-slate-800">
                      #{s.stop_order} {s.name}
                    </span>
                    <span className="text-slate-400">+{s.scheduled_offset_min}m</span>
                  </li>
                ))}
              </ol>
            </div>
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Assigned Schedules */}
          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
            <h3 className="text-sm font-bold text-slate-900">Your Scheduled Trips</h3>
            {schedules.length === 0 ? (
              <p className="text-sm text-slate-500">No schedules assigned yet.</p>
            ) : (
              schedules.map((s) => (
                <div key={s.id} className="p-3.5 rounded-lg border border-slate-200 flex items-center justify-between gap-3">
                  <div>
                    <p className="font-bold text-sm text-slate-900">
                      {s.route_code} — {s.shift_name}
                    </p>
                    <p className="text-xs text-slate-500">
                      Bus {s.bus_number} • {s.departure_time} – {s.arrival_time}
                    </p>
                  </div>
                  <button
                    onClick={() => handleCreateAndStart(s.route_id, s.bus_id, s.id)}
                    className="px-3 py-2 rounded-lg bg-blue-700 hover:bg-blue-800 text-white text-xs font-semibold flex items-center gap-1.5 shrink-0"
                  >
                    <Play className="w-3.5 h-3.5" />
                    Start Trip
                  </button>
                </div>
              ))
            )}
          </div>

          {/* Ad-hoc Start */}
          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-4">
            <h3 className="text-sm font-bold text-slate-900">Start Unscheduled / Replacement Trip</h3>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Route</label>
              <select
                value={newRouteId}
                onChange={(e) => setNewRouteId(e.target.value)}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
              >
                {routes.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.route_code} - {r.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Bus</label>
              <select
                value={newBusId}
                onChange={(e) => setNewBusId(e.target.value)}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
              >
                {buses.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.bus_number} ({b.model})
                  </option>
                ))}
              </select>
            </div>
            <button
              onClick={() => handleCreateAndStart(Number(newRouteId), Number(newBusId))}
              disabled={!newRouteId || !newBusId}
              className="w-full py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-semibold flex items-center justify-center gap-2"
            >
              <Play className="w-4 h-4" />
              Start Trip Now
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
