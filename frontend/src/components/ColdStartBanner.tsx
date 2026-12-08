import { useEffect, useState } from 'react'
import { Loader2 } from 'lucide-react'
import { subscribeColdStart } from '../lib/api'

export function ColdStartBanner() {
  const [waking, setWaking] = useState(false)

  useEffect(() => {
    return subscribeColdStart(setWaking)
  }, [])

  if (!waking) return null

  return (
    <div className="fixed bottom-4 right-4 z-50 max-w-sm bg-slate-900 text-white px-4 py-3 rounded-xl shadow-xl border border-slate-700 flex items-center gap-3">
      <Loader2 className="w-5 h-5 animate-spin text-amber-400 shrink-0" />
      <div className="text-xs leading-relaxed">
        <p className="font-semibold text-amber-300">Waking up free-tier backend...</p>
        <p className="text-slate-300">Free cloud instances sleep after 15 min idle. Cold start takes ~30–60 seconds.</p>
      </div>
    </div>
  )
}
