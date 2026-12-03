import { useEffect, useMemo, useState } from "react";
import type { FormEvent } from "react";
import { errorMessage } from "../api/client";
import { lotsApi, marketplaceApi, routinesApi } from "../api/services";
import { AddressInput } from "../components/AddressInput";
import { ArrivalTimeField } from "../components/ArrivalTimeField";
import { ListingCard } from "../components/ListingCard";
import { LotCard } from "../components/LotCard";
import { OriginSelector } from "../components/OriginSelector";
import type { OriginCoords } from "../components/OriginSelector";
import { Map, MARKER_COLORS } from "../components/Map";
import type { MapMarker } from "../components/Map";
import { he } from "../i18n/he";
import { TEL_AVIV_CENTER } from "../lib/places";
import { todaySuggestion } from "../lib/suggestion";
import { localInputToUtcIso, toLocalInput } from "../lib/time";
import type { ListingSearchItem, Lot, ParkingKind, Routine, SearchFormState, VehicleType } from "../types";

function loadDisabledRoutineIds(): Set<string> {
  try {
    const raw = localStorage.getItem("j4p_disabled_routines");
    return new Set(raw ? (JSON.parse(raw) as string[]) : []);
  } catch {
    return new Set();
  }
}

interface Results {
  lots: Lot[] | null; // null = that request failed
  listings: ListingSearchItem[] | null;
  startAt: string;
  endAt: string;
  parkingKind: ParkingKind;
  lotsFailed: boolean;
  listingsFailed: boolean;
}

function initialFormState(): SearchFormState {
  const departureAt = toLocalInput(new Date(Date.now() + 30 * 60_000));
  const exitAt = toLocalInput(new Date(Date.now() + 30 * 60_000 + 2 * 3600_000));
  return {
    destinationLabel: "",
    destinationLat: null,
    destinationLon: null,
    departureAt,
    arrivalAt: departureAt,
    arrivalIsManual: false,
    exitAt,
    radiusM: 800,
    maxPrice: "",
    vehicleType: "car",
    parkingKind: "both",
  };
}

/** Only an explicit selection mode can change a confirmed location. */
type MapPinTarget = "origin" | "destination";

