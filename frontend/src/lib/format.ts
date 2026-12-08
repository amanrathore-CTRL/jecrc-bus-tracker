export function formatAgeSeconds(sec: number | null | undefined): string {
  if (sec === null || sec === undefined) return 'No GPS yet'
  if (sec < 5) return 'Just now'
  if (sec < 60) return `${sec}s ago`
  const mins = Math.floor(sec / 60)
  if (mins < 60) return `${mins}m ${sec % 60}s ago`
  return `${Math.floor(mins / 60)}h ${mins % 60}m ago`
}

export function formatDistanceMeters(m: number | null | undefined): string {
  if (m === null || m === undefined) return '—'
  if (m < 1000) return `${Math.round(m)} m`
  return `${(m / 1000).toFixed(2)} km`
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString('en-IN', {
    day: '2-digit',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
  })
}

export function formatTimeOnly(iso: string | null | undefined): string {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return '—'
  return d.toLocaleTimeString('en-IN', {
    hour: '2-digit',
    minute: '2-digit',
  })
}
