import { useState } from "react";
import type { FormEvent } from "react";
import { errorMessage } from "../api/client";
import { routinesApi } from "../api/services";
import { he } from "../i18n/he";
import { PLACES } from "../lib/places";
import { routineDestinationName } from "../lib/suggestion";
import type { Routine } from "../types";

const CUSTOM = "custom";

interface Props {
  routines: Routine[];
  onChange: (routines: Routine[]) => void;
  /** A point the user clicked on the search map, offered as a destination. */
  picked: { lat: number; lon: number } | null;
  loadError?: string | null;
}

/** Minimal routine management: list, add (place or map point, day, time) and delete. */
export function RoutinesPanel({ routines, onChange, picked, loadError }: Props) {
  const [placeId, setPlaceId] = useState(PLACES[0].id);
  const [day, setDay] = useState("0");
  const [time, setTime] = useState("08:30");
  const [label, setLabel] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function add(e: FormEvent) {
    e.preventDefault();
    const place = PLACES.find((p) => p.id === placeId) ?? PLACES[0];
    const dest = placeId === CUSTOM && picked ? picked : { lat: place.lat, lon: place.lon };
    setBusy(true);
    setError(null);
    try {
      const created = await routinesApi.create({
        label: label.trim() || (placeId === CUSTOM ? "" : place.name),
        destination_lat: dest.lat,
        destination_lon: dest.lon,
        day_of_week: Number(day),
        departure_time: time,
      });
      onChange([...routines, created]);
      setLabel("");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function remove(r: Routine) {
    setError(null);
    try {
      await routinesApi.remove(r.id);
      onChange(routines.filter((x) => x.id !== r.id));
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  const sorted = [...routines].sort(
    (a, b) => a.day_of_week - b.day_of_week || a.departure_time.localeCompare(b.departure_time),
  );

  return (
    <section className="card stack" aria-labelledby="routines-heading">
      <h2 id="routines-heading">{he.routines.title}</h2>
      {loadError && <p className="error">{loadError}</p>}
      {sorted.length === 0 && !loadError && <p className="muted small">{he.routines.none}</p>}
      <ul className="plain">
        {sorted.map((r) => (
          <li className="routine-row" key={r.id} data-testid="routine-item">
            <span>
              {he.routines.days[r.day_of_week]} {he.routines.at}
              {r.departure_time.slice(0, 5)} · {routineDestinationName(r).replace(/^\u05dc/, "")}
            </span>
            <button type="button" className="link" onClick={() => void remove(r)}>
              {he.routines.remove}
            </button>
          </li>
        ))}
      </ul>
      <form className="stack" onSubmit={add}>
        <label>
          {he.routines.destination}
          <select value={placeId} onChange={(e) => setPlaceId(e.target.value)}>
            {PLACES.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
            {picked && <option value={CUSTOM}>{he.search.pickOnMap}</option>}
          </select>
        </label>
        <div className="row">
          <label>
            {he.routines.day}
            <select value={day} onChange={(e) => setDay(e.target.value)}>
              {he.routines.days.map((d, i) => (
                <option key={d} value={i}>
                  {d}
                </option>
              ))}
            </select>
          </label>
          <label>
            {he.routines.time}
            <input type="time" required value={time} onChange={(e) => setTime(e.target.value)} />
          </label>
        </div>
        <label>
          {he.routines.label}
          <input value={label} maxLength={60} onChange={(e) => setLabel(e.target.value)} />
        </label>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <button type="submit" className="secondary" disabled={busy}>
          {he.routines.add}
        </button>
      </form>
    </section>
  );
}
