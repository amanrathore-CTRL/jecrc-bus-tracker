import { FormEvent, useEffect, useState } from 'react'
import { ArrowDown, ArrowUp, MapPin, Plus, Route as RouteIcon, Trash2 } from 'lucide-react'
import { apiRequest } from '../lib/api'
import { LiveMap } from '../components/LiveMap'
import type { RouteItem, RouteStop } from '../types'

export function RoutesManagementPage() {
  const [routes, setRoutes] = useState<RouteItem[]>([])
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')

  const [newRoute, setNewRoute] = useState({
    route_code: '',
    name: '',
    origin_name: '',
    destination_name: 'JECRC University Campus',
    estimated_duration_min: 45,
  })

  const [newStop, setNewStop] = useState({
    name: '',
    landmark: '',
    latitude: '',
    longitude: '',
    scheduled_offset_min: 0,
  })

  const load = async () => {
    const res = await apiRequest<{ routes: RouteItem[] }>('/api/routes')
    setRoutes(res.routes || [])
    if (!selectedId && res.routes?.length) {
      setSelectedId(res.routes[0].id)
    }
  }

  useEffect(() => {
    load().catch((e) => setError(e.message))
  }, [])

  const selectedRoute = routes.find((r) => r.id === selectedId) || null

  const createRoute = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    setMsg('')
    try {
      const res = await apiRequest<{ route: RouteItem }>('/api/routes', {
        method: 'POST',
        body: JSON.stringify(newRoute),
      })
      setNewRoute({
        route_code: '',
        name: '',
        origin_name: '',
        destination_name: 'JECRC University Campus',
        estimated_duration_min: 45,
      })
      setSelectedId(res.route.id)
      setMsg(`Created route ${res.route.route_code}. Click the map to add stops!`)
      await load()
    } catch (err: any) {
      setError(err.message)
    }
  }

  const deleteRoute = async (id: number) => {
    await apiRequest(`/api/routes/${id}`, { method: 'DELETE' })
    setSelectedId(null)
    await load()
  }

  const addStop = async (e: FormEvent) => {
    e.preventDefault()
    if (!selectedRoute) return
    setError('')
    try {
      await apiRequest(`/api/routes/${selectedRoute.id}/stops`, {
        method: 'POST',
        body: JSON.stringify({
          name: newStop.name,
          landmark: newStop.landmark,
          latitude: Number(newStop.latitude),
          longitude: Number(newStop.longitude),
          scheduled_offset_min: Number(newStop.scheduled_offset_min),
        }),
      })
      setNewStop({ name: '', landmark: '', latitude: '', longitude: '', scheduled_offset_min: 0 })
      setMsg('Stop added and route distance updated.')
      await load()
    } catch (err: any) {
      setError(err.message)
    }
  }

  const moveStop = async (idx: number, dir: -1 | 1) => {
    if (!selectedRoute?.stops) return
    const list = [...selectedRoute.stops]
    const target = idx + dir
    if (target < 0 || target >= list.length) return
    ;[list[idx], list[target]] = [list[target], list[idx]]
    await apiRequest(`/api/routes/${selectedRoute.id}/stops/reorder`, {
      method: 'PUT',
      body: JSON.stringify({ stop_ids: list.map((s) => s.id) }),
    })
    await load()
  }

  const deleteStop = async (stopId: number) => {
    if (!selectedRoute) return
    await apiRequest(`/api/routes/${selectedRoute.id}/stops/${stopId}`, { method: 'DELETE' })
    await load()
  }

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-xl font-bold text-slate-900 flex items-center gap-2">
          <RouteIcon className="w-5 h-5 text-blue-600" />
          Routes &amp; Stop Ordering Builder
        </h2>
        <p className="text-sm text-slate-500">Create bus corridors, click the map to capture stop GPS coordinates, and reorder stops.</p>
      </div>

      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-sm text-red-700">{error}</div>}
      {msg && <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg text-sm text-emerald-800">{msg}</div>}

      {/* Create Route Form */}
      <form onSubmit={createRoute} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
        <h3 className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
          <Plus className="w-4 h-4 text-blue-600" /> Create New Route
        </h3>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          <input
            required
            placeholder="Code (e.g., R-104)"
            value={newRoute.route_code}
            onChange={(e) => setNewRoute({ ...newRoute, route_code: e.target.value })}
            className="px-3 py-2 text-sm border border-slate-300 rounded-lg"
          />
          <input
            required
            placeholder="Route Name"
            value={newRoute.name}
            onChange={(e) => setNewRoute({ ...newRoute, name: e.target.value })}
            className="px-3 py-2 text-sm border border-slate-300 rounded-lg lg:col-span-2"
          />
          <input
            required
            placeholder="Origin Stop"
            value={newRoute.origin_name}
            onChange={(e) => setNewRoute({ ...newRoute, origin_name: e.target.value })}
            className="px-3 py-2 text-sm border border-slate-300 rounded-lg"
          />
          <button className="px-4 py-2 rounded-lg bg-blue-700 hover:bg-blue-800 text-white text-xs font-semibold">
            Create Route
          </button>
        </div>
      </form>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Route Selector & Stops List */}
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-4">
          <div className="flex items-center justify-between gap-2">
            <select
              value={selectedId || ''}
              onChange={(e) => setSelectedId(Number(e.target.value))}
              className="flex-1 px-3 py-2 text-sm font-semibold border border-slate-300 rounded-lg bg-white"
            >
              {routes.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.route_code} — {r.name} ({r.total_distance_km} km)
                </option>
              ))}
            </select>
            {selectedRoute && (
              <button
                onClick={() => deleteRoute(selectedRoute.id)}
                className="p-2 text-red-600 hover:bg-red-50 rounded-lg border border-red-200"
                title="Delete Route"
              >
                <Trash2 className="w-4 h-4" />
              </button>
            )}
          </div>

          {selectedRoute && (
            <>
              <div className="space-y-2 max-h-[300px] overflow-y-auto">
                {(selectedRoute.stops || []).map((s: RouteStop, idx: number) => (
                  <div key={s.id} className="p-2.5 rounded-lg border border-slate-200 bg-slate-50 flex items-center justify-between gap-2">
                    <div className="min-w-0">
                      <p className="text-xs font-bold text-slate-900 truncate">
                        #{s.stop_order} {s.name}
                      </p>
                      <p className="text-[11px] text-slate-500 font-mono">
                        {s.latitude.toFixed(4)}, {s.longitude.toFixed(4)} • {s.offset_distance_km} km
                      </p>
                    </div>
                    <div className="flex items-center gap-1 shrink-0">
                      <button
                        onClick={() => moveStop(idx, -1)}
                        disabled={idx === 0}
                        className="p-1 rounded hover:bg-slate-200 disabled:opacity-30"
                        title="Move up"
                      >
                        <ArrowUp className="w-3.5 h-3.5" />
                      </button>
                      <button
                        onClick={() => moveStop(idx, 1)}
                        disabled={idx === (selectedRoute.stops?.length || 0) - 1}
                        className="p-1 rounded hover:bg-slate-200 disabled:opacity-30"
                        title="Move down"
                      >
                        <ArrowDown className="w-3.5 h-3.5" />
                      </button>
                      <button
                        onClick={() => deleteStop(s.id)}
                        className="p-1 rounded text-red-600 hover:bg-red-50"
                        title="Delete Stop"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                ))}
              </div>

              <form onSubmit={addStop} className="pt-3 border-t border-slate-200 space-y-2.5">
                <p className="text-xs font-bold text-slate-800 flex items-center gap-1.5">
                  <MapPin className="w-3.5 h-3.5 text-blue-600" /> Add Stop (or click map)
                </p>
                <input
                  required
                  placeholder="Stop Name"
                  value={newStop.name}
                  onChange={(e) => setNewStop({ ...newStop, name: e.target.value })}
                  className="w-full px-3 py-1.5 text-sm border border-slate-300 rounded-lg"
                />
                <input
                  placeholder="Landmark (optional)"
                  value={newStop.landmark}
                  onChange={(e) => setNewStop({ ...newStop, landmark: e.target.value })}
                  className="w-full px-3 py-1.5 text-sm border border-slate-300 rounded-lg"
                />
                <div className="grid grid-cols-2 gap-2">
                  <input
                    required
                    type="number"
                    step="any"
                    placeholder="Latitude"
                    value={newStop.latitude}
                    onChange={(e) => setNewStop({ ...newStop, latitude: e.target.value })}
                    className="px-2.5 py-1.5 text-xs border border-slate-300 rounded-lg"
                  />
                  <input
                    required
                    type="number"
                    step="any"
                    placeholder="Longitude"
                    value={newStop.longitude}
                    onChange={(e) => setNewStop({ ...newStop, longitude: e.target.value })}
                    className="px-2.5 py-1.5 text-xs border border-slate-300 rounded-lg"
                  />
                </div>
                <button className="w-full py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold">
                  Add Stop to Route
                </button>
              </form>
            </>
          )}
        </div>

        {/* Interactive Map */}
        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
          <LiveMap
            route={selectedRoute}
            heightClass="h-[520px]"
            clickToAddHint="Click anywhere on the map to pre-fill Lat/Lng for a new stop"
            onMapClick={(lat, lng) =>
              setNewStop((prev) => ({ ...prev, latitude: String(lat), longitude: String(lng) }))
            }
          />
        </div>
      </div>
    </div>
  )
}
