import { useEffect, useState } from 'react'
import { AlertTriangle, Pause, Play, PlayCircle, RotateCw, Square } from 'lucide-react'
import { apiRequest } from '../lib/api'
import { getSocket } from '../lib/socket'
import { LiveMap } from '../components/LiveMap'
import { StatusBadge } from '../components/StatusBadge'
import type { Bus, EtaPrediction, RouteItem, SimulatorStatus, Trip } from '../types'

export function SimulatorPage() {
  const [status, setStatus] = useState<SimulatorStatus | null>(null)
  const [routes, setRoutes] = useState<RouteItem[]>([])
  const [buses, setBuses] = useState<Bus[]>([])
  const [liveTrip, setLiveTrip] = useState<Trip | null>(null)
  const [liveEta, setLiveEta] = useState<EtaPrediction | null>(null)

  const [routeId, setRouteId] = useState('')
  const [busId, setBusId] = useState('')
  const [intervalSec, setIntervalSec] = useState(2)
  const [speedKmh, setSpeedKmh] = useState(36)
  const [error, setError] = useState('')

  const load = async () => {
    const [stRes, rRes, bRes, liveRes] = await Promise.all([
      apiRequest<{ simulator: SimulatorStatus }>('/api/simulator/status'),
      apiRequest<{ routes: RouteItem[] }>('/api/routes'),
      apiRequest<{ buses: Bus[] }>('/api/buses'),
      apiRequest<{ active_trips: { trip: Trip; eta: EtaPrediction }[] }>('/api/tracking/live'),
    ])
    setStatus(stRes.simulator)
    setRoutes(rRes.routes || [])
    setBuses(bRes.buses || [])
    if (!routeId && rRes.routes?.length) setRouteId(String(rRes.routes[0].id))
    if (!busId && bRes.buses?.length) setBusId(String(bRes.buses[0].id))
    if (stRes.simulator.trip_id) {
      const match = liveRes.active_trips.find((x) => x.trip.id === stRes.simulator.trip_id)
      if (match) {
        setLiveTrip(match.trip)
        setLiveEta(match.eta)
      }
    } else {
      setLiveTrip(null)
      setLiveEta(null)
    }
  }

  useEffect(() => {
    load().catch((e) => setError(e.message))
  }, [])

  useEffect(() => {
    const sock = getSocket()
    if (!sock) return
    const onLoc = (payload: { trip: Trip; eta: EtaPrediction }) => {
      if (payload.trip.is_demo) {
        setLiveTrip(payload.trip)
        setLiveEta(payload.eta)
      }
    }
    const onStatus = (trip: Trip) => {
      if (trip.is_demo && (trip.status === 'completed' || trip.status === 'cancelled')) {
        setLiveTrip(null)
        setLiveEta(null)
        load()
      }
    }
    sock.on('bus:location_update', onLoc)
    sock.on('trip:status_changed', onStatus)
    return () => {
      sock.off('bus:location_update', onLoc)
      sock.off('trip:status_changed', onStatus)
    }
  }, [])

  const handleStart = async () => {
    setError('')
    try {
      const res = await apiRequest<{ status: SimulatorStatus; trip: Trip }>('/api/simulator/start', {
        method: 'POST',
        body: JSON.stringify({
          route_id: Number(routeId),
          bus_id: busId ? Number(busId) : undefined,
          interval_sec: intervalSec,
          speed_kmh: speedKmh,
        }),
      })
      setStatus(res.status)
      setLiveTrip(res.trip)
    } catch (err: any) {
      setError(err.message)
    }
  }

  const handlePause = async () => {
    const res = await apiRequest<SimulatorStatus>('/api/simulator/pause', { method: 'POST' })
    setStatus(res)
  }

  const handleResume = async () => {
    const res = await apiRequest<SimulatorStatus>('/api/simulator/resume', { method: 'POST' })
    setStatus(res)
  }

  const handleStop = async () => {
    const res = await apiRequest<{ simulator: SimulatorStatus }>('/api/simulator/stop', { method: 'POST' })
    setStatus(res.simulator)
    setLiveTrip(null)
    setLiveEta(null)
  }

  const toggleDeviation = async () => {
    if (!status) return
    const next = !status.inject_deviation
    const res = await apiRequest<SimulatorStatus>('/api/simulator/deviation', {
      method: 'POST',
      body: JSON.stringify({ enabled: next }),
    })
    setStatus(res)
  }

  const activeRoute = routes.find((r) => r.id === (status?.route_id || Number(routeId))) || null

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900 flex items-center gap-2">
            <PlayCircle className="w-5 h-5 text-purple-600" />
            Simulated GPS Demonstration Mode
          </h2>
          <p className="text-sm text-slate-500">
            Generates realistic movement along database routes using the exact same backend pipeline as real smartphone GPS.
          </p>
        </div>
        {status?.running && <StatusBadge status="demo_mode" label="DEMO MODE ACTIVE" />}
      </div>

      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-sm text-red-700">{error}</div>}

      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-4">
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Demonstration Route</label>
            <select
              disabled={status?.running}
              value={routeId}
              onChange={(e) => setRouteId(e.target.value)}
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white disabled:bg-slate-100"
            >
              {routes.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.route_code} — {r.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Bus</label>
            <select
              disabled={status?.running}
              value={busId}
              onChange={(e) => setBusId(e.target.value)}
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white disabled:bg-slate-100"
            >
              {buses.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.bus_number}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Interval (seconds)</label>
            <input
              type="number"
              min={1}
              max={10}
              disabled={status?.running}
              value={intervalSec}
              onChange={(e) => setIntervalSec(Number(e.target.value))}
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg disabled:bg-slate-100"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Cruise Speed (km/h)</label>
            <input
              type="number"
              min={15}
              max={70}
              disabled={status?.running}
              value={speedKmh}
              onChange={(e) => setSpeedKmh(Number(e.target.value))}
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg disabled:bg-slate-100"
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {!status?.running ? (
            <button
              onClick={handleStart}
              className="px-4 py-2 rounded-lg bg-purple-700 hover:bg-purple-800 text-white text-sm font-semibold flex items-center gap-2"
            >
              <Play className="w-4 h-4" /> Start Simulation
            </button>
          ) : (
            <>
              {status.paused ? (
                <button
                  onClick={handleResume}
                  className="px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-semibold flex items-center gap-2"
                >
                  <RotateCw className="w-4 h-4" /> Resume
                </button>
              ) : (
                <button
                  onClick={handlePause}
                  className="px-4 py-2 rounded-lg bg-amber-600 hover:bg-amber-700 text-white text-sm font-semibold flex items-center gap-2"
                >
                  <Pause className="w-4 h-4" /> Pause
                </button>
              )}

              <button
                onClick={toggleDeviation}
                className={`px-4 py-2 rounded-lg text-sm font-semibold flex items-center gap-2 border ${
                  status.inject_deviation
                    ? 'bg-red-600 text-white border-red-700'
                    : 'bg-white text-red-700 border-red-300 hover:bg-red-50'
                }`}
              >
                <AlertTriangle className="w-4 h-4" />
                {status.inject_deviation ? 'Return Bus to Route' : 'Test Off-Route Deviation (+260m)'}
              </button>

              <button
                onClick={handleStop}
                className="px-4 py-2 rounded-lg bg-slate-800 hover:bg-slate-900 text-white text-sm font-semibold flex items-center gap-2"
              >
                <Square className="w-4 h-4" /> Stop Simulation
              </button>
            </>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <LiveMap
            route={activeRoute}
            buses={liveTrip ? [{ trip: liveTrip, route: activeRoute }] : []}
            heightClass="h-[420px]"
          />
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-3">
          <h3 className="text-sm font-bold text-slate-900">Live Simulated Telemetry &amp; ETA</h3>
          {liveTrip ? (
            <div className="space-y-3 text-xs">
              <div className="p-3 rounded-lg bg-slate-50 border border-slate-200 space-y-1">
                <div>Trip ID: <strong>#{liveTrip.id}</strong> (DEMO MODE)</div>
                <div>Coordinates: <span className="font-mono">{liveTrip.current_lat?.toFixed(5)}, {liveTrip.current_lng?.toFixed(5)}</span></div>
                <div>Speed: <strong>{liveTrip.current_speed_kmh} km/h</strong></div>
                <div>
                  Corridor Offset:{' '}
                  <strong className={liveTrip.is_deviated ? 'text-red-600' : 'text-emerald-700'}>
                    {Math.round(liveTrip.current_deviation_m)}m {liveTrip.is_deviated ? '(DEVIATION ALERT!)' : '(Normal)'}
                  </strong>
                </div>
              </div>
              <div className="divide-y divide-slate-100 max-h-[280px] overflow-y-auto">
                {(liveEta?.stops || []).map((s) => (
                  <div key={s.stop_id} className="py-2 flex justify-between">
                    <span className="font-medium text-slate-800">#{s.stop_order} {s.name}</span>
                    <span className={s.status === 'passed' ? 'text-slate-400' : 'font-bold text-blue-700'}>
                      {s.status === 'passed' ? 'Passed' : `${s.eta_minutes} min`}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <p className="text-sm text-slate-500">Click Start Simulation to stream live coordinates to all connected Student &amp; Admin dashboards.</p>
          )}
        </div>
      </div>
    </div>
  )
}
