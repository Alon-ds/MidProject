import { useEffect, useMemo, useRef, useState } from "react";
import type { FormEvent } from "react";
import { errorMessage } from "../api/client";
import { lotsApi, marketplaceApi, routinesApi, savedLocationsApi } from "../api/services";
import { AddressInput } from "../components/AddressInput";
import { ArrivalTimeField } from "../components/ArrivalTimeField";
import { ListingCard } from "../components/ListingCard";
import { LotCard } from "../components/LotCard";
import { OriginSelector } from "../components/OriginSelector";
import type { OriginCoords } from "../components/OriginSelector";
import { Map, MARKER_COLORS } from "../components/Map";
import type { MapMarker } from "../components/Map";
import { useAuth } from "../auth/AuthProvider";
import { he } from "../i18n/he";
import { TEL_AVIV_CENTER } from "../lib/places";
import { todaySuggestion } from "../lib/suggestion";
import { localInputToUtcIso, toLocalInput } from "../lib/time";
import type {
  ListingSearchItem,
  Lot,
  ParkingKind,
  Routine,
  SavedLocation,
  SearchFormState,
  VehicleType,
} from "../types";

interface Results {
  lots: Lot[] | null;
  listings: ListingSearchItem[] | null;
  startAt: string;
  endAt: string;
  parkingKind: ParkingKind;
  lotsFailed: boolean;
  listingsFailed: boolean;
}

const DEFAULT_DURATION_MINUTES = 120;

function computeExitAt(arrivalAt: string, durationMinutes: number): string {
  if (!arrivalAt) return "";
  const ms = new Date(localInputToUtcIso(arrivalAt)).getTime() + durationMinutes * 60_000;
  return toLocalInput(new Date(ms));
}

function initialFormState(): SearchFormState {
  const departureAt = toLocalInput(new Date(Date.now() + 30 * 60_000));
  const exitAt = toLocalInput(new Date(Date.now() + 30 * 60_000 + DEFAULT_DURATION_MINUTES * 60_000));
  return {
    destinationLabel: "",
    destinationLat: null,
    destinationLon: null,
    departureAt,
    arrivalAt: departureAt,
    arrivalIsManual: false,
    exitTimeFixed: false,
    exitAt,
    durationMinutes: DEFAULT_DURATION_MINUTES,
    radiusM: 800,
    maxPrice: "",
    vehicleType: "car",
    parkingKind: "both",
  };
}

type MapPinTarget = "origin" | "destination";

