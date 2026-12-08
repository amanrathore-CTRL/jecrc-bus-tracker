export type UserRole = 'admin' | 'driver' | 'student'

export interface StudentProfile {
  id: number
  user_id: number
  roll_number: string
  department: string
  semester: number
  emergency_contact?: string | null
  full_name?: string
  email?: string
  phone?: string | null
  is_active?: boolean
  allocation?: Allocation | null
}

export interface DriverProfile {
  id: number
  user_id: number
  license_number: string
  license_expiry?: string | null
  badge_id: string
  status: 'available' | 'on_trip' | 'off_duty'
  full_name?: string
  email?: string
  phone?: string | null
  is_active?: boolean
}

export interface User {
  id: number
  email: string
  full_name: string
  phone?: string | null
  role: UserRole
  is_active: boolean
  created_at: string
  student?: StudentProfile
  driver?: DriverProfile
}

export interface Bus {
  id: number
  bus_number: string
  registration_number: string
  capacity: number
  model: string
  bus_type: 'AC' | 'Non-AC'
  gps_device_label?: string | null
  is_active: boolean
  assigned_driver_id?: number | null
  assigned_driver_name?: string | null
}

export interface RouteStop {
  id: number
  route_id: number
  stop_order: number
  name: string
  landmark?: string | null
  latitude: number
  longitude: number
  offset_distance_km: number
  scheduled_offset_min: number
  is_pickup: boolean
  is_dropoff: boolean
}

export interface RouteItem {
  id: number
  route_code: string
  name: string
  description?: string | null
  origin_name: string
  destination_name: string
  polyline: [number, number][]
  total_distance_km: number
  estimated_duration_min: number
  is_active: boolean
  stop_count: number
  stops?: RouteStop[]
}

export interface Allocation {
  id: number
  student_id: number
  student_name?: string | null
  roll_number?: string | null
  department?: string | null
  route_id: number
  route_code?: string | null
  route_name?: string | null
  bus_id?: number | null
  bus_number?: string | null
  bus_type?: 'AC' | 'Non-AC' | null
  pickup_stop_id?: number | null
  pickup_stop?: RouteStop | null
  dropoff_stop_id?: number | null
  dropoff_stop?: RouteStop | null
  batch: 'morning' | 'evening'
  academic_year: string
  status: 'active' | 'pending' | 'suspended'
  allocated_at: string
}

export interface ScheduleItem {
  id: number
  route_id: number
  route_code?: string | null
  route_name?: string | null
  bus_id: number
  bus_number?: string | null
  bus_type?: 'AC' | 'Non-AC' | null
  driver_id: number
  driver_name?: string | null
  batch: 'morning' | 'evening'
  shift_name: string
  departure_time: string
  arrival_time: string
  days_of_week: string
  is_active: boolean
}

export interface Trip {
  id: number
  schedule_id?: number | null
  route_id: number
  route_code?: string | null
  route_name?: string | null
  bus_id: number
  bus_number?: string | null
  bus_type?: 'AC' | 'Non-AC' | null
  driver_id: number
  batch?: 'morning' | 'evening'
  driver_name?: string | null
  driver_phone?: string | null
  status: 'scheduled' | 'in_progress' | 'paused' | 'delayed' | 'breakdown' | 'completed' | 'cancelled'
  tracking_mode: 'real_gps' | 'demo_mode'
  is_demo: boolean
  started_at?: string | null
  ended_at?: string | null
  current_lat?: number | null
  current_lng?: number | null
  current_speed_kmh?: number | null
  ema_speed_kmh?: number | null
  current_heading?: number | null
  current_accuracy_m?: number | null
  last_gps_at?: string | null
  gps_age_sec?: number | null
  is_gps_stale: boolean
  last_sequence_no: number
  is_deviated: boolean
  current_deviation_m: number
  driver_connected: boolean
  notes?: string | null
  created_at: string
}

export interface StopEta {
  stop_id: number
  stop_order: number
  name: string
  latitude: number
  longitude: number
  status: 'passed' | 'next' | 'upcoming'
  distance_remaining_m: number | null
  eta_minutes: number | null
  eta_iso: string | null
}

export interface EtaPrediction {
  effective_speed_kmh: number
  confidence: 'high' | 'medium' | 'low' | 'stale' | 'unavailable'
  bus_along_route_m?: number
  total_route_m?: number
  progress_pct?: number
  stops: StopEta[]
}

export interface LiveTripBundle {
  trip: Trip
  route: RouteItem | null
  eta: EtaPrediction
}

export interface AppNotification {
  id: number
  user_id?: number | null
  target_role?: string | null
  route_id?: number | null
  route_code?: string | null
  trip_id?: number | null
  title: string
  message: string
  category: string
  severity: 'info' | 'warning' | 'critical'
  is_read: boolean
  created_at: string
}

export interface TripEvent {
  id: number
  trip_id: number
  event_type: string
  description: string
  created_at: string
}

export interface DeviationEvent {
  id: number
  trip_id: number
  bus_id: number
  route_id: number
  latitude: number
  longitude: number
  distance_from_route_m: number
  threshold_m: number
  resolved_at?: string | null
  created_at: string
}

export interface SimulatorStatus {
  running: boolean
  paused: boolean
  trip_id: number | null
  route_id: number | null
  interval_sec: number
  speed_kmh: number
  progress_fraction: number
  inject_deviation: boolean
}
