import React from 'react'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider, useAuth } from './context/AuthContext'
import { Layout } from './components/Layout'
import { ColdStartBanner } from './components/ColdStartBanner'
import { LoginPage } from './pages/LoginPage'
import { RegisterPage } from './pages/RegisterPage'
import { AdminDashboard } from './pages/AdminDashboard'
import { FleetManagementPage } from './pages/FleetManagementPage'
import { RoutesManagementPage } from './pages/RoutesManagementPage'
import { AllocationsPage } from './pages/AllocationsPage'
import { TripsSchedulesPage } from './pages/TripsSchedulesPage'
import { SimulatorPage } from './pages/SimulatorPage'
import { ReportsPage } from './pages/ReportsPage'
import { SettingsPage } from './pages/SettingsPage'
import { DriverDashboard } from './pages/DriverDashboard'
import { StudentDashboard } from './pages/StudentDashboard'
import { NotificationsPage } from './pages/NotificationsPage'
import { TripHistoryPage } from './pages/TripHistoryPage'
import type { UserRole } from './types'

function ProtectedRoute({
  allowedRoles,
  children,
}: {
  allowedRoles?: UserRole[]
  children: React.ReactNode
}) {
  const { user, loading } = useAuth()
  if (loading) {
    return <div className="min-h-screen flex items-center justify-center text-sm text-slate-500">Loading session...</div>
  }
  if (!user) return <Navigate to="/login" replace />
  if (allowedRoles && !allowedRoles.includes(user.role)) {
    const home = user.role === 'admin' ? '/admin' : user.role === 'driver' ? '/driver' : '/student'
    return <Navigate to={home} replace />
  }
  return <Layout>{children}</Layout>
}

function HomeRedirect() {
  const { user, loading } = useAuth()
  if (loading) {
    return <div className="min-h-screen flex items-center justify-center text-sm text-slate-500">Loading...</div>
  }
  if (!user) return <Navigate to="/login" replace />
  if (user.role === 'admin') return <Navigate to="/admin" replace />
  if (user.role === 'driver') return <Navigate to="/driver" replace />
  return <Navigate to="/student" replace />
}

export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <ColdStartBanner />
        <Routes>
          <Route path="/" element={<HomeRedirect />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />

          {/* Admin Routes */}
          <Route path="/admin" element={<ProtectedRoute allowedRoles={['admin']}><AdminDashboard /></ProtectedRoute>} />
          <Route path="/admin/fleet" element={<ProtectedRoute allowedRoles={['admin']}><FleetManagementPage /></ProtectedRoute>} />
          <Route path="/admin/routes" element={<ProtectedRoute allowedRoles={['admin']}><RoutesManagementPage /></ProtectedRoute>} />
          <Route path="/admin/allocations" element={<ProtectedRoute allowedRoles={['admin']}><AllocationsPage /></ProtectedRoute>} />
          <Route path="/admin/trips" element={<ProtectedRoute allowedRoles={['admin']}><TripsSchedulesPage /></ProtectedRoute>} />
          <Route path="/admin/simulator" element={<ProtectedRoute allowedRoles={['admin']}><SimulatorPage /></ProtectedRoute>} />
          <Route path="/admin/reports" element={<ProtectedRoute allowedRoles={['admin']}><ReportsPage /></ProtectedRoute>} />
          <Route path="/admin/settings" element={<ProtectedRoute allowedRoles={['admin']}><SettingsPage /></ProtectedRoute>} />

          {/* Driver Routes */}
          <Route path="/driver" element={<ProtectedRoute allowedRoles={['driver']}><DriverDashboard /></ProtectedRoute>} />

          {/* Student Routes */}
          <Route path="/student" element={<ProtectedRoute allowedRoles={['student']}><StudentDashboard /></ProtectedRoute>} />

          {/* Shared Protected Routes */}
          <Route path="/notifications" element={<ProtectedRoute><NotificationsPage /></ProtectedRoute>} />
          <Route path="/history" element={<ProtectedRoute><TripHistoryPage /></ProtectedRoute>} />

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}

export default App
