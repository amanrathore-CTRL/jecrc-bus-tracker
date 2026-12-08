import { useEffect, useState } from 'react'
import { BarChart3, Download } from 'lucide-react'
import { apiRequest, getApiBaseUrl, getStoredToken } from '../lib/api'
import { formatDateTime } from '../lib/format'
import type { DeviationEvent } from '../types'

interface ReportsResponse {
  summary: Record<string, number>
  route_stats: {
    route_id: number
    route_code: string
    route_name: string
    distance_km: number
    stop_count: number
    allocated_students: number
    total_trips: number
    deviation_count: number
  }[]
  recent_deviations: DeviationEvent[]
}

export function ReportsPage() {
  const [data, setData] = useState<ReportsResponse | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    apiRequest<ReportsResponse>('/api/reports/overview')
      .then(setData)
      .finally(() => setLoading(false))
  }, [])

  const downloadCsv = async () => {
    const token = getStoredToken()
    const res = await fetch(`${getApiBaseUrl()}/api/reports/trips.csv`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
    const blob = await res.blob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'jecrc_trips_report.csv'
    a.click()
    URL.revokeObjectURL(url)
  }

  if (loading) return <div className="p-8 text-center text-sm text-slate-500">Loading analytics...</div>
  if (!data) return null

  const { summary, route_stats, recent_deviations } = data

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900 flex items-center gap-2">
            <BarChart3 className="w-5 h-5 text-blue-600" />
            Transport Reports &amp; Analytics
          </h2>
          <p className="text-sm text-slate-500">Real-time database aggregations across trips, GPS telemetry, and deviations.</p>
        </div>
        <button
          onClick={downloadCsv}
          className="px-4 py-2 rounded-lg bg-blue-700 hover:bg-blue-800 text-white text-xs font-semibold flex items-center gap-2"
        >
          <Download className="w-4 h-4" /> Export Trips CSV
        </button>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {[
          ['Total Trips Logged', summary.total_trips],
          ['Completed Trips', summary.completed_trips],
          ['GPS Telemetry Points', summary.total_gps_points],
          ['Avg Recorded Speed', `${summary.average_speed_kmh} km/h`],
          ['Route Deviations', summary.total_deviations],
          ['Delay Reports', summary.delay_events],
          ['Breakdown Reports', summary.breakdown_events],
          ['Allocated Students', summary.allocated_students],
        ].map(([label, val]) => (
          <div key={String(label)} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
            <p className="text-xs text-slate-500">{label}</p>
            <p className="text-2xl font-bold text-slate-900 mt-1">{val}</p>
          </div>
        ))}
      </div>

      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm overflow-x-auto">
        <h3 className="text-sm font-bold text-slate-900 mb-3">Route Utilization &amp; Reliability</h3>
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 border-b text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-2.5">Route</th>
              <th className="px-4 py-2.5">Distance</th>
              <th className="px-4 py-2.5">Stops</th>
              <th className="px-4 py-2.5">Students</th>
              <th className="px-4 py-2.5">Trips</th>
              <th className="px-4 py-2.5">Deviations</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {route_stats.map((r) => (
              <tr key={r.route_id}>
                <td className="px-4 py-2.5">
                  <span className="font-bold text-blue-700">{r.route_code}</span> — {r.route_name}
                </td>
                <td className="px-4 py-2.5">{r.distance_km} km</td>
                <td className="px-4 py-2.5">{r.stop_count}</td>
                <td className="px-4 py-2.5 font-semibold">{r.allocated_students}</td>
                <td className="px-4 py-2.5">{r.total_trips}</td>
                <td className="px-4 py-2.5">{r.deviation_count}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <h3 className="text-sm font-bold text-slate-900 mb-3">Recent Route Deviation Events</h3>
        {recent_deviations.length === 0 ? (
          <p className="text-sm text-slate-500">No route deviation events recorded yet.</p>
        ) : (
          <div className="space-y-2 text-xs">
            {recent_deviations.map((d) => (
              <div key={d.id} className="p-3 rounded-lg bg-slate-50 border border-slate-200 flex flex-wrap justify-between gap-2">
                <div>
                  <strong>Trip #{d.trip_id}</strong> • Offset{' '}
                  <span className="text-red-600 font-bold">{d.distance_from_route_m}m</span> (threshold {d.threshold_m}m)
                </div>
                <div className="text-slate-500">
                  Logged {formatDateTime(d.created_at)} •{' '}
                  {d.resolved_at ? `Resolved ${formatDateTime(d.resolved_at)}` : 'Ongoing'}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}
