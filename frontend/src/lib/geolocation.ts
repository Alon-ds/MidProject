export type GeoErrorKind =
  | "permission_denied"
  | "position_unavailable"
  | "timeout"
  | "insecure_context"
  | "unsupported";

export interface GeoResult {
  lat: number;
  lon: number;
  accuracyM: number;
  timestamp: number;
}

export interface GeoError {
  kind: GeoErrorKind;
  message: string;
}

/** Returns coords or throws GeoError. Never throws raw GeolocationPositionError. */
export async function getCurrentPosition(): Promise<GeoResult> {
  if (!window.isSecureContext) {
    throw { kind: "insecure_context", message: "insecure context" } as GeoError;
  }
  if (!navigator.geolocation) {
    throw { kind: "unsupported", message: "no geolocation API" } as GeoError;
  }
  return new Promise((resolve, reject) => {
    navigator.geolocation.getCurrentPosition(
      (pos) =>
        resolve({
          lat: pos.coords.latitude,
          lon: pos.coords.longitude,
          accuracyM: pos.coords.accuracy,
          timestamp: pos.timestamp,
        }),
      (err) => {
        const kind: GeoErrorKind =
          err.code === 1 ? "permission_denied" : err.code === 2 ? "position_unavailable" : "timeout";
        reject({ kind, message: err.message } as GeoError);
      },
      { enableHighAccuracy: false, timeout: 15000, maximumAge: 60000 },
    );
  });
}

export function isGeoError(e: unknown): e is GeoError {
  return typeof e === "object" && e !== null && "kind" in e;
}

// ---------------------------------------------------------------------------
// Origin resolution — covers device GPS, map-selected pin and saved location
// ---------------------------------------------------------------------------

export type OriginKind = "device" | "map_pin" | "saved" | "manual";

export interface OriginPoint {
  lat: number;
  lon: number;
  kind: OriginKind;
  label: string;
}

const SAVED_ORIGIN_KEY = "j4p_saved_origin";

export function loadSavedOrigin(): OriginPoint | null {
  try {
    const raw = localStorage.getItem(SAVED_ORIGIN_KEY);
    if (!raw) return null;
    const parsed: unknown = JSON.parse(raw);
    if (
      typeof parsed !== "object" ||
      parsed === null ||
      typeof (parsed as Record<string, unknown>).lat !== "number" ||
      typeof (parsed as Record<string, unknown>).lon !== "number"
    )
      return null;
    const p = parsed as Record<string, unknown>;
    return {
      lat: p.lat as number,
      lon: p.lon as number,
      kind: (p.kind as OriginKind) ?? "saved",
      label: typeof p.label === "string" ? p.label : "Saved location",
    };
  } catch {
    return null;
  }
}

export function saveOrigin(origin: OriginPoint): void {
  try {
    localStorage.setItem(SAVED_ORIGIN_KEY, JSON.stringify(origin));
  } catch {
    // quota exceeded or private mode — silently ignore
  }
}

export function clearSavedOrigin(): void {
  try {
    localStorage.removeItem(SAVED_ORIGIN_KEY);
  } catch {
    // ignore
  }
}

/**
 * Resolve the best available origin in priority order:
 *   1. explicit override (map_pin or manual text entry already geocoded)
 *   2. device GPS
 *   3. saved origin from localStorage
 *
 * Throws GeoError when device GPS fails and no fallback is available.
 */
export async function resolveOrigin(
  override?: OriginPoint | null,
): Promise<OriginPoint> {
  if (override) return override;

  try {
    const pos = await getCurrentPosition();
    return {
      lat: pos.lat,
      lon: pos.lon,
      kind: "device",
      label: `${pos.lat.toFixed(5)}, ${pos.lon.toFixed(5)}`,
    };
  } catch (gpsError: unknown) {
    const saved = loadSavedOrigin();
    if (saved) return saved;
    throw gpsError;
  }
}
