// Mirrors services/shared/schemas/*.py. Decimals are serialised as strings by FastAPI;
// datetimes are ISO-8601 strings.

export type LotStatus = "AVAILABLE" | "LIMITED" | "FULL" | "CLOSED" | "UNKNOWN";
export type PackageType = "hourly" | "daily" | "nightly";
export type ListingState = "active" | "paused";

export interface User {
  id: string;
  email: string;
  roles: string[];
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export interface Lot {
  id: string;
  name: string;
  lat: number;
  lon: number;
  city: string;
  status: LotStatus;
  /** "live" | "sample" (demo data) | "forecast" | "none" (see occupancy provider) */
  source: string;
  freshness_minutes: number | null;
  is_stale: boolean;
  tariff_day: number | null;
  tariff_night: number | null;
  confidence: number;
  /** Gate-camera lots only: total spots and free spots in the latest count. */
  capacity?: number | null;
  free_spots?: number | null;
  distance_m: number | null;
  score: number | null;
}

export interface LotSearchResult {
  lots: Lot[];
  partial_error: string | null;
}

export interface ListingSearchItem {
  id: string;
  lat: number;
  lon: number;
  city: string;
  access_type: string;
  package_type: PackageType;
  distance_m: number;
  total: string;
}

export interface AvailabilityWindow {
  id: string;
  start_at: string;
  end_at: string;
  package_type: PackageType;
  price: string;
}

export interface AvailabilityWindowCreate {
  start_at: string;
  end_at: string;
  package_type: PackageType;
  price: number;
}

export interface Listing {
  id: string;
  host_id: string;
  lat: number;
  lon: number;
  city: string;
  access_type: string;
  state: ListingState;
  vehicle_limits: Record<string, unknown> | null;
  parking_right_type: string | null;
  rental_eligibility: string | null;
  availability_windows: AvailabilityWindow[];
}

export interface ListingCreate {
  lat: number;
  lon: number;
  access_type: string;
  parking_right_type: string;
  rental_eligibility: string;
  availability_windows: AvailabilityWindowCreate[];
}

export interface Quote {
  id: string;
  listing_id: string;
  start_at: string;
  end_at: string;
  total: string;
  expires_at: string;
}

export interface Booking {
  id: string;
  listing_id: string;
  start_at: string;
  end_at: string;
  status: string;
  payment_status: string;
  nav_lat: number;
  nav_lon: number;
  total: string;
}

export interface Routine {
  id: string;
  user_id: string;
  label: string;
  destination_lat: number;
  destination_lon: number;
  /** 0 = Sunday ... 6 = Saturday */
  day_of_week: number;
  /** "HH:MM", Asia/Jerusalem */
  departure_time: string;
  city: string;
}

export interface RoutineCreate {
  label: string;
  destination_lat: number;
  destination_lon: number;
  day_of_week: number;
  departure_time: string;
}

export interface PendingAction {
  type: string;
  quote_id?: string;
  [key: string]: unknown;
}

export interface AssistantResponse {
  response: string;
  sources: string[];
  tool_calls: string[];
  trace_id: string;
  conversation_id: string;
  pending_action: PendingAction | null;
}

export interface ApiErrorBody {
  error: { code: string; message: string; details: unknown };
}

/** Gate camera (cv-edge-service + public-lots-service gate counting). */
export interface GateCount {
  lot_id: string;
  capacity: number;
  occupied: number;
  free_spots: number;
  status: LotStatus;
  applied: boolean;
}

export interface CvVideo {
  id: string;
  filename: string;
  size_bytes: number;
  duration_s: number;
  is_sample: boolean;
}

/** Normalised frame coordinates (0..1, origin top-left). */
export interface GateLineDraft {
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  invert: boolean;
}

export type CvRunStatus = "running" | "done" | "stopped" | "failed";

export interface CvRunEvent {
  type: "entered" | "exited";
  track_id: number;
  confidence: number;
  video_time_s: number;
  free_spots: number | null;
  at: string;
}

export interface CvRun {
  id: string;
  lot_id: string;
  video_id: string;
  status: CvRunStatus;
  frames_done: number;
  frames_total: number;
  video_time_s: number;
  entered: number;
  exited: number;
  occupancy: GateCount | null;
  events: CvRunEvent[];
  error: string | null;
}
