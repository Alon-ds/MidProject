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
const SUGGESTION_WINDOW_MINUTES = 120;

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
 * The next enabled routine departing within the next two hours in Jerusalem.
 * The bounded window prevents stale all-day suggestions while retaining midnight correctness.
 */
export function todaySuggestion(routines: Routine[], now: Date = new Date()): Suggestion | null {
  const today = jerusalemWeekday(now);
  const nowLocal = toLocalInput(now); // "YYYY-MM-DDTHH:mm"
  const [datePart, nowTime] = nowLocal.split("T");
  const nowMinutes = Number(nowTime.slice(0, 2)) * 60 + Number(nowTime.slice(3, 5));
  const upcoming = routines
    .filter((r) => {
      if (!r.enabled || !matchesToday(r, today)) return false;
      const time = r.departure_time.slice(0, 5);
      const minutes = Number(time.slice(0, 2)) * 60 + Number(time.slice(3, 5));
      return minutes > nowMinutes && minutes - nowMinutes <= SUGGESTION_WINDOW_MINUTES;
    })
    .sort((a, b) =>
      a.departure_time.localeCompare(b.departure_time) || a.id.localeCompare(b.id),
    );
  const next = upcoming[0];
  if (!next) return null;
  const time = next.departure_time.slice(0, 5);
  return { routine: next, when: `${datePart}T${time}`, time, destinationName: routineDestinationName(next) };
}
