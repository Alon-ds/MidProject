import { he } from "../i18n/he";

export interface ArrivalTimeFieldProps {
  departureAt: string; // datetime-local value
  arrivalAt: string; // datetime-local value
  arrivalIsManual: boolean;
  exitTimeFixed: boolean;
  exitAt: string; // datetime-local value
  durationMinutes: number;
  onDepartureChange: (v: string) => void;
  onArrivalChange: (v: string, isManual: boolean) => void;
  onExitChange: (v: string) => void;
  onDurationChange: (minutes: number) => void;
  onExitTimeModeChange: (fixed: boolean) => void;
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
  exitTimeFixed,
  exitAt,
  durationMinutes,
  onDepartureChange,
  onArrivalChange,
  onExitChange,
  onDurationChange,
  onExitTimeModeChange,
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

      <div className="row" style={{ alignItems: "center", gap: "0.75rem" }}>
        <label style={{ flex: "0 0 auto" }}>
          <input
            type="radio"
            name="exitTimeMode"
            checked={!exitTimeFixed}
            onChange={() => onExitTimeModeChange(false)}
          />
          {" "}{he.search.useDuration}
        </label>
        <label style={{ flex: "0 0 auto" }}>
          <input
            type="radio"
            name="exitTimeMode"
            checked={exitTimeFixed}
            onChange={() => onExitTimeModeChange(true)}
          />
          {" "}{he.search.useFixedExit}
        </label>
      </div>

      {exitTimeFixed ? (
        <label>
          <span>{he.search.fixedExitTime}</span>
          <input
            type="datetime-local"
            value={exitAt}
            aria-invalid={!!(exitAt && arrivalAt && exitAt <= arrivalAt) || undefined}
            onChange={(e) => onExitChange(e.target.value)}
          />
          {exitAt && arrivalAt && exitAt <= arrivalAt && (
            <span className="error-inline">{he.search.exitTimeBeforeArrival}</span>
          )}
        </label>
      ) : (
        <label>
          <span>{he.search.parkingDuration}</span>
          <input
            type="number"
            min="15"
            max="1440"
            step="15"
            value={durationMinutes}
            onChange={(e) => onDurationChange(Number(e.target.value))}
          />
        </label>
      )}
    </div>
  );
}
