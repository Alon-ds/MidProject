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

const SUGGESTION_WINDOW_MINUTES = 120;

function timeToMinutes(hhmm: string): number {
  const [h, m] = hhmm.split(":").map(Number);
  return h * 60 + m;
}

/**
 * The next routine departing within 2 hours (Asia/Jerusalem).
 * Supports cross-midnight: a Saturday-night check at 23:30 can suggest
 * a Sunday routine departing at 00:15.
 */
export function todaySuggestion(routines: Routine[], now: Date = new Date()): Suggestion | null {
  const today = jerusalemWeekday(now);
  const tomorrow = (today + 1) % 7;
  const nowLocal = toLocalInput(now);
  const [datePart, nowTime] = nowLocal.split("T");
  const nowMins = timeToMinutes(nowTime);

  // Build candidates with their date parts
  const candidates: { routine: Routine; datePart: string; time: string; minutesAway: number }[] = [];

  for (const r of routines) {
    const time = r.departure_time.slice(0, 5);
    const depMins = timeToMinutes(time);

    if (matchesToday(r, today) && depMins > nowMins) {
      const away = depMins - nowMins;
      if (away <= SUGGESTION_WINDOW_MINUTES) {
        candidates.push({ routine: r, datePart, time, minutesAway: away });
      }
    }

    if (matchesToday(r, tomorrow)) {
      const away = (1440 - nowMins) + depMins;
      if (away <= SUGGESTION_WINDOW_MINUTES && away > 0) {
        const tomorrowDate = new Date(now.getTime() + 86_400_000);
        const tp = toLocalInput(tomorrowDate).split("T")[0];
        candidates.push({ routine: r, datePart: tp, time, minutesAway: away });
      }
    }
  }

  candidates.sort((a, b) => a.minutesAway - b.minutesAway);
  const next = candidates[0];
  if (!next) return null;
  return {
    routine: next.routine,
    when: `${next.datePart}T${next.time}`,
    time: next.time,
    destinationName: routineDestinationName(next.routine),
  };
}
