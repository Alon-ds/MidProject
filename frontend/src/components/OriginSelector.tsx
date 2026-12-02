import { useState } from "react";
import { he } from "../i18n/he";
import { filterPlaces } from "../lib/places";
import { getCurrentPosition, isGeoError } from "../lib/geolocation";
import type { GeoResult } from "../lib/geolocation";

export interface OriginCoords {
  lat: number;
  lon: number;
  label: string;
  /** true = acquired from device GPS */
  fromGps?: boolean;
  accuracyM?: number;
}

interface Props {
  value: OriginCoords | null;
  onChange: (origin: OriginCoords | null) => void;
  /** Coords from a map click offered as origin, cleared once accepted */
  mapPinOffer: { lat: number; lon: number } | null;
  onMapPinAccepted: () => void;
}

type Mode = "idle" | "locating" | "manual";

function geoErrorLabel(kind: string): string {
  if (kind === "permission_denied") return he.origin.permissionDenied;
  if (kind === "timeout") return he.origin.timeout;
  if (kind === "insecure_context") return he.origin.insecure;
  return he.origin.unavailable;
}

export function OriginSelector({ value, onChange, mapPinOffer, onMapPinAccepted }: Props) {
  const [mode, setMode] = useState<Mode>("idle");
  const [manualText, setManualText] = useState("");
  const [suggestions, setSuggestions] = useState<ReturnType<typeof filterPlaces>>([]);
  const [geoError, setGeoError] = useState<string | null>(null);

  async function requestGps() {
    setMode("locating");
    setGeoError(null);
    try {
      const pos: GeoResult = await getCurrentPosition();
      onChange({
        lat: pos.lat,
        lon: pos.lon,
        label: he.origin.locatedAt(pos.accuracyM),
        fromGps: true,
        accuracyM: pos.accuracyM,
      });
      setMode("idle");
    } catch (err) {
      const kind = isGeoError(err) ? err.kind : "position_unavailable";
      setGeoError(geoErrorLabel(kind));
      setMode("manual");
    }
  }

  function handleManualChange(text: string) {
    setManualText(text);
    setSuggestions(filterPlaces(text));
    if (!text) onChange(null);
  }

  function handleSelect(name: string, lat: number, lon: number) {
    setManualText(name);
    setSuggestions([]);
    onChange({ lat, lon, label: name });
    setMode("idle");
  }

  function handleMapPin() {
    if (!mapPinOffer) return;
    onChange({
      lat: mapPinOffer.lat,
      lon: mapPinOffer.lon,
      label: he.origin.mapPinSet,
    });
    onMapPinAccepted();
    setMode("idle");
  }

  function clear() {
    onChange(null);
    setManualText("");
    setGeoError(null);
    setMode("idle");
  }

  const displayLabel = value?.label ?? "";

  return (
    <div className="origin-selector">
      <span className="label">{he.origin.label}</span>
      {value && (
        <div className="origin-value">
          <span className="origin-label">{displayLabel}</span>
          <button type="button" className="link small" onClick={clear} aria-label={he.origin.clear}>
            {he.origin.clear}
          </button>
        </div>
      )}
      {!value && (
        <div className="origin-actions">
          <button
            type="button"
            className="secondary"
            onClick={requestGps}
            disabled={mode === "locating"}
            aria-busy={mode === "locating"}
          >
            {mode === "locating" ? he.origin.locating : he.origin.currentLocation}
          </button>
          {mapPinOffer && (
            <button type="button" className="secondary" onClick={handleMapPin}>
              {he.origin.mapPin}
            </button>
          )}
          <button
            type="button"
            className="secondary"
            onClick={() => setMode(mode === "manual" ? "idle" : "manual")}
          >
            {he.origin.manual}
          </button>
        </div>
      )}
      {geoError && (
        <p className="error-inline" role="alert">
          {geoError}
        </p>
      )}
      {mode === "manual" && !value && (
        <div className="address-input">
          <input
            type="text"
            value={manualText}
            onChange={(e) => handleManualChange(e.target.value)}
            placeholder={he.search.addressPlaceholder}
            autoFocus
            aria-label={he.origin.label}
            aria-autocomplete="list"
          />
          {suggestions.length > 0 && (
            <ul className="address-suggestions" role="listbox" aria-label={he.origin.label}>
              {suggestions.map((p) => (
                <li
                  key={p.id}
                  role="option"
                  aria-selected={false}
                  onMouseDown={() => handleSelect(p.name, p.lat, p.lon)}
                >
                  {p.name}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