export function SearchPage() {
  const { user } = useAuth();
  const [form, setForm] = useState<SearchFormState>(initialFormState);
  const [origin, setOrigin] = useState<OriginCoords | null>(null);
  const [mapPinTarget, setMapPinTarget] = useState<MapPinTarget | null>(null);
  const [pendingPin, setPendingPin] = useState<{ lat: number; lon: number } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [results, setResults] = useState<Results | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [routines, setRoutines] = useState<Routine[]>([]);
  const [savedLocations, setSavedLocations] = useState<SavedLocation[]>([]);
  const [dismissedSuggestionId, setDismissedSuggestionId] = useState<string | null>(null);
  const searchSeq = useRef(0);

  useEffect(() => {
    let cancelled = false;
    routinesApi
      .list()
      .then((r) => !cancelled && setRoutines(r))
      .catch(() => {});
    return () => { cancelled = true; };
  }, []);

  useEffect(() => {
    if (!user) return;
    let cancelled = false;
    savedLocationsApi
      .list()
      .then((r) => !cancelled && setSavedLocations(r))
      .catch(() => {});
    return () => { cancelled = true; };
  }, [user]);

  // FIX-006: use server-side enabled flag; filter disabled routines
  const suggestion = useMemo(() => {
    const enabled = routines.filter((r) => r.enabled);
    const s = todaySuggestion(enabled);
    if (!s || s.routine.id === dismissedSuggestionId) return null;
    return s;
  }, [routines, dismissedSuggestionId]);

  // FIX-011: destination is confirmed only when coords are set
  const confirmedDest = useMemo(() => {
    if (form.destinationLat !== null && form.destinationLon !== null) {
      return { lat: form.destinationLat, lon: form.destinationLon };
    }
    return null;
  }, [form.destinationLat, form.destinationLon]);

  function startMapSelection(target: MapPinTarget) {
    setMapPinTarget(target);
    setPendingPin(null);
  }

  function cancelMapSelection() {
    setMapPinTarget(null);
    setPendingPin(null);
  }

  function confirmMapSelection() {
    if (!pendingPin || !mapPinTarget) return;
    if (mapPinTarget === "origin") {
      setOrigin({ ...pendingPin, label: he.origin.mapPinSet });
    } else {
      setForm((f) => ({
        ...f,
        destinationLabel: he.search.pickOnMap,
        destinationLat: pendingPin.lat,
        destinationLon: pendingPin.lon,
      }));
    }
    setError(null);
    cancelMapSelection();
  }

  // Map center falls back to Tel Aviv but is NOT used as a search destination
  const mapCenter: [number, number] = confirmedDest
    ? [confirmedDest.lat, confirmedDest.lon]
    : TEL_AVIV_CENTER;

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!confirmedDest || mapPinTarget !== null) {
      setError(he.search.chooseSuggestedDestination);
      return;
    }
    void runSearch(confirmedDest, form.arrivalAt, form.exitAt, form.vehicleType, form.parkingKind);
  }

  // FIX-007: properly populate origin + destination from suggestion; FIX-009: preserve parking duration
  function applySuggestion() {
    if (!suggestion || busy) return;
    const suggDest = { lat: suggestion.routine.destination_lat, lon: suggestion.routine.destination_lon };
    cancelMapSelection();

    // Parking duration = exit_at - parking_arrival_at (not exit - departure)
    // Use routine's duration_minutes if present; otherwise keep the current form duration
    let durationMs: number;
    if (suggestion.routine.duration_minutes) {
      durationMs = suggestion.routine.duration_minutes * 60_000;
    } else {
      const currentArrivalMs = new Date(localInputToUtcIso(form.arrivalAt)).getTime();
      const currentExitMs = new Date(localInputToUtcIso(form.exitAt)).getTime();
      durationMs = Math.max(currentExitMs - currentArrivalMs, 60 * 60_000);
    }

    // departure time from routine; arrival = departure (ETA not yet known, manual override allowed)
    const departureWhen = suggestion.when;
    const arrivalWhen = departureWhen; // placeholder until ETA is resolved
    const exitAt = toLocalInput(new Date(new Date(localInputToUtcIso(arrivalWhen)).getTime() + durationMs));

    // Set origin from routine if it has an explicit origin
    if (suggestion.routine.origin_lat !== null && suggestion.routine.origin_lon !== null) {
      setOrigin({
        lat: suggestion.routine.origin_lat,
        lon: suggestion.routine.origin_lon,
        label: suggestion.routine.label || he.origin.notGps,
      });
    }

    const durationMins = suggestion.routine.duration_minutes ?? Math.round(durationMs / 60_000);
    setForm((f) => ({
      ...f,
      destinationLabel: suggestion.destinationName,
      destinationLat: suggDest.lat,
      destinationLon: suggDest.lon,
      departureAt: departureWhen,
      arrivalAt: arrivalWhen,
      arrivalIsManual: false,
      exitTimeFixed: false,
      durationMinutes: durationMins,
      exitAt,
      ...(suggestion.routine.radius_m ? { radiusM: suggestion.routine.radius_m } : {}),
      ...(suggestion.routine.parking_kind ? { parkingKind: suggestion.routine.parking_kind as ParkingKind } : {}),
      ...(suggestion.routine.max_budget_agorot ? { maxPrice: String(Math.round(suggestion.routine.max_budget_agorot / 100)) } : {}),
    }));
  }

  async function runSearch(
    target: { lat: number; lon: number },
    arrivalLocal: string,
    exitLocal: string,
    vehicleType: VehicleType,
    parkingKind: ParkingKind,
  ) {
    if (!arrivalLocal || !exitLocal) {
      setError(he.search.invalidRange);
      return;
    }
    const arrivalMs = new Date(localInputToUtcIso(arrivalLocal)).getTime();
    const exitMs = new Date(localInputToUtcIso(exitLocal)).getTime();
    if (exitMs <= arrivalMs) {
      setError(he.search.exitTimeBeforeArrival);
      return;
    }

    // FIX-015: stale-response guard
    const seq = ++searchSeq.current;

    setBusy(true);
    setError(null);
    setSelected(null);
    const startAt = localInputToUtcIso(arrivalLocal);
    const endAt = localInputToUtcIso(exitLocal);
    const base = {
      lat: target.lat,
      lon: target.lon,
      radius_m: form.radiusM,
      vehicle_type: vehicleType,
    };

    const shouldSearchLots = parkingKind === "public" || parkingKind === "both";
    const shouldSearchListings = parkingKind === "private" || parkingKind === "both";

    const [lotsRes, listingsRes] = await Promise.allSettled([
      shouldSearchLots
        ? lotsApi.search({ ...base, at: startAt })
        : Promise.resolve({ lots: [], partial_error: null }),
      shouldSearchListings
        ? marketplaceApi.searchListings({
            ...base,
            start_at: startAt,
            end_at: endAt,
            ...(form.maxPrice !== "" ? { max_price: Number(form.maxPrice) } : {}),
          })
        : Promise.resolve(null as ListingSearchItem[] | null),
    ]);

    // Discard stale response
    if (seq !== searchSeq.current) return;

    setBusy(false);
    const lotsFailed = shouldSearchLots && lotsRes.status === "rejected";
    const listingsFailed = shouldSearchListings && listingsRes.status === "rejected";
    if ((!shouldSearchLots || lotsFailed) && (!shouldSearchListings || listingsFailed)) {
      const reason =
        lotsRes.status === "rejected"
          ? lotsRes.reason
          : listingsRes.status === "rejected"
            ? listingsRes.reason
            : undefined;
      setError(`${he.search.bothFailed} ${errorMessage(reason)}`);
      setResults(null);
      return;
    }
    const lots = lotsRes.status === "fulfilled" ? lotsRes.value.lots : null;
    setResults({
      lots,
      listings: listingsRes.status === "fulfilled" ? listingsRes.value : null,
      startAt,
      endAt,
      parkingKind,
      lotsFailed,
      listingsFailed,
    });
  }

  const topLots = useMemo(() => results?.lots?.slice(0, 3) ?? null, [results?.lots]);

  const markers: MapMarker[] = [
    ...(topLots ?? []).map((l) => ({
      id: `lot:${l.id}`,
      lat: l.lat,
      lon: l.lon,
      kind: l.status,
      label: l.name,
    })),
    ...(results?.listings ?? []).map((l) => ({
      id: `listing:${l.id}`,
      lat: l.lat,
      lon: l.lon,
      kind: "PRIVATE" as const,
      label: he.listing.title,
    })),
  ];

  return (
    <div className="search-layout">
      <div className="stack">
        {suggestion && (
          <div className="card suggestion" data-testid="suggestion">
            <p>{he.search.suggestion.leavingToday(suggestion.time, suggestion.destinationName)}</p>
            <div className="booking-actions">
              <button type="button" onClick={applySuggestion} disabled={busy}>
                {he.search.suggestion.action}
              </button>
              <button
                type="button"
                className="link small"
                onClick={() => setDismissedSuggestionId(suggestion.routine.id)}
                aria-label={he.search.suggestion.dismiss}
              >
                {he.search.suggestion.dismiss}
              </button>
            </div>
          </div>
        )}
        <form className="card stack search-form" onSubmit={onSubmit}>
          <h1>{he.search.title}</h1>
          {/* Origin */}
          <OriginSelector
            value={origin}
            onChange={(o) => {
              setOrigin(o);
              if (mapPinTarget === "origin") cancelMapSelection();
            }}
            onChooseMap={() => startMapSelection("origin")}
            mapPicking={mapPinTarget === "origin"}
            savedLocations={savedLocations}
          />
          {/* Destination */}
          <label>
            {he.search.destination}
            <AddressInput
              value={form.destinationLabel}
              onChange={(label, coords) => {
                setForm((f) => ({
                  ...f,
                  destinationLabel: label,
                  destinationLat: coords?.lat ?? null,
                  destinationLon: coords?.lon ?? null,
                }));
                if (mapPinTarget === "destination") cancelMapSelection();
              }}
              placeholder={he.search.addressPlaceholder}
            />
          </label>
          <button type="button" className="secondary" onClick={() => startMapSelection("destination")}>
            {he.search.chooseDestinationOnMap}
          </button>
          {/* Departure/Arrival/Exit */}
          <ArrivalTimeField
            departureAt={form.departureAt}
            arrivalAt={form.arrivalAt}
            arrivalIsManual={form.arrivalIsManual}
            exitTimeFixed={form.exitTimeFixed}
            exitAt={form.exitAt}
            durationMinutes={form.durationMinutes}
            onDepartureChange={(v) =>
              setForm((f) => ({
                ...f,
                departureAt: v,
                arrivalAt: f.arrivalIsManual ? f.arrivalAt : v,
                exitAt: f.exitTimeFixed ? f.exitAt : computeExitAt(f.arrivalIsManual ? f.arrivalAt : v, f.durationMinutes),
              }))
            }
            onArrivalChange={(v, isManual) =>
              setForm((f) => ({
                ...f,
                arrivalAt: isManual ? v : f.departureAt,
                arrivalIsManual: isManual,
                exitAt: f.exitTimeFixed ? f.exitAt : computeExitAt(isManual ? v : f.departureAt, f.durationMinutes),
              }))
            }
            onExitChange={(v) => setForm((f) => ({ ...f, exitAt: v }))}
            onDurationChange={(mins) =>
              setForm((f) => ({
                ...f,
                durationMinutes: mins,
                exitAt: f.exitTimeFixed ? f.exitAt : computeExitAt(f.arrivalAt, mins),
              }))
            }
            onExitTimeModeChange={(fixed) =>
              setForm((f) => ({
                ...f,
                exitTimeFixed: fixed,
                exitAt: fixed ? f.exitAt : computeExitAt(f.arrivalAt, f.durationMinutes),
              }))
            }
          />
          {/* Parking type */}
          <fieldset>
            <legend>{he.search.parkingKind}</legend>
            {(["public", "private", "both"] as ParkingKind[]).map((kind) => (
              <label key={kind}>
                <input
                  type="radio"
                  name="parkingKind"
                  value={kind}
                  checked={form.parkingKind === kind}
                  onChange={() => setForm((f) => ({ ...f, parkingKind: kind }))}
                />
                {he.parkingKind[kind]}
              </label>
            ))}
          </fieldset>
          {/* Radius */}
          <div className="radius-field">
            <div className="radius-header">
              <span className="label">{he.search.radius}</span>
              <span className="radius-value" dir="ltr">{form.radiusM} {he.common.meters}</span>
            </div>
            <input
              type="range"
              min="100"
              max="5000"
              step="100"
              value={form.radiusM}
              aria-label={he.search.radius}
              onChange={(e) => setForm((f) => ({ ...f, radiusM: Number(e.target.value) }))}
            />
            <input
              type="number"
              min="100"
              max="5000"
              step="100"
              required
              value={form.radiusM}
              aria-label={he.search.radius}
              onChange={(e) => {
                const v = Math.max(100, Math.min(5000, Number(e.target.value) || 800));
                setForm((f) => ({ ...f, radiusM: v }));
              }}
            />
          </div>
          {/* Budget */}
          <label>
            {he.search.maxPrice}
            <input
              type="number"
              min="0"
              step="1"
              value={form.maxPrice}
              placeholder="ללא הגבלה"
              onChange={(e) => setForm((f) => ({ ...f, maxPrice: e.target.value }))}
            />
          </label>
          <button type="submit" disabled={busy || !confirmedDest}>
            {busy ? he.search.searching : he.search.submit}
          </button>
          {!confirmedDest && !busy && (
            <p className="muted small">{he.search.destinationRequired}</p>
          )}
          {error && (
            <p className="error" role="alert">
              {error}
            </p>
          )}
          <p className="muted small">{he.search.mapHint}</p>
        </form>
      </div>

      <div className="map-col" role="region" aria-label={he.search.mapRegionLabel}>
        {mapPinTarget && (
          <div className="card stack">
            <p role="status">{mapPinTarget === "origin" ? he.search.selectOriginPin : he.search.selectDestinationPin}</p>
            <div className="booking-actions">
              <button type="button" disabled={!pendingPin} onClick={confirmMapSelection}>{he.search.confirmMapLocation}</button>
              <button type="button" className="secondary" onClick={cancelMapSelection}>{he.common.cancel}</button>
            </div>
          </div>
        )}
        <Map
          center={mapCenter}
          markers={markers}
          pin={confirmedDest}
          originPin={origin}
          pendingPin={pendingPin}
          selectedId={selected}
          onMarkerClick={setSelected}
          onMapClick={(lat, lon) => {
            if (mapPinTarget) setPendingPin({ lat, lon });
          }}
        />
        <ul className="legend" aria-label={he.search.mapRegionLabel}>
          {(
            [
              ["AVAILABLE", he.search.legend.available],
              ["LIMITED", he.search.legend.limited],
              ["FULL", he.search.legend.full],
              ["UNKNOWN", he.search.legend.unknown],
              ["PRIVATE", he.search.legend.private],
            ] as const
          ).map(([k, label]) => (
            <li key={k}>
              <span className="dot" style={{ background: MARKER_COLORS[k] }} /> {label}
            </li>
          ))}
        </ul>
      </div>

      {results && (
        <div className="results">
          {(results.lotsFailed || results.listingsFailed) && (
            <p className="warning" role="alert">
              {results.lotsFailed ? he.search.partialLots : he.search.partialListings}
            </p>
          )}
          {results.parkingKind !== "private" && results.lots !== null && (
            <section>
              <h2>{he.search.topLotsHeading}</h2>
              {topLots !== null && topLots.length === 0 && <p className="muted">{he.search.noLots}</p>}
              <div className="cards">
                {(topLots ?? []).map((l) => (
                  <LotCard key={l.id} lot={l} selected={selected === `lot:${l.id}`} />
                ))}
              </div>
            </section>
          )}
          {results.parkingKind !== "public" && results.listings !== null && (
            <section>
              <h2>{he.search.listingsHeading}</h2>
              {results.listings.length === 0 && <p className="muted">{he.search.noListings}</p>}
              <div className="cards">
                {results.listings.map((l) => (
                  <ListingCard
                    key={l.id}
                    listing={l}
                    startAt={results.startAt}
                    endAt={results.endAt}
                    selected={selected === `listing:${l.id}`}
                  />
                ))}
              </div>
            </section>
          )}
        </div>
      )}
    </div>
  );
}
