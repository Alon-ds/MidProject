import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { errorMessage } from "../api/client";
import { marketplaceApi } from "../api/services";
import { BookingItem } from "../components/BookingItem";
import { he } from "../i18n/he";
import type { Booking } from "../types";

export function MyBookingsPage() {
  const [bookings, setBookings] = useState<Booking[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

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
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      {bookings === null && <p className="muted">{he.common.loading}</p>}
      {bookings !== null && bookings.length === 0 && !error && (
        <p className="muted">
          {he.bookings.none} <Link to="/">{he.bookings.search}</Link>
        </p>
      )}
      <div className="cards">
        {(bookings ?? []).map((b) => (
          <BookingItem key={b.id} booking={b} testId="booking-item" onCancel={cancel} busy={busyId === b.id} />
        ))}
      </div>
    </section>
  );
}
