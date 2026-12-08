import { useEffect, useState } from 'react'
import {
  AlertTriangle,
  Bus as BusIcon,
  Clock,
  MapPin,
  Navigation,
  Phone,
  Radio,
  RefreshCw,
} from 'lucide-react'
import { apiRequest } from '../lib/api'
import { getSocket } from '../lib/socket'
import { formatAgeSeconds, formatDistanceMeters, formatTimeOnly } from '../lib/format'
import { LiveMap } from '../components/LiveMap'
import { StatusBadge } from '../components/StatusBadge'
import type { Allocation, EtaPrediction, RouteItem, ScheduleItem, Trip } from '../types'

interface MyTransportResponse {
  allocated: boolean
  allocation: Allocation | null
  route: RouteItem | null
  schedules?: ScheduleItem[]
  active_trip: Trip | null
  eta: EtaPrediction | null
}

export function StudentDashboard() {
  const [data, setData] = useState<MyTransportResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [socketConnected, setSocketConnected] = useState(false)
  const [tickNow, setTickNow] = useState(Date.now())

  const loadTransport = async () => {
    try {
      const res = await apiRequest<MyTransportResponse>('/api/allocations/me')
      setData(res)
      setError('')
    } catch (err: any) {
      setError(err.message || 'Failed to load transport details.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadTransport()
    const timer = setInterval(() => setTickNow(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [])

  useEffect(() => {
    const sock = getSocket()
    if (!sock) return

    setSocketConnected(sock.connected)
    const onConnect = () => setSocketConnected(true)
    const onDisconnect = () => setSocketConnected(false)

    const onLocationUpdate = (payload: { trip: Trip; eta: EtaPrediction }) => {
      setData((prev) => {
        if (!prev || !prev.route || payload.trip.route_id !== prev.route.id) return prev
        return {
          ...prev,
          active_trip: payload.trip,
          eta: payload.eta,
        }
      })
    }

    const onTripStatus = (trip: Trip) => {
      setData((prev) => {
        if (!prev || !prev.route || trip.route_id !== prev.route.id) return prev
        if (trip.status === 'completed' || trip.status === 'cancelled') {
          return { ...prev, active_trip: null, eta: null }
        }
        return { ...prev, active_trip: trip }
      })
    }

    sock.on('connect', onConnect)
    sock.on('disconnect', onDisconnect)
    sock.on('bus:location_update', onLocationUpdate)
    sock.on('trip:status_changed', onTripStatus)

    if (data?.active_trip?.id) {
      sock.emit('join_trip', { trip_id: data.active_trip.id })
    }

    return () => {
      sock.off('connect', onConnect)
      sock.off('disconnect', onDisconnect)
      sock.off('bus:location_update', onLocationUpdate)
      sock.off('trip:status_changed', onTripStatus)
    }
  }, [data?.active_trip?.id])

  if (loading) {
    return <div className="p-10 text-center text-sm text-slate-500">Loading your transport dashboard...</div>
  }

  if (error) {
    return (
      <div className="p-6 bg-red-50 border border-red-200 rounded-xl text-red-700 text-sm flex items-center justify-between">
        <span>{error}</span>
        <button onClick={loadTransport} className="px-3 py-1.5 bg-red-600 text-white rounded-lg text-xs font-semibold">
          Retry
        </button>
      </div>
    )
  }

  if (!data?.allocated || !data.allocation || !data.route) {
    return (
      <div className="bg-white rounded-xl border border-slate-200 p-8 text-center space-y-2">
        <BusIcon className="w-10 h-10 text-slate-400 mx-auto" />
        <h2 className="text-lg font-bold text-slate-900">No Bus Route Allocated Yet</h2>
        <p className="text-sm text-slate-500 max-w-md mx-auto">
          Your student account does not have an active bus allocation yet. Please contact the JECRC Transport Office to allocate your route and pickup stop.
        </p>
      </div>
    )
  }

  const { allocation, route, active_trip: trip, eta, schedules = [] } = data

  // Live local GPS age calculation so stale signal is immediately visible
  const liveAgeSec = trip?.last_gps_at
    ? Math.max(0, Math.floor((tickNow - new Date(trip.last_gps_at).getTime()) / 1000))
    : trip?.gps_age_sec ?? null
  const isStale = trip ? (liveAgeSec === null ? true : liveAgeSec > 45 || trip.is_gps_stale) : false

  const myPickupEta = eta?.stops.find((s) => s.stop_id === allocation.pickup_stop_id)

  return (
    <div className="space-y-6">
      {/* Top Status & Transport Card */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <div className="flex flex-wrap items-center gap-2 mb-1">
                <span className="px-2.5 py-0.5 rounded bg-rose-100 text-[#8B1E24] text-xs font-bold">
                  {route.route_code}
                </span>
                <StatusBadge
                  status={allocation.batch || 'morning'}
                  label={allocation.batch === 'evening' ? 'EVENING BATCH (1:00–6:00)' : 'MORNING BATCH (8:00–12:50)'}
                />
                {allocation.bus_type && <StatusBadge status={allocation.bus_type} />}
                <StatusBadge status={allocation.status} />
                {trip && (
                  <StatusBadge
                    status={trip.tracking_mode}
                    label={trip.is_demo ? 'DEMO MODE' : 'REAL GPS'}
                  />
                )}
              </div>
              <h2 className="text-lg font-bold text-slate-900">{route.name}</h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Pickup: <strong className="text-slate-700">{allocation.pickup_stop?.name || 'Not set'}</strong> • Drop-off:{' '}
                <strong className="text-slate-700">{allocation.dropoff_stop?.name || route.destination_name}</strong>
              </p>
            </div>

            <div className="flex items-center gap-2">
              <span
                className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold ${
                  socketConnected ? 'bg-emerald-50 text-emerald-700' : 'bg-amber-50 text-amber-700'
                }`}
              >
                <Radio className="w-3.5 h-3.5" />
                {socketConnected ? 'Live Stream Connected' : 'Reconnecting...'}
              </span>
              <button
                onClick={loadTransport}
                className="p-2 rounded-lg border border-slate-200 hover:bg-slate-100 text-slate-600"
                title="Refresh"
              >
                <RefreshCw className="w-4 h-4" />
              </button>
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mt-4 pt-4 border-t border-slate-100 text-xs">
            <div>
              <p className="text-slate-500">Assigned Bus</p>
              <p className="font-bold text-slate-900 text-sm mt-0.5">{allocation.bus_number || trip?.bus_number || 'TBD'}</p>
            </div>
            <div>
              <p className="text-slate-500">Driver</p>
              <p className="font-bold text-slate-900 text-sm mt-0.5">{trip?.driver_name || 'Assigned per shift'}</p>
              {trip?.driver_phone && (
                <p className="text-[11px] text-slate-500 flex items-center gap-1">
                  <Phone className="w-3 h-3" /> {trip.driver_phone}
                </p>
              )}
            </div>
            <div>
              <p className="text-slate-500">Trip Status</p>
              <div className="mt-1">
                {trip ? <StatusBadge status={trip.status} /> : <StatusBadge status="scheduled" label="NOT STARTED" />}
              </div>
            </div>
            <div>
              <p className="text-slate-500">Last GPS Ping</p>
              <p className={`font-bold text-sm mt-0.5 ${isStale ? 'text-red-600' : 'text-emerald-700'}`}>
                {trip ? formatAgeSeconds(liveAgeSec) : 'No active trip'}
              </p>
            </div>
          </div>
        </div>

        {/* Highlighted Pickup ETA Card */}
        <div className="bg-[#DE1819] text-white rounded-xl p-5 shadow-sm border-b-4 border-[#FFC53A] flex flex-col justify-between">
          <div>
            <p className="text-xs uppercase tracking-wider text-[#FFC53A] font-semibold flex items-center gap-1.5">
              <Clock className="w-4 h-4" />
              ETA to Your Pickup Stop
            </p>
            <h3 className="text-base font-bold mt-1">{allocation.pickup_stop?.name || 'Pickup Stop'}</h3>
          </div>

          <div className="my-4">
            {!trip ? (
              <p className="text-sm text-blue-100">Bus trip has not started yet.</p>
            ) : myPickupEta?.status === 'passed' ? (
              <p className="text-2xl font-extrabold text-amber-300">Stop Passed</p>
            ) : myPickupEta?.eta_minutes != null ? (
              <div>
                <p className="text-3xl font-extrabold">
                  {myPickupEta.eta_minutes <= 1 ? 'Arriving Now' : `${myPickupEta.eta_minutes} min`}
                </p>
                <p className="text-xs text-blue-100 mt-1">
                  Est. Arrival: <strong>{formatTimeOnly(myPickupEta.eta_iso)}</strong> •{' '}
                  {formatDistanceMeters(myPickupEta.distance_remaining_m)} away
                </p>
              </div>
            ) : (
              <p className="text-sm text-blue-100">Waiting for first GPS fix...</p>
            )}
          </div>

          <div className="text-[11px] text-blue-200 flex items-center justify-between border-t border-white/15 pt-2">
            <span>Speed: {trip?.current_speed_kmh ?? 0} km/h</span>
            <span>Confidence: {eta?.confidence?.toUpperCase() || 'N/A'}</span>
          </div>
        </div>
      </div>

      {/* Warning Banners (Stale GPS / Deviation / Breakdown) */}
      {trip && isStale && (
        <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-300 text-amber-900 text-sm flex items-center gap-2.5">
          <AlertTriangle className="w-5 h-5 text-amber-600 shrink-0" />
          <div>
            <strong>Stale Location Warning:</strong> Last GPS update was {formatAgeSeconds(liveAgeSec)}. The driver&apos;s phone may have lost signal or closed the browser.
          </div>
        </div>
      )}

      {trip?.is_deviated && (
        <div className="p-3.5 rounded-xl bg-red-50 border border-red-300 text-red-900 text-sm flex items-center gap-2.5">
          <AlertTriangle className="w-5 h-5 text-red-600 shrink-0" />
          <div>
            <strong>Route Deviation Alert:</strong> Bus is currently {Math.round(trip.current_deviation_m)}m off the assigned route corridor.
          </div>
        </div>
      )}

      {/* Map + Per-Stop ETA Table */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <div className="xl:col-span-2 bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
              <Navigation className="w-4 h-4 text-blue-600" />
              Live Route &amp; Bus Map
            </h3>
            {trip?.is_demo && (
              <span className="px-2.5 py-0.5 rounded-full bg-purple-100 text-purple-800 text-xs font-bold">
                DEMO MODE SIMULATION
              </span>
            )}
          </div>
          <LiveMap
            route={route}
            buses={trip ? [{ trip: { ...trip, gps_age_sec: liveAgeSec, is_gps_stale: isStale }, route }] : []}
            highlightStopId={allocation.pickup_stop_id}
            heightClass="h-[430px]"
          />
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-col">
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2 mb-3">
            <MapPin className="w-4 h-4 text-blue-600" />
            Stop-by-Stop ETA
          </h3>

          <div className="flex-1 overflow-y-auto divide-y divide-slate-100 max-h-[430px]">
            {(route.stops || []).map((stop) => {
              const stopEta = eta?.stops.find((x) => x.stop_id === stop.id)
              const isMine = stop.id === allocation.pickup_stop_id
              return (
                <div
                  key={stop.id}
                  className={`py-2.5 px-2 rounded-lg flex items-center justify-between gap-2 ${
                    isMine ? 'bg-amber-50 border border-amber-200' : ''
                  }`}
                >
                  <div>
                    <div className="flex items-center gap-1.5">
                      <span className="w-5 h-5 rounded-full bg-slate-200 text-slate-700 text-[11px] font-bold flex items-center justify-center">
                        {stop.stop_order}
                      </span>
                      <span className="text-sm font-semibold text-slate-900">{stop.name}</span>
                      {isMine && (
                        <span className="text-[10px] font-bold px-1.5 py-0.5 rounded bg-amber-200 text-amber-900">
                          YOUR STOP
                        </span>
                      )}
                    </div>
                    <p className="text-[11px] text-slate-500 ml-6">
                      {stop.landmark || `Offset ${stop.offset_distance_km} km`}
                    </p>
                  </div>

                  <div className="text-right shrink-0">
                    {!trip ? (
                      <span className="text-xs text-slate-400">+{stop.scheduled_offset_min}m sched</span>
                    ) : stopEta?.status === 'passed' ? (
                      <span className="text-xs font-semibold text-slate-400">Passed</span>
                    ) : stopEta?.eta_minutes != null ? (
                      <div>
                        <span className={`text-xs font-bold ${stopEta.status === 'next' ? 'text-emerald-700' : 'text-blue-700'}`}>
                          {stopEta.eta_minutes} min
                        </span>
                        <div className="text-[10px] text-slate-400">{formatTimeOnly(stopEta.eta_iso)}</div>
                      </div>
                    ) : (
                      <span className="text-xs text-slate-400">—</span>
                    )}
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      </div>

      {/* Schedules */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <h3 className="text-sm font-bold text-slate-900 mb-3">Route Schedule</h3>
        {schedules.length === 0 ? (
          <p className="text-sm text-slate-500">No active schedules configured for this route.</p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {schedules.map((s) => (
              <div key={s.id} className="p-3 rounded-lg border border-slate-200 bg-slate-50 flex items-center justify-between">
                <div>
                  <p className="font-semibold text-sm text-slate-900">{s.shift_name}</p>
                  <p className="text-xs text-slate-500">
                    Bus {s.bus_number} • Driver {s.driver_name} • {s.days_of_week}
                  </p>
                </div>
                <div className="text-right text-xs font-bold text-blue-700">
                  {s.departure_time} → {s.arrival_time}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
