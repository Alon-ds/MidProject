import { useState } from "react";
import { he } from "../i18n/he";
import { AddressInput } from "./AddressInput";
import {
  deleteSavedLocation,
  listSavedLocations,
  newLocationKey,
  upsertSavedLocation,
} from "../lib/savedLocations";
import type { SavedLocation } from "../lib/savedLocations";

const t = he.savedLocations;

interface EditState {
  key: string;
  name: string;
  address: string;
  lat: number | null;
  lon: number | null;
}

function emptyEdit(key: string, name: string): EditState {
  return { key, name, address: "", lat: null, lon: null };
}

interface Props {
  /** If provided, used to seed the address when creating a new location from a map point */
  mapPinOffer?: { lat: number; lon: number } | null;
  onMapPinAccepted?: () => void;
  onChange?: () => void;
}

export function SavedLocationsPanel({ mapPinOffer, onMapPinAccepted, onChange }: Props) {
  const [locations, setLocations] = useState<SavedLocation[]>(() => listSavedLocations());
  const [editing, setEditing] = useState<EditState | null>(null);
  const [confirmDeleteKey, setConfirmDeleteKey] = useState<string | null>(null);

  function reload() {
    setLocations(listSavedLocations());
    onChange?.();
  }

  function startEdit(loc: SavedLocation) {
    setEditing({ key: loc.key, name: loc.name, address: loc.address, lat: loc.lat, lon: loc.lon });
    setConfirmDeleteKey(null);
  }

  function startAdd() {
    setEditing(emptyEdit(newLocationKey(), ""));
  }

  function acceptMapPin() {
    if (!editing || !mapPinOffer) return;
    setEditing({
      ...editing,
      address: `${mapPinOffer.lat.toFixed(5)}, ${mapPinOffer.lon.toFixed(5)}`,
      lat: mapPinOffer.lat,
      lon: mapPinOffer.lon,
    });
    onMapPinAccepted?.();
  }

  function saveEdit() {
    if (!editing || editing.lat === null || editing.lon === null) return;
    upsertSavedLocation({
      key: editing.key,
      name: editing.name.trim() || editing.address,
      lat: editing.lat,
      lon: editing.lon,
      address: editing.address,
    });
    setEditing(null);
    reload();
  }

  function confirmAndDelete(key: string) {
    deleteSavedLocation(key);
    setConfirmDeleteKey(null);
    if (editing?.key === key) setEditing(null);
    reload();
  }

  const isAddingHome = !locations.some((l) => l.key === "home");
  const isAddingWork = !locations.some((l) => l.key === "work");

  return (
    <section className="card stack" aria-labelledby="saved-locations-heading">
      <h2 id="saved-locations-heading">{t.title}</h2>
      <p className="caption muted">{t.storedLocally}</p>

      <ul className="plain" aria-label={t.title}>
        {locations.map((loc) => (
          <li key={loc.key} className="routine-row" data-testid={`saved-location-${loc.key}`}>
            <span>
              <strong>{loc.name}</strong>
              {loc.address && loc.address !== loc.name && (
                <span className="muted small"> · {loc.address}</span>
              )}
            </span>
            <div className="booking-actions">
              <button type="button" className="link" onClick={() => startEdit(loc)}>
                {t.editAddress}
              </button>
              {confirmDeleteKey === loc.key ? (
                <>
                  <button
                    type="button"
                    className="danger"
                    onClick={() => confirmAndDelete(loc.key)}
                  >
                    {t.confirmDelete}
                  </button>
                  <button type="button" className="secondary" onClick={() => setConfirmDeleteKey(null)}>
                    {t.cancel}
                  </button>
                </>
              ) : (
                <button
                  type="button"
                  className="link"
                  onClick={() => setConfirmDeleteKey(loc.key)}
                >
                  {t.deletePlace}
                </button>
              )}
            </div>
          </li>
        ))}
      </ul>

      <div className="booking-actions">
        {isAddingHome && (
          <button
            type="button"
            className="secondary"
            onClick={() => setEditing({ key: "home", name: t.home, address: "", lat: null, lon: null })}
          >
            + {t.home}
          </button>
        )}
        {isAddingWork && (
          <button
            type="button"
            className="secondary"
            onClick={() => setEditing({ key: "work", name: t.work, address: "", lat: null, lon: null })}
          >
            + {t.work}
          </button>
        )}
        <button type="button" className="secondary" onClick={startAdd}>
          {t.addPlace}
        </button>
      </div>

      {editing && (
        <div className="card stack" role="form" aria-label={t.editAddress}>
          <h3>{editing.key === "home" ? t.home : editing.key === "work" ? t.work : t.addPlace}</h3>
          <label>
            {t.nameLabel}
            <input
              value={editing.name}
              onChange={(e) => setEditing({ ...editing, name: e.target.value })}
            />
          </label>
          <label>
            {t.addressLabel}
            <AddressInput
              value={editing.address}
              ariaLabel={t.addressLabel}
              placeholder={t.addressLabel}
              onChange={(address, coords) => setEditing({
                ...editing,
                address,
                lat: coords?.lat ?? null,
                lon: coords?.lon ?? null,
              })}
            />
          </label>
          {mapPinOffer && (
            <button type="button" className="secondary" onClick={acceptMapPin}>
              {t.setFromMap}
            </button>
          )}
          {editing.lat === null && editing.address.length > 0 && (
            <p className="error-inline">{t.addressLabel} — {he.search.chooseSuggestedDestination}</p>
          )}
          <div className="booking-actions">
            <button
              type="button"
              disabled={editing.lat === null || !editing.address}
              onClick={saveEdit}
            >
              {t.saveChanges}
            </button>
            <button type="button" className="secondary" onClick={() => setEditing(null)}>
              {t.cancel}
            </button>
          </div>
        </div>
      )}
    </section>
  );
}
