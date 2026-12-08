import { FormEvent, useEffect, useState } from 'react'
import { Bus as BusIcon, Plus, Search, Trash2, Users } from 'lucide-react'
import { apiRequest } from '../lib/api'
import { StatusBadge } from '../components/StatusBadge'
import type { Bus, DriverProfile, StudentProfile } from '../types'

export function FleetManagementPage() {
  const [buses, setBuses] = useState<Bus[]>([])
  const [drivers, setDrivers] = useState<DriverProfile[]>([])
  const [students, setStudents] = useState<StudentProfile[]>([])
  const [tab, setTab] = useState<'buses' | 'drivers' | 'students'>('buses')
  const [showAdd, setShowAdd] = useState(false)
  const [search, setSearch] = useState('')
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')

  const [busForm, setBusForm] = useState({
    bus_number: '',
    registration_number: '',
    capacity: 45,
    model: 'Tata Starbus Ultra 45S',
    bus_type: 'AC' as 'AC' | 'Non-AC',
    assigned_driver_id: '',
  })

  const [driverForm, setDriverForm] = useState({
    full_name: '',
    email: '',
    phone: '',
    password: 'Driver@123',
    license_number: '',
    badge_id: '',
  })

  const load = async () => {
    try {
      const [bRes, dRes, sRes] = await Promise.all([
        apiRequest<{ buses: Bus[] }>('/api/buses'),
        apiRequest<{ drivers: DriverProfile[] }>('/api/drivers'),
        apiRequest<{ students: StudentProfile[] }>('/api/students'),
      ])
      setBuses(bRes.buses || [])
      setDrivers(dRes.drivers || [])
      setStudents(sRes.students || [])
    } catch (err: any) {
      setError(err.message || 'Failed to load fleet data.')
    }
  }

  useEffect(() => {
    load()
  }, [])

  const addBus = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    setMsg('')
    try {
      await apiRequest('/api/buses', {
        method: 'POST',
        body: JSON.stringify({
          ...busForm,
          capacity: Number(busForm.capacity),
          assigned_driver_id: busForm.assigned_driver_id ? Number(busForm.assigned_driver_id) : null,
        }),
      })
      setBusForm({ bus_number: '', registration_number: '', capacity: 45, model: 'Tata Starbus Ultra 45S', bus_type: 'AC', assigned_driver_id: '' })
      setShowAdd(false)
      setMsg('Bus added to fleet.')
      await load()
    } catch (err: any) {
      setError(err.message)
    }
  }

  const toggleBusType = async (bus: Bus) => {
    const nextType = bus.bus_type === 'AC' ? 'Non-AC' : 'AC'
    await apiRequest(`/api/buses/${bus.id}`, {
      method: 'PUT',
      body: JSON.stringify({ bus_type: nextType }),
    })
    await load()
  }

  const reassignDriver = async (busId: number, driverId: string) => {
    try {
      await apiRequest(`/api/buses/${busId}`, {
        method: 'PUT',
        body: JSON.stringify({ assigned_driver_id: driverId ? Number(driverId) : null }),
      })
      await load()
    } catch (err: any) {
      setError(err.message)
    }
  }

  const deleteBus = async (busId: number) => {
    await apiRequest(`/api/buses/${busId}`, { method: 'DELETE' })
    await load()
  }

  const addDriver = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    setMsg('')
    try {
      await apiRequest('/api/drivers', {
        method: 'POST',
        body: JSON.stringify(driverForm),
      })
      setDriverForm({ full_name: '', email: '', phone: '', password: 'Driver@123', license_number: '', badge_id: '' })
      setShowAdd(false)
      setMsg('Driver account created.')
      await load()
    } catch (err: any) {
      setError(err.message)
    }
  }

  const deleteDriver = async (driverId: number) => {
    await apiRequest(`/api/drivers/${driverId}`, { method: 'DELETE' })
    await load()
  }

  const q = search.trim().toLowerCase()
  const filteredBuses = buses.filter(
    (b) => !q || b.bus_number.toLowerCase().includes(q) || b.bus_type.toLowerCase().includes(q) || (b.assigned_driver_name || '').toLowerCase().includes(q)
  )
  const filteredDrivers = drivers.filter(
    (d) => !q || (d.full_name || '').toLowerCase().includes(q) || d.badge_id.toLowerCase().includes(q)
  )
  const filteredStudents = students
    .filter(
      (s) =>
        !q ||
        (s.full_name || '').toLowerCase().includes(q) ||
        s.roll_number.toLowerCase().includes(q) ||
        (s.allocation?.route_code || '').toLowerCase().includes(q)
    )
    .slice(0, 100)

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900 flex items-center gap-2">
            <BusIcon className="w-5 h-5 text-[#8B1E24]" />
            Fleet &amp; Directory
          </h2>
          <p className="text-sm text-slate-500">
            {buses.length} Buses ({buses.filter((b) => b.bus_type === 'AC').length} AC / {buses.filter((b) => b.bus_type === 'Non-AC').length} Non-AC) • {drivers.length} Drivers • {students.length} Students
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex rounded-lg border border-slate-200 bg-white p-1">
            {(['buses', 'drivers', 'students'] as const).map((t) => (
              <button
                key={t}
                onClick={() => { setTab(t); setShowAdd(false) }}
                className={`px-3 py-1.5 rounded-md text-xs font-semibold capitalize ${
                  tab === t ? 'bg-[#8B1E24] text-white' : 'text-slate-600 hover:bg-slate-100'
                }`}
              >
                {t}
              </button>
            ))}
          </div>

          {tab !== 'students' && (
            <button
              onClick={() => setShowAdd((v) => !v)}
              className="px-3.5 py-2 rounded-lg bg-[#8B1E24] hover:bg-[#70161B] text-white text-xs font-semibold flex items-center gap-1.5"
            >
              <Plus className="w-4 h-4" />
              {showAdd ? 'Close Form' : `Add ${tab === 'buses' ? 'Bus' : 'Driver'}`}
            </button>
          )}
        </div>
      </div>

      {/* Search bar */}
      <div className="relative max-w-sm">
        <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
        <input
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder={`Search ${tab}...`}
          className="w-full pl-9 pr-3 py-2 text-sm bg-white border border-slate-200 rounded-lg"
        />
      </div>

      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-sm text-red-700">{error}</div>}
      {msg && <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg text-sm text-emerald-800">{msg}</div>}

      {tab === 'buses' && (
        <div className="space-y-4">
          {showAdd && (
            <form onSubmit={addBus} className="bg-white rounded-xl border border-rose-200 p-5 shadow-sm space-y-3">
              <h3 className="text-sm font-bold text-slate-900">Add New Bus</h3>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
                <input
                  required
                  placeholder="Bus # (RJ14-JC-16)"
                  value={busForm.bus_number}
                  onChange={(e) => setBusForm({ ...busForm, bus_number: e.target.value })}
                  className="px-3 py-2 text-sm border border-slate-300 rounded-lg"
                />
                <input
                  required
                  placeholder="Reg # (RJ14-PB-4516)"
                  value={busForm.registration_number}
                  onChange={(e) => setBusForm({ ...busForm, registration_number: e.target.value })}
                  className="px-3 py-2 text-sm border border-slate-300 rounded-lg"
                />
                <select
                  value={busForm.bus_type}
                  onChange={(e) => setBusForm({ ...busForm, bus_type: e.target.value as 'AC' | 'Non-AC' })}
                  className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
                >
                  <option value="AC">AC Bus</option>
                  <option value="Non-AC">Non-AC Bus</option>
                </select>
                <input
                  type="number"
                  min={10}
                  max={100}
                  value={busForm.capacity}
                  onChange={(e) => setBusForm({ ...busForm, capacity: Number(e.target.value) })}
                  className="px-3 py-2 text-sm border border-slate-300 rounded-lg"
                />
                <select
                  value={busForm.assigned_driver_id}
                  onChange={(e) => setBusForm({ ...busForm, assigned_driver_id: e.target.value })}
                  className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
                >
                  <option value="">Assign Driver</option>
                  {drivers.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.full_name} ({d.badge_id})
                    </option>
                  ))}
                </select>
              </div>
              <button className="px-4 py-2 rounded-lg bg-[#8B1E24] hover:bg-[#70161B] text-white text-xs font-semibold">
                Save Bus
              </button>
            </form>
          )}

          <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 border-b text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Bus</th>
                  <th className="px-4 py-3">Type</th>
                  <th className="px-4 py-3">Registration</th>
                  <th className="px-4 py-3">Model / Seats</th>
                  <th className="px-4 py-3">Assigned Driver</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredBuses.map((b) => (
                  <tr key={b.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-2.5 font-bold text-slate-900">{b.bus_number}</td>
                    <td className="px-4 py-2.5">
                      <button onClick={() => toggleBusType(b)} title="Click to toggle AC / Non-AC">
                        <StatusBadge status={b.bus_type} label={b.bus_type} />
                      </button>
                    </td>
                    <td className="px-4 py-2.5 font-mono text-xs">{b.registration_number}</td>
                    <td className="px-4 py-2.5 text-xs">
                      {b.model} ({b.capacity})
                    </td>
                    <td className="px-4 py-2.5">
                      <select
                        value={b.assigned_driver_id || ''}
                        onChange={(e) => reassignDriver(b.id, e.target.value)}
                        className="px-2 py-1 text-xs border border-slate-300 rounded bg-white"
                      >
                        <option value="">Unassigned</option>
                        {drivers.map((d) => (
                          <option key={d.id} value={d.id}>
                            {d.full_name}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <button
                        onClick={() => deleteBus(b.id)}
                        className="p-1.5 text-red-600 hover:bg-red-50 rounded"
                        title="Delete Bus"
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
      )}

      {tab === 'drivers' && (
        <div className="space-y-4">
          {showAdd && (
            <form onSubmit={addDriver} className="bg-white rounded-xl border border-rose-200 p-5 shadow-sm space-y-3">
              <h3 className="text-sm font-bold text-slate-900">Register New Driver</h3>
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
                <input
                  required
                  placeholder="Full Name"
                  value={driverForm.full_name}
                  onChange={(e) => setDriverForm({ ...driverForm, full_name: e.target.value })}
                  className="px-3 py-2 text-sm border border-slate-300 rounded-lg"
                />
                <input
                  required
                  type="email"
                  placeholder="Email (driver21@jecrc.edu.in)"
                  value={driverForm.email}
                  onChange={(e) => setDriverForm({ ...driverForm, email: e.target.value })}
                  className="px-3 py-2 text-sm border border-slate-300 rounded-lg"
                />
                <input
                  placeholder="Phone"
                  value={driverForm.phone}
                  onChange={(e) => setDriverForm({ ...driverForm, phone: e.target.value })}
                  className="px-3 py-2 text-sm border border-slate-300 rounded-lg"
                />
                <input
                  required
                  placeholder="License # (RJ14-2021-112233)"
                  value={driverForm.license_number}
                  onChange={(e) => setDriverForm({ ...driverForm, license_number: e.target.value })}
                  className="px-3 py-2 text-sm border border-slate-300 rounded-lg"
                />
                <input
                  required
                  placeholder="Badge ID (DRV-21)"
                  value={driverForm.badge_id}
                  onChange={(e) => setDriverForm({ ...driverForm, badge_id: e.target.value })}
                  className="px-3 py-2 text-sm border border-slate-300 rounded-lg"
                />
                <input
                  required
                  type="password"
                  placeholder="Initial Password"
                  value={driverForm.password}
                  onChange={(e) => setDriverForm({ ...driverForm, password: e.target.value })}
                  className="px-3 py-2 text-sm border border-slate-300 rounded-lg"
                />
              </div>
              <button className="px-4 py-2 rounded-lg bg-[#8B1E24] hover:bg-[#70161B] text-white text-xs font-semibold">
                Create Driver Account
              </button>
            </form>
          )}

          <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 border-b text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Driver</th>
                  <th className="px-4 py-3">Badge / License</th>
                  <th className="px-4 py-3">Phone</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredDrivers.map((d) => (
                  <tr key={d.id}>
                    <td className="px-4 py-2.5">
                      <div className="font-semibold text-slate-900">{d.full_name}</div>
                      <div className="text-xs text-slate-500">{d.email}</div>
                    </td>
                    <td className="px-4 py-2.5 text-xs">
                      <span className="font-bold">{d.badge_id}</span> • {d.license_number}
                    </td>
                    <td className="px-4 py-2.5 text-xs">{d.phone || '—'}</td>
                    <td className="px-4 py-2.5">
                      <StatusBadge status={d.status} />
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <button
                        onClick={() => deleteDriver(d.id)}
                        className="p-1.5 text-red-600 hover:bg-red-50 rounded"
                        title="Delete Driver"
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
      )}

      {tab === 'students' && (
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
          <div className="p-4 border-b border-slate-100 flex items-center justify-between text-xs text-slate-600">
            <span className="font-bold text-sm text-slate-800 flex items-center gap-2">
              <Users className="w-4 h-4 text-[#8B1E24]" /> Registered Students ({students.length})
            </span>
            <span>Showing {filteredStudents.length} matching records</span>
          </div>
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 border-b text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Student</th>
                <th className="px-4 py-3">Roll #</th>
                <th className="px-4 py-3">Dept / Sem</th>
                <th className="px-4 py-3">Route &amp; Bus</th>
                <th className="px-4 py-3">Batch</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filteredStudents.map((s) => (
                <tr key={s.id}>
                  <td className="px-4 py-2.5">
                    <div className="font-semibold">{s.full_name}</div>
                    <div className="text-xs text-slate-500">{s.email}</div>
                  </td>
                  <td className="px-4 py-2.5 font-mono text-xs font-semibold">{s.roll_number}</td>
                  <td className="px-4 py-2.5 text-xs">
                    {s.department} • Sem {s.semester}
                  </td>
                  <td className="px-4 py-2.5 text-xs">
                    {s.allocation ? (
                      <span className="font-semibold text-[#8B1E24]">
                        {s.allocation.route_code} • {s.allocation.bus_number} ({s.allocation.pickup_stop?.name})
                      </span>
                    ) : (
                      <span className="text-slate-400">Not allocated</span>
                    )}
                  </td>
                  <td className="px-4 py-2.5">
                    {s.allocation?.batch && (
                      <StatusBadge
                        status={s.allocation.batch}
                        label={s.allocation.batch === 'morning' ? '8:00–12:50' : '1:00–6:00'}
                      />
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
