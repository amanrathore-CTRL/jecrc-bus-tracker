import { FormEvent, useEffect, useState } from 'react'
import { CalendarClock, Play, Plus, Square, Trash2 } from 'lucide-react'
import { apiRequest } from '../lib/api'
import { StatusBadge } from '../components/StatusBadge'
import type { Bus, DriverProfile, RouteItem, ScheduleItem, Trip } from '../types'

export function TripsSchedulesPage() {
  const [schedules, setSchedules] = useState<ScheduleItem[]>([])
  const [trips, setTrips] = useState<Trip[]>([])
  const [routes, setRoutes] = useState<RouteItem[]>([])
  const [buses, setBuses] = useState<Bus[]>([])
  const [drivers, setDrivers] = useState<DriverProfile[]>([])
  const [batchFilter, setBatchFilter] = useState<'all' | 'morning' | 'evening'>('all')
  const [showCreate, setShowCreate] = useState(false)
  const [error, setError] = useState('')

  const [form, setForm] = useState({
    route_id: '',
    bus_id: '',
    driver_id: '',
    batch: 'morning' as 'morning' | 'evening',
    shift_name: 'Morning Pickup (8:00 AM Batch)',
    departure_time: '07:05',
    arrival_time: '07:55',
  })

  const load = async () => {
    const [sRes, tRes, rRes, bRes, dRes] = await Promise.all([
      apiRequest<{ schedules: ScheduleItem[] }>('/api/schedules'),
      apiRequest<{ trips: Trip[] }>('/api/trips'),
      apiRequest<{ routes: RouteItem[] }>('/api/routes'),
      apiRequest<{ buses: Bus[] }>('/api/buses'),
      apiRequest<{ drivers: DriverProfile[] }>('/api/drivers'),
    ])
    setSchedules(sRes.schedules || [])
    setTrips(tRes.trips || [])
    setRoutes(rRes.routes || [])
    setBuses(bRes.buses || [])
    setDrivers(dRes.drivers || [])
  }

  useEffect(() => {
    load().catch((e) => setError(e.message))
  }, [])

  const createSchedule = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    try {
      await apiRequest('/api/schedules', {
        method: 'POST',
        body: JSON.stringify({
          ...form,
          route_id: Number(form.route_id),
          bus_id: Number(form.bus_id),
          driver_id: Number(form.driver_id),
        }),
      })
      setShowCreate(false)
      await load()
    } catch (err: any) {
      setError(err.message)
    }
  }

  const dispatchTrip = async (s: ScheduleItem) => {
    setError('')
    try {
      const res = await apiRequest<{ trip: Trip }>('/api/trips', {
        method: 'POST',
        body: JSON.stringify({ schedule_id: s.id }),
      })
      await apiRequest(`/api/trips/${res.trip.id}/start`, { method: 'POST' })
      await load()
    } catch (err: any) {
      setError(err.message)
    }
  }

  const endTrip = async (tripId: number) => {
    await apiRequest(`/api/trips/${tripId}/end`, { method: 'POST' })
    await load()
  }

  const deleteSchedule = async (id: number) => {
    await apiRequest(`/api/schedules/${id}`, { method: 'DELETE' })
    await load()
  }

  const visibleSchedules = schedules.filter((s) => batchFilter === 'all' || s.batch === batchFilter)

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900 flex items-center gap-2">
            <CalendarClock className="w-5 h-5 text-[#8B1E24]" />
            Morning &amp; Evening Batch Schedules
          </h2>
          <p className="text-sm text-slate-500">
            Morning Batch (08:00 AM–12:50 PM) &amp; Evening Batch (01:00 PM–06:00 PM) dispatch control.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex rounded-lg border border-slate-200 bg-white p-1">
            <button
              onClick={() => setBatchFilter('all')}
              className={`px-3 py-1.5 rounded-md text-xs font-semibold ${
                batchFilter === 'all' ? 'bg-[#8B1E24] text-white' : 'text-slate-600 hover:bg-slate-100'
              }`}
            >
              All ({schedules.length})
            </button>
            <button
              onClick={() => setBatchFilter('morning')}
              className={`px-3 py-1.5 rounded-md text-xs font-semibold ${
                batchFilter === 'morning' ? 'bg-amber-600 text-white' : 'text-slate-600 hover:bg-slate-100'
              }`}
            >
              Morning (8:00–12:50)
            </button>
            <button
              onClick={() => setBatchFilter('evening')}
              className={`px-3 py-1.5 rounded-md text-xs font-semibold ${
                batchFilter === 'evening' ? 'bg-indigo-700 text-white' : 'text-slate-600 hover:bg-slate-100'
              }`}
            >
              Evening (1:00–6:00)
            </button>
          </div>

          <button
            onClick={() => setShowCreate((v) => !v)}
            className="px-3.5 py-2 rounded-lg bg-[#8B1E24] hover:bg-[#70161B] text-white text-xs font-semibold flex items-center gap-1.5"
          >
            <Plus className="w-4 h-4" />
            {showCreate ? 'Close' : 'Add Schedule'}
          </button>
        </div>
      </div>

      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-sm text-red-700">{error}</div>}

      {showCreate && (
        <form onSubmit={createSchedule} className="bg-white rounded-xl border border-rose-200 p-5 shadow-sm space-y-3">
          <h3 className="text-sm font-bold text-slate-900">Create Schedule</h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            <select
              required
              value={form.route_id}
              onChange={(e) => setForm({ ...form, route_id: e.target.value })}
              className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
            >
              <option value="">Select Route</option>
              {routes.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.route_code} — {r.origin_name}
                </option>
              ))}
            </select>
            <select
              required
              value={form.bus_id}
              onChange={(e) => setForm({ ...form, bus_id: e.target.value })}
              className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
            >
              <option value="">Select Bus</option>
              {buses.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.bus_number} ({b.bus_type})
                </option>
              ))}
            </select>
            <select
              required
              value={form.driver_id}
              onChange={(e) => setForm({ ...form, driver_id: e.target.value })}
              className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
            >
              <option value="">Select Driver</option>
              {drivers.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.full_name}
                </option>
              ))}
            </select>
            <select
              value={form.batch}
              onChange={(e) => setForm({ ...form, batch: e.target.value as 'morning' | 'evening' })}
              className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
            >
              <option value="morning">Morning Batch (8:00–12:50)</option>
              <option value="evening">Evening Batch (1:00–6:00)</option>
            </select>
            <input
              required
              placeholder="Shift Name"
              value={form.shift_name}
              onChange={(e) => setForm({ ...form, shift_name: e.target.value })}
              className="px-3 py-2 text-sm border border-slate-300 rounded-lg sm:col-span-2"
            />
            <input
              type="time"
              required
              value={form.departure_time}
              onChange={(e) => setForm({ ...form, departure_time: e.target.value })}
              className="px-3 py-2 text-sm border border-slate-300 rounded-lg"
            />
            <input
              type="time"
              required
              value={form.arrival_time}
              onChange={(e) => setForm({ ...form, arrival_time: e.target.value })}
              className="px-3 py-2 text-sm border border-slate-300 rounded-lg"
            />
          </div>
          <button className="px-4 py-2 rounded-lg bg-[#8B1E24] hover:bg-[#70161B] text-white text-xs font-semibold">
            Save Schedule
          </button>
        </form>
      )}

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 border-b text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Batch</th>
              <th className="px-4 py-3">Route &amp; Shift</th>
              <th className="px-4 py-3">Bus (AC/Non-AC) &amp; Driver</th>
              <th className="px-4 py-3">Timing</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {visibleSchedules.map((s) => (
              <tr key={s.id} className="hover:bg-slate-50/70">
                <td className="px-4 py-2.5">
                  <StatusBadge
                    status={s.batch}
                    label={s.batch === 'morning' ? 'MORNING (8–12:50)' : 'EVENING (1–6)'}
                  />
                </td>
                <td className="px-4 py-2.5">
                  <div className="font-semibold text-slate-900">
                    {s.route_code} — {s.shift_name}
                  </div>
                  <div className="text-xs text-slate-500">{s.days_of_week}</div>
                </td>
                <td className="px-4 py-2.5 text-xs">
                  <span className="font-semibold">{s.bus_number}</span>{' '}
                  {s.bus_type && <StatusBadge status={s.bus_type} />} • {s.driver_name}
                </td>
                <td className="px-4 py-2.5 font-semibold text-[#8B1E24] text-xs">
                  {s.departure_time} → {s.arrival_time}
                </td>
                <td className="px-4 py-2.5 text-right space-x-2">
                  <button
                    onClick={() => dispatchTrip(s)}
                    className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold"
                  >
                    <Play className="w-3 h-3" /> Dispatch
                  </button>
                  <button
                    onClick={() => deleteSchedule(s.id)}
                    className="p-1.5 text-red-600 hover:bg-red-50 rounded"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {trips.some((t) => ['in_progress', 'paused', 'delayed', 'breakdown'].includes(t.status)) && (
        <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-3">
          <h3 className="text-sm font-bold text-slate-900">Active Trips Control</h3>
          {trips
            .filter((t) => ['in_progress', 'paused', 'delayed', 'breakdown'].includes(t.status))
            .map((t) => (
              <div key={t.id} className="p-3 rounded-lg border border-slate-200 flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <span className="font-bold">Trip #{t.id} ({t.route_code})</span>
                  <StatusBadge status={t.status} />
                  <StatusBadge status={t.tracking_mode} label={t.is_demo ? 'DEMO MODE' : 'REAL GPS'} />
                </div>
                <button
                  onClick={() => endTrip(t.id)}
                  className="px-3 py-1.5 rounded bg-red-600 hover:bg-red-700 text-white text-xs font-semibold flex items-center gap-1"
                >
                  <Square className="w-3 h-3" /> End Trip
                </button>
              </div>
            ))}
        </div>
      )}
    </div>
  )
}
