import { FormEvent, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { AlertCircle, Eye, EyeOff, Loader2, Lock, Mail } from 'lucide-react'
import { useAuth } from '../context/AuthContext'

export function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPw, setShowPw] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    setError('')
    setLoading(true)
    try {
      const u = await login(email, password)
      navigate(u.role === 'admin' ? '/admin' : u.role === 'driver' ? '/driver' : '/student')
    } catch (err: any) {
      setError(err?.message || 'Login failed.')
    } finally {
      setLoading(false)
    }
  }

  const fillDemo = (eAddr: string, pw: string) => {
    setEmail(eAddr)
    setPassword(pw)
  }

  return (
    <div className="min-h-screen bg-white flex flex-col lg:flex-row p-3 sm:p-4 gap-4">
      {/* Left Hero Panel — matches JECRC MasterSoft ERP split-screen */}
      <div className="hidden lg:flex lg:flex-1 relative rounded-[18px] overflow-hidden bg-[#292929] min-h-[580px]">
        <div
          className="absolute inset-0 bg-cover bg-center"
          style={{
            backgroundImage:
              'radial-gradient(circle at 30% 30%, rgba(222,24,25,0.35), rgba(41,41,41,0.92)), linear-gradient(135deg, #2d355c 0%, #292929 55%, #7a1215 100%)',
          }}
        />
        <div className="absolute inset-0 bg-[#D9261C]/20" />

        {/* Decorative campus transit grid */}
        <div className="relative z-10 flex flex-col justify-between p-10 text-white w-full">
          <div className="flex items-center gap-3">
            <div className="px-3 py-1 rounded bg-[#DE1819] text-white text-xs font-bold tracking-wider uppercase">
              Build Your World
            </div>
            <span className="text-xs text-white/80 font-medium">Jaipur • Vidhani Campus</span>
          </div>

          <div className="max-w-lg space-y-4">
            <h2 className="text-4xl font-bold leading-tight tracking-tight" style={{ fontFamily: 'Georgia, serif' }}>
              JECRC University
              <span className="block text-[#FFC53A] mt-1">Campus Transit &amp; Live GPS</span>
            </h2>
            <p className="text-sm text-white/85 leading-relaxed">
              Real-time smartphone GPS bus tracking, stop-by-stop ETA prediction, and route deviation monitoring across 15 Jaipur corridors for Morning (8:00–12:50) and Evening (1:00–6:00) batches.
            </p>
            <div className="grid grid-cols-3 gap-3 pt-2">
              {[
                ['15 Buses', 'AC & Non-AC Fleet'],
                ['15 Routes', 'Road-Routed Jaipur'],
                ['450+ Students', 'Morning & Evening'],
              ].map(([big, sub]) => (
                <div key={big} className="bg-black/35 backdrop-blur-sm border border-white/15 rounded-lg p-3">
                  <div className="text-lg font-bold text-[#FFC53A]">{big}</div>
                  <div className="text-[11px] text-white/80">{sub}</div>
                </div>
              ))}
            </div>
          </div>

          {/* Bottom-left crimson banner matching MasterSoft ERP */}
          <div className="bg-[#D9261C]/90 backdrop-blur px-5 py-3.5 rounded-lg max-w-md border-l-4 border-[#FFC53A]">
            <div className="text-sm font-bold tracking-wide uppercase">JECRC UNIVERSITY • TRANSIT ERP</div>
            <div className="text-[11px] text-white/90 mt-0.5">
              BTech CSE Sem 7 Sec M • Aman, Nidhi, Priyal
            </div>
          </div>
        </div>
      </div>

      {/* Right Login Panel — clean 430px white column matching ERP */}
      <div className="w-full lg:w-[440px] shrink-0 flex flex-col justify-center px-4 sm:px-10 py-6">
        <div className="text-center mb-6">
          <div className="inline-flex items-center justify-center gap-2.5 mb-3">
            <div className="w-11 h-11 rounded-full bg-[#DE1819] text-white flex items-center justify-center font-extrabold text-base border-2 border-[#FFC53A] shadow-sm">
              JU
            </div>
            <div className="text-left">
              <div className="text-base font-extrabold tracking-tight text-[#DE1819] leading-none" style={{ fontFamily: 'Georgia, serif' }}>
                JECRC UNIVERSITY
              </div>
              <div className="text-[10px] font-bold tracking-widest text-[#292929] uppercase mt-0.5">
                Build Your World • Jaipur
              </div>
            </div>
          </div>
          <p className="text-[12px] font-medium text-[#2d355c] leading-snug">
            Plot No. IS-2036 to IS-2039, Ramchandrapura Industrial Area, Sitapura, Vidhani, Jaipur, Rajasthan 303905
          </p>
        </div>

        <h1 className="text-xl font-bold text-black mb-4">Sign In</h1>

        <form onSubmit={handleSubmit} className="space-y-4">
          {error && (
            <div className="p-3 rounded bg-red-50 border border-[#D9261C]/30 text-[#D9261C] text-xs font-medium flex items-start gap-2">
              <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <div>
            <label className="block text-xs font-semibold text-[#333333] mb-1">University Email</label>
            <div className="relative">
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="aman@jecrc.edu.in"
                className="w-full h-[44px] pl-3 pr-10 text-sm text-black border border-[#CED4DA] rounded focus:outline-none focus:border-[#D9261C]"
              />
              <Mail className="w-4 h-4 text-[#999999] absolute right-3 top-3.5" />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-[#333333] mb-1">Password</label>
            <div className="relative">
              <input
                type={showPw ? 'text' : 'password'}
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter password"
                className="w-full h-[44px] pl-3 pr-10 text-sm text-black border border-[#CED4DA] rounded focus:outline-none focus:border-[#D9261C]"
              />
              <button
                type="button"
                onClick={() => setShowPw((v) => !v)}
                className="absolute right-3 top-3.5 text-[#999999] hover:text-[#D9261C]"
                aria-label="Toggle password visibility"
              >
                {showPw ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
            </div>
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full h-[44px] rounded bg-[#D9261C] hover:bg-[#b81d15] disabled:opacity-60 text-white font-semibold text-sm flex items-center justify-center gap-2 transition-colors"
          >
            {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Lock className="w-4 h-4" />}
            Sign In
          </button>

          <p className="text-center text-xs text-[#333333]">
            New student?{' '}
            <Link to="/register" className="text-[#007bff] font-semibold hover:underline">
              Register Transport Account
            </Link>
          </p>

          <div className="pt-4 border-t border-[#CED4DA]">
            <p className="text-[11px] font-semibold uppercase tracking-wider text-[#2d355c] mb-2">
              Quick Demo Access
            </p>
            <div className="grid grid-cols-3 gap-2">
              <button
                type="button"
                onClick={() => fillDemo('admin@jecrc.edu.in', 'Admin@123')}
                className="px-2 py-2 text-xs font-semibold rounded border border-[#CED4DA] hover:border-[#D9261C] hover:text-[#D9261C] text-[#292929]"
              >
                Admin
              </button>
              <button
                type="button"
                onClick={() => fillDemo('driver1@jecrc.edu.in', 'Driver@123')}
                className="px-2 py-2 text-xs font-semibold rounded border border-[#CED4DA] hover:border-[#D9261C] hover:text-[#D9261C] text-[#292929]"
              >
                Driver
              </button>
              <button
                type="button"
                onClick={() => fillDemo('aman@jecrc.edu.in', 'Student@123')}
                className="px-2 py-2 text-xs font-semibold rounded border border-[#CED4DA] hover:border-[#D9261C] hover:text-[#D9261C] text-[#292929]"
              >
                Student
              </button>
            </div>
          </div>

          <p className="text-[11px] text-center text-[#333333] pt-2">
            Site Compatible: Chrome 70+, Firefox 65+, Edge 89+ • Mobile &amp; Desktop
          </p>
        </form>
      </div>
    </div>
  )
}
