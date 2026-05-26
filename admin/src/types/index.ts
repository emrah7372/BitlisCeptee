// ---------------------------------------------------------------------------
// Auth
// ---------------------------------------------------------------------------

export interface LoginRequest {
  email: string
  password: string
}

export interface TokenResponse {
  access_token: string
  refresh_token: string
}

export interface UserResponse {
  id: string
  email: string | null
  full_name: string | null
  role: 'admin' | 'user'
  is_active: boolean
}

/** Extended user response returned by the admin user list/detail endpoints */
export interface AdminUserResponse extends UserResponse {
  created_at: string
  updated_at: string
}

export type UserRole = 'admin' | 'user'

// ---------------------------------------------------------------------------
// Common
// ---------------------------------------------------------------------------

export interface PaginatedResponse<T> {
  items: T[]
  total: number
  skip: number
  limit: number
}

export interface ApiErrorResponse {
  success: false
  message: string
  error_code: string
  details: { field: string; message: string }[] | null
}

// ---------------------------------------------------------------------------
// Lines
// ---------------------------------------------------------------------------

export type LineTypeCode = 'city' | 'inter_district'

export interface LineType {
  id: number
  code: LineTypeCode
  label: string
}

export interface LineResponse {
  id: string
  code: string
  name: string
  line_type: LineType | null
  origin_label: string
  destination_label: string
  color_hex: string | null
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface LineStopItem {
  line_stop_id: string
  sequence_order: number
  stop_id: string
  name: string
  code: string | null
  latitude: number
  longitude: number
  is_terminal: boolean
  distance_from_origin_m: number | null
  estimated_duration_sec: number | null
}

export interface LineDetailResponse extends LineResponse {
  route_geojson: Record<string, unknown> | null
  operator_notes: string | null
  stops: LineStopItem[]
}

export interface LineCreate {
  code: string
  name: string
  line_type_code: string
  origin_label: string
  destination_label: string
  color_hex?: string | null
  operator_notes?: string | null
}

export interface LineUpdate extends Partial<LineCreate> {}

export interface LineStopAdd {
  stop_id: string
  sequence_order?: number | null
}

export interface LineStopReorderItem {
  line_stop_id: string
  sequence_order: number
}

export interface LineStopReorderPayload {
  items: LineStopReorderItem[]
}

// ---------------------------------------------------------------------------
// Stops
// ---------------------------------------------------------------------------

/** Coverage scope of a stop. city = urban, intercity = inter-city terminal. */
export type StopScope = 'city' | 'intercity'

/** Primary vehicle type that serves a stop. */
export type StopVehicleType = 'bus' | 'minibus' | 'dolmus'

export interface StopResponse {
  id: string
  name: string
  code: string | null
  latitude: number
  longitude: number
  is_terminal: boolean
  is_active: boolean
  scope: StopScope
  vehicle_type: StopVehicleType | null
  created_at: string
  updated_at: string
}

export interface StopCreate {
  name: string
  code?: string | null
  latitude: number
  longitude: number
  is_terminal?: boolean
  scope?: StopScope
  vehicle_type?: StopVehicleType | null
}

export interface StopUpdate extends Partial<StopCreate> {}

// ---------------------------------------------------------------------------
// Schedules
// ---------------------------------------------------------------------------

export type DayType = 'weekday' | 'saturday' | 'sunday' | 'all'
export type Direction = 'forward' | 'backward'

export interface ScheduleTimeResponse {
  id: string
  schedule_id: string
  departure_time: string  // "HH:MM"
  note: string | null
}

export interface ScheduleResponse {
  id: string
  line_id: string
  name: string
  day_type: DayType
  direction: Direction
  valid_from: string | null
  valid_until: string | null
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface ScheduleWithTimesResponse extends ScheduleResponse {
  times: ScheduleTimeResponse[]
}

export interface ScheduleCreate {
  line_id: string
  name: string
  day_type: DayType
  direction: Direction
  valid_from?: string | null
  valid_until?: string | null
}

export interface ScheduleUpdate {
  name?: string
  day_type?: DayType
  direction?: Direction
  valid_from?: string | null
  valid_until?: string | null
}

// ---------------------------------------------------------------------------
// Admin grouped "Sefer Saatleri" view — mirrors the mobile Flutter payload
// so the admin can reuse the visual hierarchy while being able to edit.
// ---------------------------------------------------------------------------

export interface AdminScheduleItem {
  id: string
  name: string
  valid_from: string | null
  valid_until: string | null
  is_active: boolean
  /** Sorted HH:MM strings. */
  times: string[]
}

export interface AdminScheduleGroup {
  day_type: DayType
  direction: Direction
  schedules: AdminScheduleItem[]
}

export interface AdminLineSchedulesResponse {
  line_id: string
  groups: AdminScheduleGroup[]
}

// ---------------------------------------------------------------------------
// Vehicles
// ---------------------------------------------------------------------------

export type TripStatus = 'active' | 'completed' | 'cancelled'

export interface TripStartRequest {
  line_id: string
  direction: Direction
  schedule_time_id?: string | null
}

/** Minimal line reference embedded in the vehicle list/detail payload. */
export interface VehicleLineRef {
  id: string
  code: string
  name: string
}

/** Curated vehicle classes — matches backend's CHECK constraint. */
export type VehicleType = 'bus' | 'minibus' | 'dolmus'

/** Operational state, distinct from `is_active` system flag. */
export type VehicleStatus = 'active' | 'idle' | 'maintenance'

/** GPS feed source for the live-tracking workflow. */
export type LocationSource = 'phone' | 'simulator' | 'real_gps'

export interface VehicleResponse {
  id: string
  /** Short admin-visible identifier, e.g. "BUS-01". Optional. */
  code: string | null
  plate: string
  model: string | null
  capacity: number | null
  tracker_id: string | null
  vehicle_type: VehicleType
  status: VehicleStatus
  location_source: LocationSource | null
  is_active: boolean
  /** Currently assigned line (unassigned_at IS NULL) — null if unassigned. */
  current_line: VehicleLineRef | null
  created_at: string
  updated_at: string
}

export interface VehicleCreate {
  code?: string | null
  plate: string
  model?: string | null
  capacity?: number | null
  tracker_id?: string | null
  vehicle_type?: VehicleType
  status?: VehicleStatus
  location_source?: LocationSource | null
  /** Optional — assign the vehicle to this line on creation. */
  line_id?: string | null
}

export interface VehicleUpdate extends Partial<VehicleCreate> {}

export interface TripResponse {
  id: string
  vehicle_id: string
  line_id: string
  schedule_time_id: string | null
  direction: Direction
  status: TripStatus
  started_at: string
  ended_at: string | null
}

export interface TripWithVehicleResponse extends TripResponse {
  plate: string
}

// ---------------------------------------------------------------------------
// Devices (live-tracking auth)
// ---------------------------------------------------------------------------

export type DeviceType = 'phone' | 'tracker' | 'simulator'

export interface DeviceVehicleRef {
  id: string
  code: string | null
  plate: string
}

export interface DeviceResponse {
  id: string
  name: string
  device_type: DeviceType
  token_prefix: string
  is_active: boolean
  last_seen_at: string | null
  last_latitude: number | null
  last_longitude: number | null
  last_trip_id: string | null
  vehicle: DeviceVehicleRef | null
  created_at: string
  updated_at: string
}

/** Returned once at create / rotate time. The raw `token` is shown a single time. */
export interface DeviceCreatedResponse extends DeviceResponse {
  token: string
}

export interface DeviceTokenRotateResponse {
  id: string
  token: string
  token_prefix: string
}

export interface DeviceCreate {
  name: string
  device_type?: DeviceType
  vehicle_id?: string | null
}

export interface DeviceUpdate {
  name?: string
  device_type?: DeviceType
  vehicle_id?: string | null
  is_active?: boolean
}

// ---------------------------------------------------------------------------
// Announcements
// ---------------------------------------------------------------------------

export type AnnouncementType = 'general' | 'disruption' | 'info'

export interface AnnouncementResponse {
  id: string
  title: string
  body: string
  type: AnnouncementType
  priority: number
  is_pinned: boolean
  image_url: string | null
  is_published: boolean
  published_at: string | null
  expires_at: string | null
  line_ids: string[]
  created_at: string
  updated_at: string
}

export interface AnnouncementCreate {
  title: string
  body: string
  type?: AnnouncementType
  priority?: number
  is_pinned?: boolean
  image_url?: string | null
  line_ids?: string[]
  expires_at?: string | null
}

export interface AnnouncementUpdate extends Partial<AnnouncementCreate> {}

// ---------------------------------------------------------------------------
// Push notifications
// ---------------------------------------------------------------------------

export type PushPlatform = 'ios' | 'android' | 'web'

export interface PushTokenResponse {
  id: string
  user_id: string | null
  device_token: string
  platform: PushPlatform
  created_at: string
}

export interface PushPlatformStat {
  platform: PushPlatform
  count: number
}

export interface PushTokenStats {
  total: number
  by_platform: PushPlatformStat[]
}

export interface SendPushRequest {
  title: string
  body: string
  data?: Record<string, string>
  /** Empty = broadcast to all. Populated = target users subscribed to these lines */
  line_ids?: string[]
}

export interface PushSendResult {
  sent: number
  failed: number
  total_tokens: number
}

// ---------------------------------------------------------------------------
// Dashboard
// ---------------------------------------------------------------------------

export interface DashboardSummary {
  total_users: number
  active_users: number
  total_lines: number
  active_lines: number
  total_stops: number
  active_stops: number
  total_schedules: number
  active_schedules: number
  total_vehicles: number
  active_vehicles: number
  active_trips: number
  published_announcements: number
  active_announcements: number
  total_push_tokens: number
}

export interface LineTypeCount {
  code: string
  label: string
  total: number
  active: number
}

export interface DayTypeCount {
  day_type: string
  total: number
  active: number
}

export interface CountByLabel {
  label: string
  count: number
}

export interface DashboardBreakdown {
  lines_by_type: LineTypeCount[]
  schedules_by_day_type: DayTypeCount[]
  vehicles_by_status: CountByLabel[]
  announcements_by_type: CountByLabel[]
  announcements_by_status: { published: number; draft: number; expired: number }
  users_by_role: CountByLabel[]
}

export interface ActiveTripItem {
  trip_id: string
  vehicle_id: string
  vehicle_plate: string
  line_id: string
  line_code: string
  line_name: string
  direction: string
  started_at: string
}

export interface DraftAnnouncementItem {
  id: string
  title: string
  type: string
  priority: number
  created_at: string
}

export interface LineWithNoVehicleItem {
  id: string
  code: string
  name: string
}

export interface DashboardOperations {
  active_trips: ActiveTripItem[]
  inactive_vehicles: { id: string; plate: string; model: string | null; capacity: number | null }[]
  lines_with_no_active_vehicle: LineWithNoVehicleItem[]
  draft_announcements: DraftAnnouncementItem[]
  expired_announcements: { id: string; title: string; type: string; published_at: string | null; expires_at: string | null }[]
}

export interface RecentUserItem {
  id: string
  full_name: string | null
  role: string
  is_active: boolean
  created_at: string
}

export interface RecentLineItem {
  id: string
  code: string
  name: string
  is_active: boolean
  updated_at: string
}

export interface RecentAnnouncementItem {
  id: string
  title: string
  type: string
  is_published: boolean
  created_at: string
}

export interface RecentTripItem {
  trip_id: string
  vehicle_plate: string
  line_code: string
  direction: string
  status: string
  started_at: string
}

export interface DashboardRecentActivity {
  users: RecentUserItem[]
  lines: RecentLineItem[]
  announcements: RecentAnnouncementItem[]
  trips: RecentTripItem[]
}
