const STATUS_STYLES: Record<string, string> = {
  in_progress: 'bg-emerald-100 text-emerald-800 border-emerald-200',
  active: 'bg-emerald-100 text-emerald-800 border-emerald-200',
  available: 'bg-emerald-100 text-emerald-800 border-emerald-200',
  on_trip: 'bg-blue-100 text-blue-800 border-blue-200',
  scheduled: 'bg-slate-100 text-slate-700 border-slate-200',
  paused: 'bg-amber-100 text-amber-800 border-amber-200',
  pending: 'bg-amber-100 text-amber-800 border-amber-200',
  delayed: 'bg-orange-100 text-orange-800 border-orange-200',
  breakdown: 'bg-red-100 text-red-800 border-red-200',
  critical: 'bg-red-100 text-red-800 border-red-200',
  warning: 'bg-amber-100 text-amber-800 border-amber-200',
  completed: 'bg-indigo-100 text-indigo-800 border-indigo-200',
  cancelled: 'bg-slate-100 text-slate-500 border-slate-200',
  demo_mode: 'bg-purple-100 text-purple-800 border-purple-200',
  real_gps: 'bg-sky-100 text-sky-800 border-sky-200',
  AC: 'bg-sky-100 text-sky-800 border-sky-200',
  'Non-AC': 'bg-stone-100 text-stone-700 border-stone-300',
  morning: 'bg-amber-100 text-amber-900 border-amber-300',
  evening: 'bg-indigo-100 text-indigo-800 border-indigo-200',
}

export function StatusBadge({ status, label }: { status: string; label?: string }) {
  const cls = STATUS_STYLES[status] || 'bg-slate-100 text-slate-700 border-slate-200'
  const text = label || status.replace(/_/g, ' ').toUpperCase()
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${cls}`}>
      {text}
    </span>
  )
}
