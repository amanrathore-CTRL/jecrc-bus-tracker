import { FormEvent, useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { AlertCircle, Loader2, UserPlus } from 'lucide-react'
import { apiRequest } from '../lib/api'
import { useAuth } from '../context/AuthContext'
import type { RouteItem } from '../types'

export function RegisterPage() {
  const { registerStudent } = useAuth()
  const navigate = useNavigate()
  const [routes, setRoutes] = useState<RouteItem[]>([])
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    password: '',
    roll_number: '',
    department: 'CSE',
    semester: 7,
    phone: '',
    emergency_contact: '',
    route_id: '',
    pickup_stop_id: '',
  })
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    apiRequest<{ routes: RouteItem[] }>('/api/routes/public', { skipAuth: true })
      .then((res) => setRoutes(res.routes || []))
      .catch(() => {})
  }, [])

  const selectedRoute = routes.find((r) => String(r.id) === form.route_id)

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      await registerStudent({
        ...form,
        semester: Number(form.semester),
        route_id: form.route_id ? Number(form.route_id) : undefined,
        pickup_stop_id: form.pickup_stop_id ? Number(form.pickup_stop_id) : undefined,
      })
      navigate('/student')
    } catch (err: any) {
      setError(err?.message || 'Registration failed.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-[#FAFAFA] flex items-center justify-center p-4">
      <div className="w-full max-w-lg bg-white rounded-lg shadow-lg border border-[#CED4DA] overflow-hidden">
        <div className="bg-[#DE1819] px-6 py-5 text-white flex items-center gap-3 border-b-4 border-[#FFC53A]">
          <UserPlus className="w-6 h-6 text-[#FFC53A]" />
          <div>
            <h1 className="text-lg font-bold">Student Transport Registration</h1>
            <p className="text-xs text-white/90">JECRC University • Sitapura, Vidhani, Jaipur</p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          {error && (
            <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-700 text-sm flex items-start gap-2">
              <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Full Name</label>
              <input
                required
                value={form.full_name}
                onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
                placeholder="Aman Rathore"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Roll Number</label>
              <input
                required
                value={form.roll_number}
                onChange={(e) => setForm({ ...form, roll_number: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
                placeholder="23BCON1887"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">University Email</label>
              <input
                type="email"
                required
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
                placeholder="student@jecrc.edu.in"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Password (min 6 chars)</label>
              <input
                type="password"
                required
                minLength={6}
                value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Department</label>
              <input
                value={form.department}
                onChange={(e) => setForm({ ...form, department: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Semester</label>
              <input
                type="number"
                min={1}
                max={10}
                value={form.semester}
                onChange={(e) => setForm({ ...form, semester: Number(e.target.value) })}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
              />
            </div>
            <div className="col-span-2 sm:col-span-1">
              <label className="block text-xs font-semibold text-slate-700 mb-1">Phone</label>
              <input
                value={form.phone}
                onChange={(e) => setForm({ ...form, phone: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
                placeholder="+91-98..."
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Preferred Route (Optional)</label>
              <select
                value={form.route_id}
                onChange={(e) => setForm({ ...form, route_id: e.target.value, pickup_stop_id: '' })}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
              >
                <option value="">Select later via Admin</option>
                {routes.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.route_code} - {r.origin_name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Pickup Stop</label>
              <select
                disabled={!selectedRoute}
                value={form.pickup_stop_id}
                onChange={(e) => setForm({ ...form, pickup_stop_id: e.target.value })}
                className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white disabled:bg-slate-100"
              >
                <option value="">Select stop</option>
                {(selectedRoute?.stops || []).map((s) => (
                  <option key={s.id} value={s.id}>
                    #{s.stop_order} {s.name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 rounded-lg bg-[#8B1E24] hover:bg-[#70161B] disabled:opacity-60 text-white font-semibold text-sm flex items-center justify-center gap-2"
          >
            {loading && <Loader2 className="w-4 h-4 animate-spin" />}
            Create Student Account
          </button>

          <p className="text-center text-xs text-slate-600">
            Already registered?{' '}
            <Link to="/login" className="text-[#8B1E24] font-semibold hover:underline">
              Back to Sign In
            </Link>
          </p>
        </form>
      </div>
    </div>
  )
}
