import { useEffect, useId, useState } from "react";
import { he } from "../i18n/he";
import { filterPlaces } from "../lib/places";

export interface AddressInputProps {
  value: string;
  onChange: (label: string, coords: { lat: number; lon: number } | null) => void;
  placeholder?: string;
}

// Free-text destination field with a suggestion dropdown built from the curated PLACES list.
// Coordinates are only reported when the user picks a suggestion; typing or clearing reports null.
export function AddressInput({ value, onChange, placeholder }: AddressInputProps) {
  const [text, setText] = useState(value);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const listId = useId();

  // Follow external changes to the value prop (e.g. the parent resets the field).
  useEffect(() => {
    setText(value);
  }, [value]);

  const suggestions = open ? filterPlaces(text) : [];
  const expanded = suggestions.length > 0;

  function handleChange(next: string) {
    setText(next);
    setOpen(true);
    setActive(-1);
    onChange(next, null);
  }

  function handleSelect(name: string, lat: number, lon: number) {
    setText(name);
    setOpen(false);
    setActive(-1);
    onChange(name, { lat, lon });
  }

  return (
    <div className="address-input">
      <input
        type="text"
        role="combobox"
        aria-autocomplete="list"
        aria-expanded={expanded}
        aria-controls={listId}
        placeholder={placeholder ?? he.search.addressPlaceholder}
        value={text}
        onChange={(e) => handleChange(e.target.value)}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onKeyDown={(e) => {
          if (e.key === "Escape") {
            setOpen(false);
            setActive(-1);
          } else if (e.key === "ArrowDown" && suggestions.length > 0) {
            e.preventDefault();
            setActive((index) => Math.min(index + 1, suggestions.length - 1));
          } else if (e.key === "ArrowUp" && suggestions.length > 0) {
            e.preventDefault();
            setActive((index) => Math.max(index - 1, 0));
          } else if (e.key === "Enter" && active >= 0) {
            e.preventDefault();
            const place = suggestions[active];
            handleSelect(place.name, place.lat, place.lon);
          }
        }}
      />
      {expanded && (
        <ul id={listId} role="listbox" className="address-input__options">
          {suggestions.map((place) => (
            <li
              key={place.id}
              role="option"
              aria-selected={suggestions.indexOf(place) === active}
              id={`${listId}-${place.id}`}
              style={suggestions.indexOf(place) === active ? { background: "var(--primary-soft)" } : undefined}
              // Keep focus in the input so the blur handler does not close the list first.
              onMouseDown={(e) => e.preventDefault()}
              onClick={() => handleSelect(place.name, place.lat, place.lon)}
            >
              {place.name}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
