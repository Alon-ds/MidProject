import { useEffect, useMemo, useRef, useState } from "react";
import type { FormEvent } from "react";
import { errorMessage } from "../api/client";
import { lotsApi, marketplaceApi, routinesApi, savedLocationsApi } from "../api/services";
import type { RecommendedLot } from "../api/services";
import { AddressInput } from "../components/AddressInput";
import { ArrivalTimeField } from "../components/ArrivalTimeField";
import { ListingCard } from "../components/ListingCard";
import { Map, MARKER_COLORS } from "../components/Map";
import type { MapMarker } from "../components/Map";
import { OriginSelector } from "../components/OriginSelector";
import type { OriginCoords } from "../components/OriginSelector";
import { LotComparePanel } from "../components/LotComparePanel";
import { RecommendedLotCard } from "../components/RecommendedLotCard";
import { useAuth } from "../auth/AuthProvider";
import { he } from "../i18n/he";
import { TEL_AVIV_CENTER } from "../lib/places";
import { todaySuggestion } from "../lib/suggestion";
import { localInputToUtcIso, toLocalInput } from "../lib/time";
import type { ListingSearchItem, ParkingKind, Routine, SavedLocation, SearchFormState } from "../types";

interface Results {
  recommendations: RecommendedLot[] | null;
  v2Degradations: string[];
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
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [routines, setRoutines] = useState<Routine[]>([]);
  const [savedLocations, setSavedLocations] = useState<SavedLocation[]>([]);
  const [dismissedSuggestionId, setDismissedSuggestionId] = useState<string | null>(null);
  const [routeBusy, setRouteBusy] = useState(false);
  const [routeError, setRouteError] = useState<string | null>(null);
  // GPS origin stored after calculateArrival() — reused by searchV2 for server-side routing.
  const [originCoords, setOriginCoords] = useState<{ lat: number; lon: number } | null>(null);
  // Stale-request guard: only the most recent search can update state.
  const searchSerialRef = useRef(0);
  // Stale-request guard for ETA calculations.
  const etaSerialRef = useRef(0);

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

  // Use server-side enabled flag; filter disabled routines
  const suggestion = useMemo(() => {
    const enabled = routines.filter((r) => r.enabled);
    const s = todaySuggestion(enabled);
    if (!s || s.routine.id === dismissedSuggestionId) return null;
    return s;
  }, [routines, dismissedSuggestionId]);

  // Destination is confirmed only when coords are set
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

  async function fetchEta(
    loc: { lat: number; lon: number },
    dest: { lat: number; lon: number },
    departureLocal: string,
  ) {
    const serial = ++etaSerialRef.current;
    setRouteBusy(true);
    setRouteError(null);
    try {
      const route = await lotsApi.drivingEta(loc, dest, localInputToUtcIso(departureLocal));
      if (etaSerialRef.current !== serial) return;
      setForm((current) => {
        if (current.arrivalIsManual) return current;
        const newArrival = toLocalInput(new Date(route.arrival_at));
        return {
          ...current,
          arrivalAt: newArrival,
          exitAt: current.exitTimeFixed ? current.exitAt : computeExitAt(newArrival, current.durationMinutes),
        };
      });
    } catch {
      if (etaSerialRef.current !== serial) return;
      setRouteError(he.search.routeUnavailable);
    } finally {
      if (etaSerialRef.current === serial) setRouteBusy(false);
    }
  }

  async function calculateArrival() {
    if (routeBusy) return;
    if (form.destinationLabel.trim() && confirmedDest === null) {
      setRouteError(he.search.chooseSuggestedDestination);
      return;
    }
    // Use existing origin coords (from GPS, map pin, or saved location) if available
    const loc = origin ? { lat: origin.lat, lon: origin.lon } : originCoords;
    if (loc && confirmedDest) {
      setOriginCoords(loc);
      return fetchEta(loc, confirmedDest, form.departureAt);
    }
    // Fall back to GPS
    if (!navigator.geolocation) {
      setRouteError(he.search.locationUnavailable);
      return;
    }
    setRouteBusy(true);
    setRouteError(null);
    try {
      const position = await new Promise<GeolocationPosition>((resolve, reject) =>
        navigator.geolocation.getCurrentPosition(resolve, reject, { timeout: 10000, maximumAge: 0 }),
      );
      const gps = { lat: position.coords.latitude, lon: position.coords.longitude };
      setOriginCoords(gps);
      if (confirmedDest) {
        await fetchEta(gps, confirmedDest, form.departureAt);
      } else {
        setRouteBusy(false);
      }
    } catch {
      setRouteError(he.search.locationUnavailable);
      setRouteBusy(false);
    }
  }

