import { FormEvent, useEffect, useState } from 'react'
import { Bell, CheckCheck, Megaphone, Send } from 'lucide-react'
import { apiRequest } from '../lib/api'
import { getSocket } from '../lib/socket'
import { formatDateTime } from '../lib/format'
import { useAuth } from '../context/AuthContext'
import { StatusBadge } from '../components/StatusBadge'
import type { AppNotification, RouteItem } from '../types'

export function NotificationsPage() {
  const { user } = useAuth()
  const [items, setItems] = useState<AppNotification[]>([])
  const [routes, setRoutes] = useState<RouteItem[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  // Admin announcement form
  const [title, setTitle] = useState('')
  const [message, setMessage] = useState('')
  const [severity, setSeverity] = useState<'info' | 'warning' | 'critical'>('info')
  const [routeId, setRouteId] = useState('')
  const [sending, setSending] = useState(false)

  const load = async () => {
    try {
      const res = await apiRequest<{ notifications: AppNotification[] }>('/api/notifications')
      setItems(res.notifications)
      if (user?.role === 'admin') {
        const rRes = await apiRequest<{ routes: RouteItem[] }>('/api/routes')
        setRoutes(rRes.routes)
      }
    } catch (err: any) {
      setError(err.message || 'Failed to load notifications.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
    const sock = getSocket()
    const onNew = (n: AppNotification) => {
      setItems((prev) => (prev.some((x) => x.id === n.id) ? prev : [n, ...prev]))
    }
    sock?.on('notification:new', onNew)
    return () => {
      sock?.off('notification:new', onNew)
    }
  }, [])

  const markRead = async (id: number) => {
    await apiRequest(`/api/notifications/${id}/read`, { method: 'PATCH' })
    setItems((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)))
  }

  const markAllRead = async () => {
    await apiRequest('/api/notifications/read-all', { method: 'POST' })
    setItems((prev) => prev.map((n) => ({ ...n, is_read: true })))
  }

  const sendAnnouncement = async (e: FormEvent) => {
    e.preventDefault()
    setSending(true)
    setError('')
    try {
      const res = await apiRequest<{ notification: AppNotification }>('/api/notifications', {
        method: 'POST',
        body: JSON.stringify({
          title,
          message,
          severity,
          category: 'announcement',
          route_id: routeId ? Number(routeId) : null,
        }),
      })
      setItems((prev) => (prev.some((x) => x.id === res.notification.id) ? prev : [res.notification, ...prev]))
      setTitle('')
      setMessage('')
      setRouteId('')
    } catch (err: any) {
      setError(err.message || 'Failed to send announcement.')
    } finally {
      setSending(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900 flex items-center gap-2">
            <Bell className="w-5 h-5 text-blue-600" />
            Transport Notifications &amp; Alerts
          </h2>
          <p className="text-sm text-slate-500">Live delay, breakdown, route deviation, and campus transport announcements.</p>
        </div>
        <button
          onClick={markAllRead}
          className="px-3 py-2 text-xs font-semibold rounded-lg border border-slate-300 bg-white hover:bg-slate-100 text-slate-700 flex items-center gap-1.5"
        >
          <CheckCheck className="w-4 h-4" />
          Mark All Read
        </button>
      </div>

      {user?.role === 'admin' && (
        <form onSubmit={sendAnnouncement} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
          <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
            <Megaphone className="w-4 h-4 text-blue-600" />
            Broadcast Transport Announcement
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <input
              required
              placeholder="Announcement Title"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="px-3 py-2 text-sm border border-slate-300 rounded-lg"
            />
            <select
              value={routeId}
              onChange={(e) => setRouteId(e.target.value)}
              className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
            >
              <option value="">All Routes (Campus-wide)</option>
              {routes.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.route_code} - {r.name}
                </option>
              ))}
            </select>
            <select
              value={severity}
              onChange={(e) => setSeverity(e.target.value as any)}
              className="px-3 py-2 text-sm border border-slate-300 rounded-lg bg-white"
            >
              <option value="info">Info</option>
              <option value="warning">Warning</option>
              <option value="critical">Critical</option>
            </select>
          </div>
          <textarea
            required
            rows={2}
            placeholder="Write message for students and drivers..."
            value={message}
            onChange={(e) => setMessage(e.target.value)}
            className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
          />
          <button
            type="submit"
            disabled={sending}
            className="px-4 py-2 rounded-lg bg-blue-700 hover:bg-blue-800 text-white text-sm font-semibold flex items-center gap-2"
          >
            <Send className="w-4 h-4" />
            {sending ? 'Sending...' : 'Send Announcement'}
          </button>
        </form>
      )}

      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-sm text-red-700">{error}</div>}

      {loading ? (
        <div className="p-8 text-center text-sm text-slate-500">Loading notifications...</div>
      ) : items.length === 0 ? (
        <div className="p-10 text-center bg-white rounded-xl border border-slate-200 text-sm text-slate-500">
          No notifications yet.
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((n) => (
            <div
              key={n.id}
              className={`p-4 rounded-xl border transition-colors ${
                n.is_read ? 'bg-white border-slate-200' : 'bg-blue-50/60 border-blue-200'
              }`}
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <StatusBadge status={n.severity} />
                    <span className="text-xs font-medium uppercase text-slate-500">{n.category}</span>
                    {n.route_code && (
                      <span className="text-xs font-semibold text-blue-700 bg-blue-100 px-2 py-0.5 rounded">
                        {n.route_code}
                      </span>
                    )}
                    <span className="text-xs text-slate-400">{formatDateTime(n.created_at)}</span>
                  </div>
                  <h4 className="font-bold text-slate-900 text-sm">{n.title}</h4>
                  <p className="text-sm text-slate-600">{n.message}</p>
                </div>
                {!n.is_read && (
                  <button
                    onClick={() => markRead(n.id)}
                    className="text-xs font-semibold text-blue-700 hover:underline shrink-0"
                  >
                    Mark read
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
