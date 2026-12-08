import { FormEvent, useEffect, useState } from 'react'
import { Save, Settings } from 'lucide-react'
import { apiRequest } from '../lib/api'

interface SettingItem {
  key: string
  value: string
  description?: string
}

export function SettingsPage() {
  const [items, setItems] = useState<SettingItem[]>([])
  const [values, setValues] = useState<Record<string, string>>({})
  const [msg, setMsg] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    apiRequest<{ items: SettingItem[]; settings: Record<string, string> }>('/api/settings')
      .then((res) => {
        setItems(res.items || [])
        setValues(res.settings || {})
      })
      .catch((e) => setError(e.message))
  }, [])

  const handleSave = async (e: FormEvent) => {
    e.preventDefault()
    setMsg('')
    setError('')
    try {
      await apiRequest('/api/settings', {
        method: 'PUT',
        body: JSON.stringify({ settings: values }),
      })
      setMsg('System configuration saved persistently to database.')
    } catch (err: any) {
      setError(err.message)
    }
  }

  return (
    <div className="space-y-6 max-w-3xl">
      <div>
        <h2 className="text-xl font-bold text-slate-900 flex items-center gap-2">
          <Settings className="w-5 h-5 text-blue-600" />
          System Settings &amp; Algorithm Thresholds
        </h2>
        <p className="text-sm text-slate-500">Configure ETA fallback speeds, deviation corridor thresholds, GPS timeout, and map tiles.</p>
      </div>

      {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-sm text-red-700">{error}</div>}
      {msg && <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-lg text-sm text-emerald-800">{msg}</div>}

      <form onSubmit={handleSave} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-4">
        {items.map((item) => (
          <div key={item.key} className="space-y-1">
            <label className="block text-xs font-bold uppercase tracking-wider text-slate-700">
              {item.key.replace(/_/g, ' ')}
            </label>
            {item.description && <p className="text-xs text-slate-500">{item.description}</p>}
            <input
              value={values[item.key] ?? ''}
              onChange={(e) => setValues({ ...values, [item.key]: e.target.value })}
              className="w-full px-3 py-2 text-sm border border-slate-300 rounded-lg"
            />
          </div>
        ))}
        <button className="px-5 py-2.5 rounded-lg bg-blue-700 hover:bg-blue-800 text-white text-sm font-semibold flex items-center gap-2">
          <Save className="w-4 h-4" /> Save Configuration
        </button>
      </form>
    </div>
  )
}
