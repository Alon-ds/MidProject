import { useCallback, useState } from "react";
import { getCurrentPosition, isGeoError } from "../lib/geolocation";
import type { GeoError, GeoResult } from "../lib/geolocation";

export interface UseGeolocationState {
  position: GeoResult | null;
  error: GeoError | null;
  loading: boolean;
  request: () => void;
}

export function useGeolocation(): UseGeolocationState {
  const [position, setPosition] = useState<GeoResult | null>(null);
  const [error, setError] = useState<GeoError | null>(null);
  const [loading, setLoading] = useState(false);

  const request = useCallback(() => {
    if (loading) return;
    // Don't retry after explicit denial — the browser has already shown the permission dialog.
    if (error?.kind === "permission_denied") return;
    setLoading(true);
    setError(null);
    getCurrentPosition()
      .then((pos) => {
        setPosition(pos);
        setLoading(false);
      })
      .catch((e: unknown) => {
        setError(isGeoError(e) ? e : { kind: "position_unavailable", message: String(e) });
        setLoading(false);
      });
  }, [loading, error]);

  return { position, error, loading, request };
}
