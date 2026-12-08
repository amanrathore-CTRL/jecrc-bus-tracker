import { useEffect, useState } from 'react'
import { History } from 'lucide-react'
import { apiRequest } from '../lib/api'
import { formatDateTime } from '../lib/format'
import { StatusBadge } from '../components/StatusBadge'
import type { Trip } from '../types'

export function TripHistoryPage() {
  const [trips, setTrips] = useState<Trip[]>([])
  const [filter, setFilter] = useState('')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    setLoading(true)
    const query = filter ? `?status=${encodeURIComponent(filter)}` : ''
    apiRequest<{ trips: Trip[] }>(`/api/trips${query}`)
      .then((res) => setTrips(res.trips || []))
      .finally(() => setLoading(false))
  }, [filter])

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900 flex items-center gap-2">
            <History className="w-5 h-5 text-blue-600" />
            Trip History
          </h2>
          <p className="text-sm text-slate-500">Completed, active, and scheduled trips visible to your role.</p>
        </div>
        <select
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
        >
          <option value="">All Statuses</option>
          <option value="active">Active Now</option>
          <option value="completed">Completed</option>
          <option value="delayed">Delayed</option>
          <option value="breakdown">Breakdown</option>
          <option value="scheduled">Scheduled</option>
        </select>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">Loading trip records...</div>
        ) : trips.length === 0 ? (
          <div className="p-8 text-center text-sm text-slate-500">No trip records match the current filter.</div>
        ) : (
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 border-b border-slate-200 text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Trip</th>
                <th className="px-4 py-3">Route</th>
                <th className="px-4 py-3">Bus &amp; Driver</th>
                <th className="px-4 py-3">Mode</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Started</th>
                <th className="px-4 py-3">Ended</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {trips.map((t) => (
                <tr key={t.id} className="hover:bg-slate-50">
                  <td className="px-4 py-3 font-semibold text-slate-900">#{t.id}</td>
                  <td className="px-4 py-3">
                    <div className="font-semibold text-slate-900">{t.route_code}</div>
                    <div className="text-xs text-slate-500">{t.route_name}</div>
                  </td>
                  <td className="px-4 py-3">
                    <div className="font-medium">{t.bus_number}</div>
                    <div className="text-xs text-slate-500">{t.driver_name}</div>
                  </td>
                  <td className="px-4 py-3">
                    <StatusBadge status={t.tracking_mode} label={t.is_demo ? 'DEMO MODE' : 'REAL GPS'} />
                  </td>
                  <td className="px-4 py-3">
                    <div className="flex flex-wrap gap-1">
                      <StatusBadge status={t.status} />
                      {t.is_deviated && <StatusBadge status="critical" label="DEVIATED" />}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-600">{formatDateTime(t.started_at)}</td>
                  <td className="px-4 py-3 text-xs text-slate-600">{formatDateTime(t.ended_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}
