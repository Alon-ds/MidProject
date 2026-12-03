import { useEffect, useState } from "react";
import { errorMessage } from "../api/client";
import { savedLocationsApi } from "../api/services";
import { he } from "../i18n/he";
import { filterPlaces } from "../lib/places";
import {
  newLocationKey,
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
  const [locations, setLocations] = useState<SavedLocation[]>([]);
  const [editing, setEditing] = useState<EditState | null>(null);
  const [confirmDeleteKey, setConfirmDeleteKey] = useState<string | null>(null);
  const [suggestions, setSuggestions] = useState<ReturnType<typeof filterPlaces>>([]);
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    savedLocationsApi
      .list()
      .then((items) => {
        if (!cancelled) setLocations(items.map(({ key, name, address, lat, lon }) => ({ key, name, address, lat, lon })));
      })
      .catch((err) => !cancelled && setLoadError(errorMessage(err)));
    return () => { cancelled = true; };
  }, []);

  function reload() {
    void savedLocationsApi.list().then((items) => {
      setLocations(items.map(({ key, name, address, lat, lon }) => ({ key, name, address, lat, lon })));
    }).catch((err) => setLoadError(errorMessage(err)));
    onChange?.();
  }

  function startEdit(loc: SavedLocation) {
    setEditing({ key: loc.key, name: loc.name, address: loc.address, lat: loc.lat, lon: loc.lon });
    setConfirmDeleteKey(null);
    setSuggestions([]);
  }

  function startAdd() {
    setEditing(emptyEdit(newLocationKey(), ""));
    setSuggestions([]);
  }

  function handleAddressChange(text: string) {
    if (!editing) return;
    setEditing({ ...editing, address: text, lat: null, lon: null });
    setSuggestions(filterPlaces(text));
  }

  function handleSelectSuggestion(name: string, lat: number, lon: number) {
    if (!editing) return;
    setEditing({ ...editing, address: name, lat, lon });
    setSuggestions([]);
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
    setSuggestions([]);
  }

  async function saveEdit() {
    if (!editing || editing.lat === null || editing.lon === null) return;
    const payload = { key: editing.key, name: editing.name.trim() || editing.address, lat: editing.lat, lon: editing.lon, address: editing.address };
    try {
      await savedLocationsApi.create(payload);
      setEditing(null);
      reload();
    } catch (err) {
      setLoadError(errorMessage(err));
    }
  }

  async function confirmAndDelete(key: string) {
    const location = locations.find((item) => item.key === key);
    if (!location) return;
    try {
      const serverLocations = await savedLocationsApi.list();
      const serverLocation = serverLocations.find((item) => item.key === key);
      if (serverLocation) await savedLocationsApi.remove(serverLocation.id);
    } catch (err) {
      setLoadError(errorMessage(err));
      return;
    }
    setConfirmDeleteKey(null);
    if (editing?.key === key) setEditing(null);
    reload();
  }

  const isAddingHome = !locations.some((l) => l.key === "home");
  const isAddingWork = !locations.some((l) => l.key === "work");

  return (
    <section className="card stack" aria-labelledby="saved-locations-heading">
      <h2 id="saved-locations-heading">{t.title}</h2>
      {loadError && <p className="error" role="alert">{loadError}</p>}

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
            <div className="address-input">
              <input
                value={editing.address}
                onChange={(e) => handleAddressChange(e.target.value)}
                placeholder={t.addressLabel}
                aria-autocomplete="list"
                aria-label={t.addressLabel}
              />
              {suggestions.length > 0 && (
                <ul className="address-suggestions" role="listbox">
                  {suggestions.map((p) => (
                    <li
                      key={p.id}
                      role="option"
                      aria-selected={false}
                      onMouseDown={() => handleSelectSuggestion(p.name, p.lat, p.lon)}
                    >
                      {p.name}
                    </li>
                  ))}
                </ul>
              )}
            </div>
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
