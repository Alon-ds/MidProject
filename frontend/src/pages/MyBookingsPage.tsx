import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { errorMessage } from "../api/client";
import { marketplaceApi } from "../api/services";
import { BookingItem } from "../components/BookingItem";
import { he } from "../i18n/he";
import type { Booking } from "../types";

type BookingFilter = "all" | "active" | "past" | "cancelled";

const ACTIVE_STATUSES = new Set(["confirmed", "held", "quoted", "in_use", "pending"]);
const TERMINAL_CANCELLED = new Set(["cancelled", "declined"]);

function filterBookings(bookings: Booking[], filter: BookingFilter): Booking[] {
  switch (filter) {
    case "active":
      return bookings.filter((b) => ACTIVE_STATUSES.has(b.status));
    case "past":
      return bookings.filter((b) => b.status === "completed");
    case "cancelled":
      return bookings.filter((b) => TERMINAL_CANCELLED.has(b.status));
    default:
      return bookings;
  }
}

const FILTER_LABELS: Record<BookingFilter, string> = {
  all: he.bookings.all,
  active: he.bookings.active,
  past: he.bookings.past,
  cancelled: he.bookings.cancelled,
};

export function MyBookingsPage() {
  const [bookings, setBookings] = useState<Booking[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [filter, setFilter] = useState<BookingFilter>("all");

  const load = useCallback(async () => {
    try {
      setBookings(await marketplaceApi.myBookings());
      setError(null);
    } catch (e) {
      setError(`${he.bookings.loadFailed} ${errorMessage(e)}`);
      setBookings((b) => b ?? []);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const filtered = useMemo(
    () => (bookings ? filterBookings(bookings, filter) : null),
    [bookings, filter],
  );

  async function cancel(b: Booking) {
    if (!window.confirm(he.bookings.cancelConfirm)) return;
    setBusyId(b.id);
    setError(null);
    try {
      const updated = await marketplaceApi.cancelBooking(b.id);
      setBookings((list) => (list ?? []).map((x) => (x.id === updated.id ? updated : x)));
    } catch (e) {
      setError(`${he.bookings.cancelFailed} ${errorMessage(e)}`);
    } finally {
      setBusyId(null);
    }
  }

  return (
    <section className="stack">
      <h1>{he.bookings.title}</h1>
      <nav className="tabs" role="tablist" aria-label={he.bookings.title}>
        {(Object.keys(FILTER_LABELS) as BookingFilter[]).map((f) => (
          <button
            key={f}
            type="button"
            role="tab"
            aria-selected={filter === f}
            className={filter === f ? "tab active" : "tab"}
            onClick={() => setFilter(f)}
          >
            {FILTER_LABELS[f]}
          </button>
        ))}
      </nav>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {filtered === null && <p className="muted">{he.common.loading}</p>}
      {filtered !== null && filtered.length === 0 && !error && (
        <p className="muted">
          {he.bookings.none} <Link to="/">{he.bookings.search}</Link>
        </p>
      )}
      <div className="cards">
        {(filtered ?? []).map((b) => (
          <BookingItem key={b.id} booking={b} testId="booking-item" onCancel={cancel} busy={busyId === b.id} />
        ))}
      </div>
    </section>
  );
}
