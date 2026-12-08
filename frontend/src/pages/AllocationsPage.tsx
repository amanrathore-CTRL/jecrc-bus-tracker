import { FormEvent, useEffect, useState } from 'react'
import { Plus, Search, Trash2, Users } from 'lucide-react'
import { apiRequest } from '../lib/api'
import { StatusBadge } from '../components/StatusBadge'
import type { Allocation, Bus, RouteItem, StudentProfile } from '../types'

export function AllocationsPage() {
  const [allocations, setAllocations] = useState<Allocation[]>([])
  const [students, setStudents] = useState<StudentProfile[]>([])
  const [routes, setRoutes] = useState<RouteItem[]>([])
  const [buses, setBuses] = useState<Bus[]>([])
  const [batchFilter, setBatchFilter] = useState<'all' | 'morning' | 'evening'>('all')
  const [search, setSearch] = useState('')
  const [showAssign, setShowAssign] = useState(false)
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')

  const [form, setForm] = useState({
    student_id: '',
    route_id: '',
    bus_id: '',
    pickup_stop_id: '',
    dropoff_stop_id: '',
    batch: 'morning' as 'morning' | 'evening',
    status: 'active',
  })

  const load = async () => {
    const [aRes, sRes, rRes, bRes] = await Promise.all([
      apiRequest<{ allocations: Allocation[] }>('/api/allocations'),
      apiRequest<{ students: StudentProfile[] }>('/api/students'),
      apiRequest<{ routes: RouteItem[] }>('/api/routes'),
      apiRequest<{ buses: Bus[] }>('/api/buses'),
    ])
    setAllocations(aRes.allocations || [])
    setStudents(sRes.students || [])
    setRoutes(rRes.routes || [])
    setBuses(bRes.buses || [])
  }

  useEffect(() => {
    load().catch((e) => setError(e.message))
  }, [])

  const selectedRoute = routes.find((r) => String(r.id) === form.route_id)

  const handleSave = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    setMsg('')
    try {
      await apiRequest('/api/allocations', {
        method: 'POST',
        body: JSON.stringify({
          student_id: Number(form.student_id),
          route_id: Number(form.route_id),
          bus_id: form.bus_id ? Number(form.bus_id) : null,
          pickup_stop_id: form.pickup_stop_id ? Number(form.pickup_stop_id) : null,
          dropoff_stop_id: form.dropoff_stop_id ? Number(form.dropoff_stop_id) : null,
          batch: form.batch,
          status: form.status,
        }),
      })
      setShowAssign(false)
      setMsg('Student transport allocation saved.')
      await load()
    } catch (err: any) {
      setError(err.message)
    }
  }

  const removeAllocation = async (id: number) => {
    await apiRequest(`/api/allocations/${id}`, { method: 'DELETE' })
    await load()
  }

  const q = search.trim().toLowerCase()
  const filtered = allocations
    .filter((a) => batchFilter === 'all' || a.batch === batchFilter)
    .filter(
      (a) =>
        !q ||
        (a.student_name || '').toLowerCase().includes(q) ||
        (a.roll_number || '').toLowerCase().includes(q) ||
        (a.route_code || '').toLowerCase().includes(q) ||
        (a.bus_number || '').toLowerCase().includes(q)
    )

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900 flex items-center gap-2">
            <Users className="w-5 h-5 text-[#8B1E24]" />
            Student Allocations ({allocations.length})
          </h2>
          <p className="text-sm text-slate-500">30 students per bus across Morning (8:00–12:50) &amp; Evening (1:00–6:00) batches.</p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex rounded-lg border border-slate-200 bg-white p-1">
            {(['all', 'morning', 'evening'] as const).map((b) => (
              <button
                key={b}
                onClick={() => setBatchFilter(b)}
                className={`px-3 py-1.5 rounded-md text-xs font-semibold capitalize ${
                  batchFilter === b ? 'bg-[#8B1E24] text-white' : 'text-slate-600 hover:bg-slate-100'
                }`}
              >
                {b === 'all' ? 'All' : b === 'morning' ? 'Morning (8–12:50)' : 'Evening (1–6)'}
              </button>
            ))}
          </div>

          <button
            onClick={() => setShowAssign((v) => !v)}
            className="px-3.5 py-2 rounded-lg bg-[#8B1E24] hover:bg-[#70161B] text-white text-xs font-semibold flex items-center gap-1.5"
          >
            <Plus className="w-4 h-4" />
            {showAssign ? 'Close' : 'Assign Student'}
          </button>
        </div>
      </div>

      <div className="relative max-w-sm">
        <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search student, roll #, route, or bus..."
          className="w-full pl-9 pr-3 py-2 text-sm bg-white border border-slate-200 rounded-lg"
        />
      </div>

      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-sm text-red-700">{error}</div>}
      {msg && <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg text-sm text-emerald-800">{msg}</div>}

      {showAssign && (
        <form onSubmit={handleSave} className="bg-white rounded-xl border border-rose-200 p-5 shadow-sm space-y-3">
          <h3 className="text-sm font-bold text-slate-900">Assign / Update Allocation</h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            <select
              required
              value={form.student_id}
              onChange={(e) => setForm({ ...form, student_id: e.target.value })}
              className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
            >
              <option value="">Select Student</option>
              {students.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.full_name} ({s.roll_number})
                </option>
              ))}
            </select>

            <select
              required
              value={form.route_id}
              onChange={(e) => setForm({ ...form, route_id: e.target.value, pickup_stop_id: '', dropoff_stop_id: '' })}
              className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
            >
              <option value="">Select Route</option>
              {routes.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.route_code} — {r.name}
                </option>
              ))}
            </select>

            <select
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
              disabled={!selectedRoute}
              value={form.pickup_stop_id}
              onChange={(e) => setForm({ ...form, pickup_stop_id: e.target.value })}
              className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white disabled:bg-slate-100"
            >
              <option value="">Pickup Stop</option>
              {(selectedRoute?.stops || []).map((st) => (
                <option key={st.id} value={st.id}>
                  #{st.stop_order} {st.name}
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

            <select
              value={form.status}
              onChange={(e) => setForm({ ...form, status: e.target.value })}
              className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
            >
              <option value="active">Active</option>
              <option value="pending">Pending</option>
              <option value="suspended">Suspended</option>
            </select>
          </div>
          <button className="px-4 py-2 rounded-lg bg-[#8B1E24] hover:bg-[#70161B] text-white text-xs font-semibold">
            Save Allocation
          </button>
        </form>
      )}

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <div className="px-4 py-2.5 border-b border-slate-100 text-xs text-slate-500">
          Showing {Math.min(100, filtered.length)} of {filtered.length} matching allocations
        </div>
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 border-b text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Student</th>
              <th className="px-4 py-3">Route &amp; Bus</th>
              <th className="px-4 py-3">Batch</th>
              <th className="px-4 py-3">Pickup Stop</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {filtered.slice(0, 100).map((a) => (
              <tr key={a.id}>
                <td className="px-4 py-2.5">
                  <div className="font-semibold">{a.student_name}</div>
                  <div className="text-xs text-slate-500 font-mono">{a.roll_number}</div>
                </td>
                <td className="px-4 py-2.5">
                  <div className="font-semibold text-[#8B1E24]">{a.route_code}</div>
                  <div className="text-xs text-slate-500">
                    {a.bus_number || 'Unassigned'} {a.bus_type && `(${a.bus_type})`}
                  </div>
                </td>
                <td className="px-4 py-2.5">
                  <StatusBadge status={a.batch} label={a.batch === 'morning' ? '8:00–12:50' : '1:00–6:00'} />
                </td>
                <td className="px-4 py-2.5 text-xs">{a.pickup_stop?.name || '—'}</td>
                <td className="px-4 py-2.5">
                  <StatusBadge status={a.status} />
                </td>
                <td className="px-4 py-2.5 text-right">
                  <button
                    onClick={() => removeAllocation(a.id)}
                    className="p-1.5 text-red-600 hover:bg-red-50 rounded"
                    title="Remove allocation"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
