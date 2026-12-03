import { useState } from "react";
import type { FormEvent } from "react";
import { errorMessage } from "../api/client";
import { routinesApi } from "../api/services";
import { he } from "../i18n/he";
import { PLACES } from "../lib/places";
import { routineDestinationName } from "../lib/suggestion";
import type { Routine } from "../types";

const t = he.routines;
const CUSTOM = "custom";
interface EditState {
  id: string;
  label: string;
  placeId: string;
  customLat: number | null;
  customLon: number | null;
  day: string;
  time: string;
}

interface Props {
  routines: Routine[];
  onChange: (routines: Routine[]) => void;
  /** A point the user clicked on the search map, offered as a destination. */
  picked: { lat: number; lon: number } | null;
  loadError?: string | null;
}

export function RoutinesPanel({ routines, onChange, picked, loadError }: Props) {
  const [placeId, setPlaceId] = useState(PLACES[0].id);
  const [day, setDay] = useState("0");
  const [time, setTime] = useState("08:30");
  const [label, setLabel] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [editing, setEditing] = useState<EditState | null>(null);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  async function toggleDisabled(routine: Routine) {
    setBusy(true);
    setError(null);
    try {
      const updated = await routinesApi.update(routine.id, {
        label: routine.label,
        destination_lat: routine.destination_lat,
        destination_lon: routine.destination_lon,
        day_of_week: routine.day_of_week,
        departure_time: routine.departure_time.slice(0, 5),
        enabled: !routine.enabled,
      });
      onChange(routines.map((r) => (r.id === updated.id ? updated : r)));
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  function startEdit(r: Routine) {
    const knownPlace = PLACES.find(
      (p) => Math.abs(p.lat - r.destination_lat) < 0.001 && Math.abs(p.lon - r.destination_lon) < 0.001,
    );
    setEditing({
      id: r.id,
      label: r.label,
      placeId: knownPlace ? knownPlace.id : CUSTOM,
      customLat: knownPlace ? null : r.destination_lat,
      customLon: knownPlace ? null : r.destination_lon,
      day: String(r.day_of_week),
      time: r.departure_time.slice(0, 5),
    });
    setError(null);
  }

  async function saveEdit(e: FormEvent) {
    e.preventDefault();
    if (!editing) return;
    const place = PLACES.find((p) => p.id === editing.placeId);
    const dest =
      editing.placeId === CUSTOM && editing.customLat !== null && editing.customLon !== null
        ? { lat: editing.customLat, lon: editing.customLon }
        : place
          ? { lat: place.lat, lon: place.lon }
          : null;
    if (!dest) {
      setError(he.search.chooseSuggestedDestination);
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const updated = await routinesApi.update(editing.id, {
        label: editing.label.trim() || (place ? place.name : ""),
        destination_lat: dest.lat,
        destination_lon: dest.lon,
        day_of_week: Number(editing.day),
        departure_time: editing.time,
        enabled: routines.find((r) => r.id === editing.id)?.enabled ?? true,
      });
      onChange(routines.map((r) => (r.id === updated.id ? updated : r)));
      setEditing(null);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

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
        enabled: true,
      });
      onChange([...routines, created]);
      setLabel("");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function duplicate(r: Routine) {
    setBusy(true);
    setError(null);
    try {
      const created = await routinesApi.create({
        label: r.label ? `${r.label}${t.duplicateSuffix}` : "",
        destination_lat: r.destination_lat,
        destination_lon: r.destination_lon,
        day_of_week: r.day_of_week,
        departure_time: r.departure_time.slice(0, 5),
        enabled: r.enabled,
      });
      onChange([...routines, created]);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  async function remove(id: string) {
    setError(null);
    setConfirmDeleteId(null);
    try {
      await routinesApi.remove(id);
      onChange(routines.filter((x) => x.id !== id));
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  const sorted = [...routines].sort(
    (a, b) => a.day_of_week - b.day_of_week || a.departure_time.localeCompare(b.departure_time),
  );

  return (
    <section className="card stack" aria-labelledby="routines-heading">
      <h2 id="routines-heading">{t.title}</h2>
      {loadError && <p className="error">{loadError}</p>}
      {sorted.length === 0 && !loadError && <p className="muted small">{t.none}</p>}
      <ul className="plain">
        {sorted.map((r) => {
          const isDisabled = !r.enabled;
          return (
            <li
              className="routine-row"
              key={r.id}
              data-testid="routine-item"
              style={isDisabled ? { opacity: 0.5 } : undefined}
            >
              <span>
                <strong>{r.label || routineDestinationName(r).replace(/^ל/, "")}</strong>
                {" · "}
                {t.days[r.day_of_week]} {t.at}
                {r.departure_time.slice(0, 5)}
                {isDisabled && (
                  <span className="badge sample" style={{ marginRight: "0.4rem" }}>{t.disabled}</span>
                )}
              </span>
              <div className="booking-actions">
                <button type="button" className="link" onClick={() => startEdit(r)}>
                  {t.edit}
                </button>
                <button type="button" className="link" onClick={() => void duplicate(r)} disabled={busy}>
                  {t.duplicate}
                </button>
                <button type="button" className="link" onClick={() => void toggleDisabled(r)} disabled={busy}>
                  {isDisabled ? t.enable : t.disable}
                </button>
                {confirmDeleteId === r.id ? (
                  <>
                    <button type="button" className="danger" onClick={() => void remove(r.id)}>
                      {t.confirmDelete}
                    </button>
                    <button type="button" className="secondary" onClick={() => setConfirmDeleteId(null)}>
                      {t.cancel}
                    </button>
                  </>
                ) : (
                  <button type="button" className="link" onClick={() => setConfirmDeleteId(r.id)}>
                    {t.remove}
                  </button>
                )}
              </div>
            </li>
          );
        })}
      </ul>

      {editing && (
        <form className="card stack" onSubmit={saveEdit} aria-label={t.edit}>
          <h3>{t.edit}</h3>
          <label>
            {t.label}
            <input
              value={editing.label}
              maxLength={60}
              onChange={(e) => setEditing({ ...editing, label: e.target.value })}
            />
          </label>
          <label>
            {t.destination}
            <select
              value={editing.placeId}
              onChange={(e) => setEditing({ ...editing, placeId: e.target.value })}
            >
              {PLACES.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
              {editing.placeId === CUSTOM && (
                <option value={CUSTOM}>{he.search.pickOnMap}</option>
              )}
            </select>
          </label>
          <div className="row">
            <label>
              {t.day}
              <select
                value={editing.day}
                onChange={(e) => setEditing({ ...editing, day: e.target.value })}
              >
                {t.days.map((d, i) => (
                  <option key={d} value={i}>
                    {d}
                  </option>
                ))}
              </select>
            </label>
            <label>
              {t.time}
              <input
                type="time"
                required
                value={editing.time}
                onChange={(e) => setEditing({ ...editing, time: e.target.value })}
              />
            </label>
          </div>
          <div className="booking-actions">
            <button type="submit" disabled={busy}>
              {t.saveChanges}
            </button>
            <button type="button" className="secondary" onClick={() => setEditing(null)}>
              {t.cancel}
            </button>
          </div>
        </form>
      )}

      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}

      <form className="stack" onSubmit={add}>
        <h3>{t.add}</h3>
        <label>
          {t.label}
          <input value={label} maxLength={60} onChange={(e) => setLabel(e.target.value)} />
        </label>
        <label>
          {t.destination}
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
            {t.day}
            <select value={day} onChange={(e) => setDay(e.target.value)}>
              {t.days.map((d, i) => (
                <option key={d} value={i}>
                  {d}
                </option>
              ))}
            </select>
          </label>
          <label>
            {t.time}
            <input type="time" required value={time} onChange={(e) => setTime(e.target.value)} />
          </label>
        </div>
        <button type="submit" className="secondary" disabled={busy}>
          {t.add}
        </button>
      </form>
    </section>
  );
}