  // Auto-refresh ETA when origin, destination, or departure changes (Task 6/7)
  useEffect(() => {
    const loc = origin ? { lat: origin.lat, lon: origin.lon } : originCoords;
    if (!loc || !confirmedDest || form.arrivalIsManual) return;
    const timer = setTimeout(() => {
      void fetchEta(loc, confirmedDest, form.departureAt);
    }, 500);
    return () => clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [origin?.lat, origin?.lon, confirmedDest?.lat, confirmedDest?.lon, form.departureAt]);

  function swapOriginDest() {
    if (!confirmedDest) return;
    const prevOrigin = origin;
    const prevDest = { lat: confirmedDest.lat, lon: confirmedDest.lon, label: form.destinationLabel };
    setOrigin(prevDest);
    setOriginCoords(prevDest);
    if (prevOrigin) {
      setForm((f) => ({
        ...f,
        destinationLabel: prevOrigin.label,
        destinationLat: prevOrigin.lat,
        destinationLon: prevOrigin.lon,
      }));
    } else {
      setForm((f) => ({
        ...f,
        destinationLabel: "",
        destinationLat: null,
        destinationLon: null,
      }));
    }
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!confirmedDest || mapPinTarget !== null) {
      setError(he.search.chooseSuggestedDestination);
      return;
    }
    void runSearch(confirmedDest, form.departureAt, form.arrivalAt, form.exitAt, form.parkingKind);
  }

