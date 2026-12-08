import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  Activity,
  AlertTriangle,
  Bus,
  Navigation,
  PlayCircle,
  RefreshCw,
  Route as RouteIcon,
  Users,
} from 'lucide-react'
import { apiRequest } from '../lib/api'
import { getSocket } from '../lib/socket'
import { formatAgeSeconds } from '../lib/format'
import { LiveMap } from '../components/LiveMap'
import { StatusBadge } from '../components/StatusBadge'
import type { LiveTripBundle, RouteItem, Trip, EtaPrediction } from '../types'

interface OverviewData {
  summary: {
    total_students: number
    allocated_students: number
    total_drivers: number
    total_buses: number
    active_buses: number
    total_routes: number
    total_trips: number
    active_trips: number
    total_deviations: number
    average_speed_kmh: number
  }
}

export function AdminDashboard() {
  const [liveBundles, setLiveBundles] = useState<LiveTripBundle[]>([])
  const [allRoutes, setAllRoutes] = useState<RouteItem[]>([])
  const [overview, setOverview] = useState<OverviewData['summary'] | null>(null)
  const [loading, setLoading] = useState(true)
  const [tickNow, setTickNow] = useState(Date.now())

  const loadAll = async () => {
    try {
      const [liveRes, repRes, routesRes] = await Promise.all([
        apiRequest<{ active_trips: LiveTripBundle[] }>('/api/tracking/live'),
        apiRequest<OverviewData>('/api/reports/overview'),
        apiRequest<{ routes: RouteItem[] }>('/api/routes'),
      ])
      setLiveBundles(liveRes.active_trips || [])
      setOverview(repRes.summary)
      setAllRoutes(routesRes.routes || [])
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadAll()
    const timer = setInterval(() => setTickNow(Date.now()), 1000)
    return () => clearInterval(timer)
  }, [])

  useEffect(() => {
    const sock = getSocket()
    if (!sock) return

    const onUpdate = (payload: { trip: Trip; eta: EtaPrediction }) => {
      setLiveBundles((prev) => {
        const idx = prev.findIndex((b) => b.trip.id === payload.trip.id)
        if (idx >= 0) {
          const copy = [...prev]
          copy[idx] = { ...copy[idx], trip: payload.trip, eta: payload.eta }
          return copy
        }
        loadAll()
        return prev
      })
    }

    const onStatus = (trip: Trip) => {
      if (trip.status === 'completed' || trip.status === 'cancelled') {
        setLiveBundles((prev) => prev.filter((b) => b.trip.id !== trip.id))
      } else {
        loadAll()
      }
    }

    sock.on('bus:location_update', onUpdate)
    sock.on('trip:status_changed', onStatus)
    return () => {
      sock.off('bus:location_update', onUpdate)
      sock.off('trip:status_changed', onStatus)
    }
  }, [])

  const kpis = [
    {
      label: 'Active Trips Now',
      value: liveBundles.length,
      icon: Activity,
      color: 'text-emerald-700 bg-emerald-50',
    },
    {
      label: 'Fleet Buses',
      value: overview?.total_buses ?? '—',
      icon: Bus,
      color: 'text-blue-700 bg-blue-50',
    },
    {
      label: 'Allocated Students',
      value: overview ? `${overview.allocated_students}/${overview.total_students}` : '—',
      icon: Users,
      color: 'text-indigo-700 bg-indigo-50',
    },
    {
      label: 'Route Deviations',
      value: overview?.total_deviations ?? '—',
      icon: AlertTriangle,
      color: 'text-amber-700 bg-amber-50',
    },
  ]

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Admin Fleet Command Center</h2>
          <p className="text-sm text-slate-500">Live JECRC campus fleet monitoring, real-time telemetry, and route status.</p>
        </div>
        <div className="flex items-center gap-2">
          <Link
            to="/admin/simulator"
            className="px-3.5 py-2 rounded-lg bg-purple-700 hover:bg-purple-800 text-white text-xs font-semibold flex items-center gap-1.5"
          >
            <PlayCircle className="w-4 h-4" />
            Launch GPS Simulator
          </Link>
          <button
            onClick={loadAll}
            className="px-3 py-2 rounded-lg border border-slate-300 bg-white hover:bg-slate-100 text-xs font-semibold text-slate-700 flex items-center gap-1.5"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            Refresh
          </button>
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {kpis.map((k) => {
          const Icon = k.icon
          return (
            <div key={k.label} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex items-center gap-3">
              <div className={`w-10 h-10 rounded-lg flex items-center justify-center ${k.color}`}>
                <Icon className="w-5 h-5" />
              </div>
              <div>
                <p className="text-xs text-slate-500 font-medium">{k.label}</p>
                <p className="text-xl font-bold text-slate-900">{k.value}</p>
              </div>
            </div>
          )
        })}
      </div>

      {/* Live Fleet Map */}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <Navigation className="w-4 h-4 text-blue-600" />
            All Active Buses — Live Map
          </h3>
          <span className="text-xs text-slate-500">
            {loading ? 'Loading...' : `${liveBundles.length} active bus(es) on road`}
          </span>
        </div>
        <LiveMap
          routes={liveBundles.length === 0 ? allRoutes : []}
          buses={liveBundles.map((b) => {
            const age = b.trip.last_gps_at
              ? Math.max(0, Math.floor((tickNow - new Date(b.trip.last_gps_at).getTime()) / 1000))
              : b.trip.gps_age_sec
            return {
              trip: { ...b.trip, gps_age_sec: age },
              route: b.route,
            }
          })}
          heightClass="h-[420px]"
        />
      </div>

      {/* Active Trips Table */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <RouteIcon className="w-4 h-4 text-blue-600" />
            Active Trips Telemetry
          </h3>
          <Link to="/admin/trips" className="text-xs font-semibold text-blue-700 hover:underline">
            Manage Schedules &amp; Trips →
          </Link>
        </div>

        {liveBundles.length === 0 ? (
          <div className="p-6 text-center text-sm text-slate-500 bg-slate-50 rounded-lg border border-dashed border-slate-300">
            No active trips right now. Start a trip from the Driver Console or launch a demonstration run in the GPS Simulator.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b">
                <tr>
                  <th className="px-3 py-2.5">Trip / Route</th>
                  <th className="px-3 py-2.5">Bus &amp; Driver</th>
                  <th className="px-3 py-2.5">Mode</th>
                  <th className="px-3 py-2.5">Status</th>
                  <th className="px-3 py-2.5">Speed</th>
                  <th className="px-3 py-2.5">Deviation</th>
                  <th className="px-3 py-2.5">Last GPS</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {liveBundles.map(({ trip }) => {
                  const age = trip.last_gps_at
                    ? Math.max(0, Math.floor((tickNow - new Date(trip.last_gps_at).getTime()) / 1000))
                    : trip.gps_age_sec
                  return (
                    <tr key={trip.id}>
                      <td className="px-3 py-2.5 font-semibold">
                        #{trip.id} ({trip.route_code})
                      </td>
                      <td className="px-3 py-2.5">
                        {trip.bus_number} • <span className="text-slate-500">{trip.driver_name}</span>
                      </td>
                      <td className="px-3 py-2.5">
                        <StatusBadge status={trip.tracking_mode} label={trip.is_demo ? 'DEMO MODE' : 'REAL GPS'} />
                      </td>
                      <td className="px-3 py-2.5">
                        <StatusBadge status={trip.status} />
                      </td>
                      <td className="px-3 py-2.5">{trip.current_speed_kmh ?? 0} km/h</td>
                      <td className="px-3 py-2.5">
                        {trip.is_deviated ? (
                          <span className="text-red-600 font-bold">{Math.round(trip.current_deviation_m)}m OFF</span>
                        ) : (
                          <span className="text-emerald-700">On Route ({Math.round(trip.current_deviation_m)}m)</span>
                        )}
                      </td>
                      <td className="px-3 py-2.5 text-xs">{formatAgeSeconds(age)}</td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  )
}
