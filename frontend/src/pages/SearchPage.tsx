import { useMemo, useState } from "react";
import type { FormEvent } from "react";
import { errorMessage } from "../api/client";
import { lotsApi, marketplaceApi } from "../api/services";
import { ListingCard } from "../components/ListingCard";
import { LotCard } from "../components/LotCard";
import { Map, MARKER_COLORS } from "../components/Map";
import type { MapMarker } from "../components/Map";
import { he } from "../i18n/he";
import { PLACES, TEL_AVIV_CENTER } from "../lib/places";
import { localInputToUtcIso, toLocalInput } from "../lib/time";
import type { ListingSearchItem, Lot } from "../types";

const CUSTOM = "custom";

interface Results {
  lots: Lot[] | null; // null = that request failed
  listings: ListingSearchItem[] | null;
  startAt: string;
  endAt: string;
}

export function SearchPage() {
  const [placeId, setPlaceId] = useState(PLACES[0].id);
  const [picked, setPicked] = useState<{ lat: number; lon: number } | null>(null);
  const [when, setWhen] = useState(() => toLocalInput(new Date(Date.now() + 30 * 60_000)));
  const [hours, setHours] = useState("2");
  const [maxPrice, setMaxPrice] = useState("");
  const [radius, setRadius] = useState("800");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [results, setResults] = useState<Results | null>(null);
  const [selected, setSelected] = useState<string | null>(null);

  const dest = useMemo(() => {
    if (placeId === CUSTOM && picked) return picked;
    const p = PLACES.find((x) => x.id === placeId) ?? PLACES[0];
    return { lat: p.lat, lon: p.lon };
  }, [placeId, picked]);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    const durationH = Number(hours);
    if (!(durationH > 0)) {
      setError(he.search.invalidRange);
      return;
    }
    setBusy(true);
    setError(null);
    setSelected(null);
    const startAt = localInputToUtcIso(when);
    const endAt = new Date(new Date(startAt).getTime() + durationH * 3600_000).toISOString();
    const base = { lat: dest.lat, lon: dest.lon, radius_m: Number(radius) };
    const [lotsRes, listingsRes] = await Promise.allSettled([
      lotsApi.search(base),
      marketplaceApi.searchListings({
        ...base,
        start_at: startAt,
        end_at: endAt,
        ...(maxPrice !== "" ? { max_price: Number(maxPrice) } : {}),
      }),
    ]);
    setBusy(false);
    if (lotsRes.status === "rejected" && listingsRes.status === "rejected") {
      setError(`${he.search.bothFailed} ${errorMessage(lotsRes.reason)}`);
      setResults(null);
      return;
    }
    const lots = lotsRes.status === "fulfilled" ? lotsRes.value.lots : null;
    setResults({
      lots,
      listings: listingsRes.status === "fulfilled" ? listingsRes.value : null,
      startAt,
      endAt,
    });
  }

  const markers: MapMarker[] = [
    ...(results?.lots ?? []).map((l) => ({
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
      <form className="card stack search-form" onSubmit={onSubmit}>
        <h1>{he.search.title}</h1>
        <label>
          {he.search.destination}
          <select value={placeId} onChange={(e) => setPlaceId(e.target.value)}>
            {PLACES.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
            {picked && <option value={CUSTOM}>{he.search.pickOnMap}</option>}
          </select>
        </label>
        <label>
          {he.search.date}
          <input type="datetime-local" required value={when} onChange={(e) => setWhen(e.target.value)} />
        </label>
        <div className="row">
          <label>
            {he.search.duration}
            <input type="number" min="0.5" step="0.5" required value={hours} onChange={(e) => setHours(e.target.value)} />
          </label>
          <label>
            {he.search.radius}
            <input type="number" min="100" max="5000" step="100" required value={radius} onChange={(e) => setRadius(e.target.value)} />
          </label>
          <label>
            {he.search.maxPrice}
            <input type="number" min="0" step="1" value={maxPrice} onChange={(e) => setMaxPrice(e.target.value)} />
          </label>
        </div>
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

      <div className="map-col">
        <Map
          center={dest ? [dest.lat, dest.lon] : TEL_AVIV_CENTER}
          markers={markers}
          pin={dest}
          selectedId={selected}
          onMarkerClick={setSelected}
          onMapClick={(lat, lon) => {
            setPicked({ lat, lon });
            setPlaceId(CUSTOM);
          }}
        />
        <ul className="legend" aria-label="מקרא">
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
          {(results.lots === null || results.listings === null) && (
            <p className="warning" role="alert">
              {results.lots === null ? he.search.partialLots : he.search.partialListings}
            </p>
          )}
          {results.lots !== null && (
            <section>
              <h2>{he.search.lotsHeading}</h2>
              {results.lots.length === 0 && <p className="muted">{he.search.noLots}</p>}
              <div className="cards">
                {results.lots.map((l) => (
                  <LotCard key={l.id} lot={l} selected={selected === `lot:${l.id}`} />
                ))}
              </div>
            </section>
          )}
          {results.listings !== null && (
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
