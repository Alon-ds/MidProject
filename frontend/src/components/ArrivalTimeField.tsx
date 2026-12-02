import { he } from "../i18n/he";

export interface ArrivalTimeFieldProps {
  departureAt: string; // datetime-local value
  arrivalAt: string; // datetime-local value
  arrivalIsManual: boolean;
  exitAt: string; // datetime-local value
  onDepartureChange: (v: string) => void;
  onArrivalChange: (v: string, isManual: boolean) => void;
  onExitChange: (v: string) => void;
  // Auto-ETA from NavigationEta; null = loading/unavailable. Intentionally NOT
  // consumed here: the parent owns the auto-calculated arrivalAt value. While
  // arrivalIsManual is true, the parent must not overwrite arrivalAt from this.
  etaSeconds?: number | null;
}

// Departure, arrival and exit times for the search form.
// The arrival field is controlled by `arrivalAt`. Typing in it marks the value as
// manual; "restore auto" clears the manual flag. This component never computes an
// ETA itself, so an auto-ETA update cannot overwrite a manual arrival.
export function ArrivalTimeField({
  departureAt,
  arrivalAt,
  arrivalIsManual,
  exitAt,
  onDepartureChange,
  onArrivalChange,
  onExitChange,
}: ArrivalTimeFieldProps) {
  return (
    <div className="arrival-time-field">
      <label>
        <span>{he.arrivalTime.departure}</span>
        <input
          type="datetime-local"
          value={departureAt}
          onChange={(e) => onDepartureChange(e.target.value)}
        />
      </label>

      <label>
        <span>{he.arrivalTime.arrival}</span>
        <input
          type="datetime-local"
          value={arrivalAt}
          onChange={(e) => onArrivalChange(e.target.value, true)}
        />
      </label>
      {arrivalIsManual ? (
        <div className="arrival-time-field__manual">
          <span data-testid="arrival-manual-hint">{he.arrivalTime.manualOverride}</span>{" "}
          <button type="button" onClick={() => onArrivalChange(arrivalAt, false)}>
            {he.arrivalTime.restoreAuto}
          </button>
        </div>
      ) : (
        <span data-testid="arrival-hint">{he.arrivalTime.autoHint}</span>
      )}

      <label>
        <span>{he.arrivalTime.exit}</span>
        <input type="datetime-local" value={exitAt} onChange={(e) => onExitChange(e.target.value)} />
      </label>
    </div>
  );
}