export function SearchPage() {
  const [form, setForm] = useState<SearchFormState>(initialFormState);
  const [origin, setOrigin] = useState<OriginCoords | null>(null);
  const [mapPinTarget, setMapPinTarget] = useState<MapPinTarget | null>(null);
  const [pendingPin, setPendingPin] = useState<{ lat: number; lon: number } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [results, setResults] = useState<Results | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [routines, setRoutines] = useState<Routine[]>([]);

  // Proactive suggestion: needs the saved routines as soon as the page opens.
  useEffect(() => {
    let cancelled = false;
    routinesApi
      .list()
      .then((r) => !cancelled && setRoutines(r))
      .catch(() => { /* suggestion silently absent on error; routines managed on /routines */ });
    return () => {
      cancelled = true;
    };
  }, []);
  const suggestion = useMemo(() => {
    const disabled = loadDisabledRoutineIds();
    return todaySuggestion(routines.filter((r) => !disabled.has(r.id)));
  }, [routines]);

  const dest = useMemo(() => {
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

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!dest || mapPinTarget !== null) {
      setError(he.search.chooseSuggestedDestination);
      return;
    }
    void runSearch(dest, form.arrivalAt, form.exitAt, form.vehicleType, form.parkingKind);
  }

  function applySuggestion() {
    if (!suggestion || busy) return;
    const target = { lat: suggestion.routine.destination_lat, lon: suggestion.routine.destination_lon };
    cancelMapSelection();
    // Preserve the existing parking duration; bump exitAt if the suggestion arrival falls
    // at or after the current exit time (stale-closure guard: compute new exitAt here rather
    // than relying on the form state read inside runSearch's closure).
    const oldDurationMs = Math.max(
      new Date(localInputToUtcIso(form.exitAt)).getTime() -
        new Date(localInputToUtcIso(form.departureAt)).getTime(),
      2 * 3600_000,
    );
    const newExitAt = toLocalInput(
      new Date(new Date(localInputToUtcIso(suggestion.when)).getTime() + oldDurationMs),
    );
    setForm((f) => ({
      ...f,
      destinationLabel: suggestion.destinationName,
      destinationLat: target.lat,
      destinationLon: target.lon,
      departureAt: suggestion.when,
      arrivalAt: suggestion.when,
      arrivalIsManual: false,
      exitAt: newExitAt,
    }));
    void runSearch(target, suggestion.when, newExitAt, form.vehicleType, form.parkingKind);
  }

  async function runSearch(
    target: { lat: number; lon: number },
    arrivalLocal: string,
    exitLocal: string,
    vehicleType: VehicleType,
    parkingKind: ParkingKind,
  ) {
    // Validate exit time is after arrival time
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
    setBusy(false);
    const lotsFailed = shouldSearchLots && lotsRes.status === "rejected";
    const listingsFailed = shouldSearchListings && listingsRes.status === "rejected";
    if ((!shouldSearchLots || lotsFailed) && (!shouldSearchListings || listingsFailed)) {
      const reason = lotsRes.status === "rejected" ? lotsRes.reason : listingsRes.status === "rejected" ? listingsRes.reason : undefined;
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
          <button type="button" onClick={applySuggestion} disabled={busy}>
            {he.search.suggestion.action}
          </button>
        </div>
      )}
      <form className="card stack search-form" onSubmit={onSubmit}>
        <h1>{he.search.title}</h1>
        {/* Field 2: Origin */}
        <OriginSelector
          value={origin}
          onChange={(o) => {
            setOrigin(o);
            if (mapPinTarget === "origin") cancelMapSelection();
          }}
          onChooseMap={() => startMapSelection("origin")}
          mapPicking={mapPinTarget === "origin"}
        />
        {/* Field 3: Destination */}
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
        {/* Fields 4–6: Departure, Arrival, Exit */}
        <ArrivalTimeField
          departureAt={form.departureAt}
          arrivalAt={form.arrivalAt}
          arrivalIsManual={form.arrivalIsManual}
          exitAt={form.exitAt}
          onDepartureChange={(v) =>
            setForm((f) => ({
              ...f,
              departureAt: v,
              arrivalAt: f.arrivalIsManual ? f.arrivalAt : v,
            }))
          }
          onArrivalChange={(v, isManual) =>
            setForm((f) => ({
              ...f,
              arrivalAt: isManual ? v : f.departureAt,
              arrivalIsManual: isManual,
            }))
          }
          onExitChange={(v) => setForm((f) => ({ ...f, exitAt: v }))}
        />
        {/* Fields 7–9: Radius, Budget, Parking type */}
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
        {/* Field 7: Radius — slider + numeric */}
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
        {/* Field 8: Maximum budget */}
        <label>
          {he.search.maxPrice}
          <input
            type="number"
            min="0"
            step="1"
            value={form.maxPrice}
            placeholder="\u05dc\u05dc\u05d0 \u05d4\u05d2\u05d1\u05dc\u05d4"
            onChange={(e) => setForm((f) => ({ ...f, maxPrice: e.target.value }))}
          />
        </label>
        <button type="submit" disabled={busy}>
          {busy ? he.search.searching : he.search.submit}
        </button>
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
          center={dest ? [dest.lat, dest.lon] : TEL_AVIV_CENTER}
          markers={markers}
          pin={dest}
          originPin={origin}
          pendingPin={pendingPin}
          selectedId={selected}
          onMarkerClick={setSelected}
          onMapClick={(lat, lon) => {
            if (mapPinTarget) setPendingPin({ lat, lon });
          }}
        />
        <ul className="legend" aria-label="\u05de\u05e7\u05e8\u05d0">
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
