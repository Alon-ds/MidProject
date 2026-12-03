import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { errorCode, errorMessage, errorStatus } from "../api/client";
import { marketplaceApi } from "../api/services";
import { he } from "../i18n/he";
import { formatCountdown, formatDateTime } from "../lib/time";
import { navigateUrl } from "../lib/places";
import type { Booking, Quote } from "../types";

export const PAYMENT_ANIMATION_MS = 1200;

type Phase = "quoting" | "quoted" | "paying" | "confirmed" | "cancelled" | "failed";

const sleep = (ms: number) => new Promise<void>((r) => setTimeout(r, ms));

/**
 * Booking flow. Two entry points:
 *  - /book?listing=..&start=..&end=..  (from a listing card): creates a quote first
 *  - /book?quote=..                    (from the AI chat's pending confirm_booking action)
 * Both go through the same confirm step; the AI never books by itself.
 */
export function BookingPage() {
  const [params] = useSearchParams();
  const listingId = params.get("listing");
  const start = params.get("start");
  const end = params.get("end");
  const quoteParam = params.get("quote");

  const [phase, setPhase] = useState<Phase>("quoting");
  const [quote, setQuote] = useState<Quote | null>(null);
  const [quoteId, setQuoteId] = useState<string | null>(quoteParam);
  const [booking, setBooking] = useState<Booking | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [expired, setExpired] = useState(false);
  // The slot was taken (409): retrying the confirm cannot succeed.
  const [conflict, setConflict] = useState(false);
  const [now, setNow] = useState(() => Date.now());
  const [busyCancel, setBusyCancel] = useState(false);
  const [confirmCancel, setConfirmCancel] = useState(false);

  // One idempotency key per quote, stable across retries of the same confirm.
  const keyRef = useRef<{ quoteId: string; key: string } | null>(null);
  const idempotencyKey = useCallback((id: string): string => {
    if (keyRef.current?.quoteId !== id) keyRef.current = { quoteId: id, key: crypto.randomUUID() };
    return keyRef.current.key;
  }, []);

  const requestQuote = useCallback(async () => {
    if (!listingId || !start || !end) return;
    setPhase("quoting");
    setError(null);
    setExpired(false);
    setConflict(false);
    try {
      const q = await marketplaceApi.createQuote(listingId, start, end);
      setQuote(q);
      setQuoteId(q.id);
      setNow(Date.now());
      setPhase("quoted");
    } catch (e) {
      setError(errorStatus(e) === 409 ? he.booking.conflict : `${he.booking.quoteFailed} ${errorMessage(e)}`);
      setPhase("failed");
    }
  }, [listingId, start, end]);

  // Existing quote (AI confirm flow): load it so the user sees total, times and expiry first.
  const loadQuote = useCallback(async (id: string) => {
    try {
      const q = await marketplaceApi.getQuote(id);
      setQuote(q);
      setNow(Date.now());
      setPhase("quoted");
    } catch (e) {
      setError(`${he.booking.quoteFailed} ${errorMessage(e)}`);
      setPhase("failed");
    }
  }, []);

  const quoteRequested = useRef(false);
  useEffect(() => {
    if (quoteRequested.current) return;
    quoteRequested.current = true;
    if (quoteParam) void loadQuote(quoteParam);
    else void requestQuote();
  }, [quoteParam, requestQuote, loadQuote]);

  // Countdown to quote expiry.
  useEffect(() => {
    if (phase !== "quoted" || !quote) return;
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, [phase, quote]);
  const msLeft = quote ? new Date(quote.expires_at).getTime() - now : null;
  const isExpired = expired || (msLeft !== null && msLeft <= 0);

  async function confirm() {
    if (!quoteId) return;
    setError(null);
    setPhase("paying");
    try {
      // The mock payment animation runs while the (idempotent) confirm request is in flight.
      const [b] = await Promise.all([
        marketplaceApi.confirmBooking(quoteId, idempotencyKey(quoteId)),
        sleep(PAYMENT_ANIMATION_MS),
      ]);
      setBooking(b);
      setPhase("confirmed");
    } catch (e) {
      const status = errorStatus(e);
      if (status === 410 || errorCode(e) === "EXPIRED") {
        setExpired(true);
        setError(he.booking.gone);
      } else if (status === 409) {
        setConflict(true);
        setError(he.booking.conflict);
      } else {
        setError(errorMessage(e));
      }
      setPhase("quoted");
    }
  }

  async function cancel() {
    if (!booking) return;
    setBusyCancel(true);
    setError(null);
    try {
      setBooking(await marketplaceApi.cancelBooking(booking.id));
      setPhase("cancelled");
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusyCancel(false);
    }
  }

  if (!quoteParam && !(listingId && start && end)) {
    return (
      <section className="narrow">
        <p className="error">{he.booking.missingParams}</p>
        <Link to="/">{he.booking.backToSearch}</Link>
      </section>
    );
  }

  const errorBox = error && (
    <p className="error" role="alert">
      {error}
    </p>
  );

  return (
    <section className="narrow">
      <h1>{he.booking.title}</h1>

      {phase === "quoting" && <p className="muted">{he.booking.quoteLoading}</p>}

      {phase === "failed" && (
        <>
          {errorBox}
          <Link to="/">{he.booking.backToSearch}</Link>
        </>
      )}

      {(phase === "quoted" || phase === "paying") && (
        <div className="card stack">
          {quote ? (
            <dl className="facts">
              <dt>{he.booking.from}</dt>
              <dd>{formatDateTime(quote.start_at)}</dd>
              <dt>{he.booking.to}</dt>
              <dd>{formatDateTime(quote.end_at)}</dd>
              <dt>{he.booking.total}</dt>
              <dd className="price">
                {he.common.shekel}
                {Number(quote.total).toFixed(2)}
              </dd>
              {msLeft !== null && !isExpired && (
                <>
                  <dt>{he.booking.expiresIn}</dt>
                  <dd aria-live="off" data-testid="countdown">
                    {formatCountdown(msLeft)}
                  </dd>
                </>
              )}
            </dl>
          ) : (
            <p>{he.chat.confirmHint}</p>
          )}

          {errorBox}
          {isExpired && <p className="warning">{he.booking.expired}</p>}

          {phase === "paying" ? (
            <div className="paying" role="status">
              <span className="spinner" aria-hidden="true" />
              {he.booking.paying}
            </div>
          ) : conflict ? (
            <Link to="/">{he.booking.backToSearch}</Link>
          ) : isExpired ? (
            listingId ? (
              <button type="button" onClick={() => void requestQuote()}>
                {he.booking.newQuote}
              </button>
            ) : (
              <Link to="/chat">{he.nav.chat}</Link>
            )
          ) : (
            <>
              <button type="button" onClick={() => void confirm()}>
                {error ? he.booking.retryConfirm : he.booking.confirm}
              </button>
              <p className="muted small">{he.booking.mockNote}</p>
            </>
          )}
        </div>
      )}

      {(phase === "confirmed" || phase === "cancelled") && booking && (
        <div className="card stack" data-testid="booking-result">
          <h2>{phase === "confirmed" ? he.booking.confirmed : he.booking.cancelled}</h2>
          <dl className="facts">
            <dt>{he.booking.bookingId}</dt>
            <dd dir="ltr">{booking.id.slice(0, 8)}</dd>
            <dt>{he.booking.status}</dt>
            <dd>{he.booking.statusValues[booking.status] ?? booking.status}</dd>
            <dt>{he.booking.from}</dt>
            <dd>{formatDateTime(booking.start_at)}</dd>
            <dt>{he.booking.to}</dt>
            <dd>{formatDateTime(booking.end_at)}</dd>
            <dt>{he.booking.total}</dt>
            <dd className="price">
              {he.common.shekel}
              {Number(booking.total).toFixed(2)}
            </dd>
          </dl>
          {errorBox}
          {phase === "confirmed" && (
            confirmCancel ? (
              <div className="warning row" role="alertdialog" aria-label={he.bookings.cancelConfirm}>
                <span>{he.bookings.cancelConfirm}</span>
                <button type="button" className="danger" disabled={busyCancel} onClick={() => { setConfirmCancel(false); void cancel(); }}>
                  {he.common.yes}
                </button>
                <button type="button" className="secondary" onClick={() => setConfirmCancel(false)}>
                  {he.common.no}
                </button>
              </div>
            ) : (
              <div className="row">
                <a className="btn" href={navigateUrl(booking.nav_lat, booking.nav_lon)} target="_blank" rel="noreferrer">
                  {he.booking.navigate}
                </a>
                <button type="button" className="danger" disabled={busyCancel} onClick={() => setConfirmCancel(true)}>
                  {he.booking.cancelBooking}
                </button>
              </div>
            )
          )}
          <Link to="/">{he.booking.backToSearch}</Link>
        </div>
      )}
    </section>
  );
}