  // Populate origin + destination from suggestion; preserve parking duration
  function applySuggestion() {
    if (!suggestion || busy) return;
    const suggDest = { lat: suggestion.routine.destination_lat, lon: suggestion.routine.destination_lon };
    cancelMapSelection();

    // Use routine's duration_minutes if present; otherwise keep the current form duration
    let durationMs: number;
    if (suggestion.routine.duration_minutes) {
      durationMs = suggestion.routine.duration_minutes * 60_000;
    } else {
      const currentArrivalMs = new Date(localInputToUtcIso(form.arrivalAt)).getTime();
      const currentExitMs = new Date(localInputToUtcIso(form.exitAt)).getTime();
      durationMs = Math.max(currentExitMs - currentArrivalMs, 60 * 60_000);
    }

    const departureWhen = suggestion.when;
    const arrivalWhen = departureWhen; // placeholder until ETA is resolved
    const exitAt = toLocalInput(new Date(new Date(localInputToUtcIso(arrivalWhen)).getTime() + durationMs));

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
      // Fix: use != null to preserve explicit zero budget (truthy check would drop 0)
      ...(suggestion.routine.max_budget_agorot != null
        ? { maxPrice: String(Math.round(suggestion.routine.max_budget_agorot / 100)) }
        : {}),
    }));
  }

  async function runSearch(
    target: { lat: number; lon: number },
    departureLocal: string,
    arrivalLocal: string,
    exitLocal: string,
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

    const serial = ++searchSerialRef.current;

    setBusy(true);
    setError(null);
    setSelected(null);

    const startAt = localInputToUtcIso(arrivalLocal);
    const endAt = localInputToUtcIso(exitLocal);
    const departureAt = localInputToUtcIso(departureLocal);

    const shouldSearchLots = parkingKind === "public" || parkingKind === "both";
    const shouldSearchListings = parkingKind === "private" || parkingKind === "both";

    const durationMinutes = Math.ceil((exitMs - arrivalMs) / 60_000);
    const maxTotalAgorot = form.maxPrice !== "" ? Math.round(Number(form.maxPrice) * 100) : null;

    const [lotsRes, listingsRes] = await Promise.allSettled([
      shouldSearchLots
        ? lotsApi.searchV2({
            destination: { lat: target.lat, lon: target.lon },
            origin: originCoords ?? undefined,
            departure_at: departureAt,
            arrival_at: form.arrivalIsManual ? startAt : undefined,
            exit_at: endAt,
            duration_minutes: durationMinutes,
            radius_m: form.radiusM,
            max_total_agorot: maxTotalAgorot,
            parking_kind: parkingKind === "both" ? "public" : parkingKind,
            routing_enabled: originCoords !== null,
          })
        : Promise.resolve({ recommendations: [], v2Degradations: [], total_candidates: 0, shortlisted: 0, routing_active: false, generated_at: "", constraint_messages: [], degradation_messages: [] }),
      shouldSearchListings
        ? marketplaceApi.searchListings({
            lat: target.lat,
            lon: target.lon,
            radius_m: form.radiusM,
            vehicle_type: "car" as const,
            start_at: startAt,
            end_at: endAt,
            ...(form.maxPrice !== "" ? { max_price: Number(form.maxPrice) } : {}),
          })
        : Promise.resolve(null as ListingSearchItem[] | null),
    ]);

    // Discard stale responses.
    if (searchSerialRef.current !== serial) return;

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

    const v2Response = lotsRes.status === "fulfilled" ? lotsRes.value : null;
    setResults({
      recommendations: v2Response ? v2Response.recommendations : null,
      v2Degradations: v2Response ? [...v2Response.degradation_messages, ...v2Response.constraint_messages] : [],
      listings: listingsRes.status === "fulfilled" ? listingsRes.value : null,
      startAt,
      endAt,
      parkingKind,
      lotsFailed,
      listingsFailed,
    });
  }

  const markers: MapMarker[] = [
    ...(results?.recommendations ?? []).map((r) => ({
      id: `lot:${r.lot_id}`,
      lat: r.lat,
      lon: r.lon,
      kind: r.availability.tier,
      label: r.name,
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
          <div className="row">
            <button type="button" className="secondary" onClick={() => startMapSelection("destination")}>
              {he.search.chooseDestinationOnMap}
            </button>
            <button
              type="button"
              className="secondary"
              onClick={swapOriginDest}
              disabled={!confirmedDest}
              aria-label={he.search.swapOriginDest}
              title={he.search.swapOriginDest}
            >
              &#x21C5;
            </button>
          </div>
          {/* ETA calculation */}
          <div className="row">
            <button type="button" className="secondary" onClick={() => void calculateArrival()} disabled={routeBusy}>
              {routeBusy ? he.common.loading : he.search.calculateArrival}
            </button>
          </div>
          {routeError && <p className="error" role="status">{routeError}</p>}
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
          </div>
          {/* Budget */}
          <label>
            {he.search.maxPrice}
            <input
              type="number"
              min="0"
              step="1"
              value={form.maxPrice}
              placeholder={he.search.noLimit}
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
              {results.lotsFailed ? he.search.v2Failed : he.search.partialListings}
            </p>
          )}
          {results.v2Degradations.length > 0 && (
            <ul className="degradations muted small" aria-label={he.search.searchNotes}>
              {results.v2Degradations.map((msg, i) => (
                <li key={i}>{msg}</li>
              ))}
            </ul>
          )}
          {results.parkingKind !== "private" && results.recommendations !== null && (
            <section>
              <h2>{he.search.topLotsHeading}</h2>
              {results.recommendations.length === 0 && (
                <p className="muted">{he.search.noRecommendations}</p>
              )}
              <div className="cards">
                {results.recommendations.slice(0, 3).map((r, i) => (
                  <RecommendedLotCard
                    key={r.lot_id}
                    lot={r}
                    rank={i + 1}
                    selected={selected === `lot:${r.lot_id}`}
                    onSelect={() => setSelected(`lot:${r.lot_id}`)}
                    comparing={compareIds.includes(r.lot_id)}
                    compareDisabled={compareIds.length >= 3}
                    onToggleCompare={() =>
                      setCompareIds((ids) =>
                        ids.includes(r.lot_id)
                          ? ids.filter((id) => id !== r.lot_id)
                          : ids.length < 3 ? [...ids, r.lot_id] : ids,
                      )
                    }
                  />
                ))}
              </div>
              {compareIds.length >= 2 && (
                <LotComparePanel
                  lots={results.recommendations.filter((r) => compareIds.includes(r.lot_id))}
                  onClose={() => setCompareIds([])}
                />
              )}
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
