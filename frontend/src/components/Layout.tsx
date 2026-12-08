import React, { useState } from 'react'
import { NavLink, useNavigate } from 'react-router-dom'
import {
  BarChart3,
  Bell,
  Bus as BusIcon,
  CalendarClock,
  Compass,
  History,
  LayoutDashboard,
  LogOut,
  MapPin,
  Menu,
  PlayCircle,
  Route as RouteIcon,
  Settings,
  Users,
  X,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'

interface NavItem {
  to: string
  label: string
  icon: React.ComponentType<{ className?: string }>
}

const ROLE_NAV: Record<string, NavItem[]> = {
  admin: [
    { to: '/admin', label: 'Live Command', icon: LayoutDashboard },
    { to: '/admin/fleet', label: 'Buses & Drivers', icon: BusIcon },
    { to: '/admin/routes', label: 'Routes & Stops', icon: RouteIcon },
    { to: '/admin/trips', label: 'Batches & Schedules', icon: CalendarClock },
    { to: '/admin/allocations', label: 'Student Allocations', icon: Users },
    { to: '/admin/simulator', label: 'GPS Simulator', icon: PlayCircle },
    { to: '/admin/reports', label: 'Reports', icon: BarChart3 },
    { to: '/notifications', label: 'Alerts', icon: Bell },
    { to: '/admin/settings', label: 'Settings', icon: Settings },
  ],
  driver: [
    { to: '/driver', label: 'Driver Console', icon: Compass },
    { to: '/notifications', label: 'Alerts', icon: Bell },
    { to: '/history', label: 'Trip History', icon: History },
  ],
  student: [
    { to: '/student', label: 'My Bus & Live Map', icon: MapPin },
    { to: '/notifications', label: 'Alerts', icon: Bell },
    { to: '/history', label: 'Trip History', icon: History },
  ],
}

export function Layout({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [mobileOpen, setMobileOpen] = useState(false)

  if (!user) return null
  const navItems = ROLE_NAV[user.role] || []

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  return (
    <div className="min-h-screen flex flex-col bg-[#FAFAFA] text-[#292929]">
      {/* Top Crimson Utility Strip — matches jecrcuniversity.edu.in */}
      <div className="bg-[#DE1819] text-white px-4 sm:px-6 py-1.5 text-[11px] font-semibold flex items-center justify-between">
        <div className="flex items-center gap-3">
          <span className="uppercase tracking-wider">JECRC University • Build Your World</span>
          <span className="hidden md:inline text-white/80">|</span>
          <span className="hidden md:inline text-white/90">
            Morning Batch: 08:00 AM–12:50 PM • Evening Batch: 01:00 PM–06:00 PM
          </span>
        </div>
        <div className="flex items-center gap-3">
          <span className="hidden sm:inline text-[#FFC53A]">{user.full_name} ({user.role.toUpperCase()})</span>
          <button onClick={handleLogout} className="hover:underline flex items-center gap-1">
            <LogOut className="w-3 h-3" /> Sign Out
          </button>
        </div>
      </div>

      <div className="flex flex-1 min-h-0">
        {mobileOpen && (
          <div
            className="fixed inset-0 bg-black/50 z-40 lg:hidden"
            onClick={() => setMobileOpen(false)}
          />
        )}

        {/* Crisp White Sidebar with JECRC Crimson Active Highlight */}
        <aside
          className={`fixed inset-y-0 left-0 z-50 w-64 bg-white border-r border-[#CED4DA] flex flex-col transition-transform duration-200 lg:static lg:translate-x-0 ${
            mobileOpen ? 'translate-x-0' : '-translate-x-full'
          }`}
        >
          <div className="px-5 py-4 border-b border-[#CED4DA] flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="w-9 h-9 rounded-full bg-[#DE1819] text-white flex items-center justify-center font-extrabold text-sm border-2 border-[#FFC53A]">
                JU
              </div>
              <div>
                <h1 className="text-sm font-bold text-[#292929]" style={{ fontFamily: 'Georgia, serif' }}>
                  JECRC Transit
                </h1>
                <p className="text-[11px] text-[#2d355c] font-medium">Vidhani, Jaipur</p>
              </div>
            </div>
            <button
              className="lg:hidden text-[#292929]"
              onClick={() => setMobileOpen(false)}
              aria-label="Close menu"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
            {navItems.map((item) => {
              const Icon = item.icon
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.to === '/admin' || item.to === '/driver' || item.to === '/student'}
                  onClick={() => setMobileOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-3 px-3 py-2.5 rounded text-sm font-medium transition-colors ${
                      isActive
                        ? 'bg-[#DE1819] text-white border-l-4 border-[#FFC53A] shadow-sm'
                        : 'text-[#292929] hover:bg-red-50 hover:text-[#DE1819]'
                    }`
                  }
                >
                  <Icon className="w-4 h-4 shrink-0" />
                  <span>{item.label}</span>
                </NavLink>
              )
            })}
          </nav>

          <div className="p-4 border-t border-[#CED4DA] bg-[#292929] text-white">
            <p className="text-xs font-semibold truncate">{user.full_name}</p>
            <p className="text-[11px] text-white/70 truncate">{user.email}</p>
          </div>
        </aside>

        {/* Main Content */}
        <div className="flex-1 flex flex-col min-w-0">
          <header className="sticky top-0 z-30 bg-white border-b border-[#CED4DA] px-4 sm:px-6 py-3 flex items-center justify-between">
            <div className="flex items-center gap-3">
              <button
                onClick={() => setMobileOpen(true)}
                className="lg:hidden p-2 rounded border border-[#CED4DA] text-[#292929]"
                aria-label="Open menu"
              >
                <Menu className="w-5 h-5" />
              </button>
              <div>
                <p className="text-sm font-bold text-[#292929]" style={{ fontFamily: 'Georgia, serif' }}>
                  College Bus Tracking &amp; Intelligent ETA System
                </p>
              </div>
            </div>
            <div className="hidden sm:flex items-center gap-2 text-xs text-[#2d355c] font-medium">
              <span>BTech CSE Sem 7 Sec M</span>
              <span>•</span>
              <span className="font-bold text-[#DE1819]">Aman, Nidhi, Priyal</span>
            </div>
          </header>

          <main className="flex-1 p-4 sm:p-6 max-w-[1260px] w-full mx-auto">{children}</main>

          <footer className="bg-[#292929] text-white/80 text-xs px-6 py-3 flex flex-wrap items-center justify-between gap-2">
            <span>JECRC University, Sitapura, Vidhani, Jaipur 303905</span>
            <span className="text-[#FFC53A] font-medium">Zero-Cost Real-Time GPS &amp; ETA Portal</span>
          </footer>
        </div>
      </div>
    </div>
  )
}
