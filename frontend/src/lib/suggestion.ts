import { he } from "../i18n/he";
import type { Routine } from "../types";
import { PLACES } from "./places";
import { jerusalemWeekday, toLocalInput } from "./time";

export interface Suggestion {
  routine: Routine;
  /** "YYYY-MM-DDTHH:mm" departure today, Jerusalem wall clock (datetime-local value). */
  when: string;
  time: string;
  destinationName: string;
}

const NEAR_DEG = 0.0015; // ~150 m: a routine saved from the places list matches that place

/** Human name of a routine destination: its label, else a matching known place, else generic. */
export function routineDestinationName(r: Routine): string {
  if (r.label.trim()) return `\u05dc${r.label.trim()}`;
  const place = PLACES.find(
    (p) => Math.abs(p.lat - r.destination_lat) < NEAR_DEG && Math.abs(p.lon - r.destination_lon) < NEAR_DEG,
  );
  return place ? `\u05dc${place.name}` : he.search.suggestion.defaultDest;
}

/**
 * Whether a routine matches today's weekday.
 * Uses days_of_week (v2) when present, falls back to day_of_week (legacy).
 */
function matchesToday(r: Routine, today: number): boolean {
  if (r.days_of_week && r.days_of_week.length > 0) {
    return r.days_of_week.includes(today);
  }
  return r.day_of_week === today;
}

/**
 * The next routine departing later today (Asia/Jerusalem, Sunday = 0 like Routine.day_of_week).
 * Only enabled routines are considered — callers must pre-filter or pass server-side enabled state.
 * Returns null when no matching routine is found.
 */
export function todaySuggestion(routines: Routine[], now: Date = new Date()): Suggestion | null {
  const today = jerusalemWeekday(now);
  const nowLocal = toLocalInput(now); // "YYYY-MM-DDTHH:mm"
  const [datePart, nowTime] = nowLocal.split("T");
  const upcoming = routines
    .filter((r) => matchesToday(r, today) && r.departure_time.slice(0, 5) > nowTime)
    .sort((a, b) => a.departure_time.localeCompare(b.departure_time));
  const next = upcoming[0];
  if (!next) return null;
  const time = next.departure_time.slice(0, 5);
  return { routine: next, when: `${datePart}T${time}`, time, destinationName: routineDestinationName(next) };
}
