import { useState } from "react";
import { he } from "../i18n/he";
import { navigateUrl } from "../lib/places";
import type { RecommendedLot } from "../types";
import { statusLabel } from "./LotCard";

function formatMinutes(seconds: number | null): string {
  if (seconds === null) return he.lot.routeUnavailable;
  return he.lot.minutes(Math.round(seconds / 60));
}

function formatTime(iso: string | null): string {
  if (!iso) return "—";
  try {
    return new Intl.DateTimeFormat("he-IL", {
      hour: "2-digit",
      minute: "2-digit",
      timeZone: "Asia/Jerusalem",
    }).format(new Date(iso));
  } catch {
    return "—";
  }
}

function formatPrice(total_agorot: number | null, status: string): string {
  if (status !== "exact" || total_agorot === null) return he.lot.unknownCost;
  if (total_agorot === 0) return "חינם";
  return `${he.common.shekel}${(total_agorot / 100).toFixed(2)}`;
}

interface Props {
  rec: RecommendedLot;
  selected?: boolean;
  onSelect?: (id: string) => void;
}

export function RecommendedLotCard({ rec, selected, onSelect }: Props) {
  const [showTariffs, setShowTariffs] = useState(false);

  return (
    <article
      className={`card lot recommended-lot ${selected ? "selected" : ""}`}
      data-testid="recommended-lot-card"
      onClick={() => onSelect?.(rec.lot_id)}
      style={{ cursor: onSelect ? "pointer" : undefined }}
    >
      <header className="card-head">
        <h3>{rec.name}</h3>
        <span className={`badge status-${rec.availability.tier}`}>
          {statusLabel(rec.availability.tier)}
        </span>
      </header>

      {rec.availability.is_stale && (
        <p className="warning" role="alert">
          <strong>⚠ {he.lot.stale}</strong>{" "}
          {he.lot.staleDetail(rec.availability.freshness_minutes)}
        </p>
      )}
      {rec.availability.source === "forecast" && (
        <p className="note">
          <strong>{he.lot.forecast}</strong>: {he.lot.forecastDetail}
        </p>
      )}
      {rec.availability.source === "sample" && (
        <p className="note">
          <span className="badge sample">{he.lot.sample}</span> {he.lot.sampleDetail}
        </p>
      )}
      {rec.availability.source === "none" && <p className="note">{he.lot.unknownSource}</p>}
      {!rec.availability.is_stale &&
        rec.availability.source === "live" &&
        rec.availability.freshness_minutes !== null && (
          <p className="muted small">
            {he.lot.live} · {he.lot.freshness(rec.availability.freshness_minutes)}
          </p>
        )}

      <dl className="facts">
        {rec.address && (
          <>
            <dt>{he.lot.address}</dt>
            <dd>{rec.address}</dd>
          </>
        )}
        <dt>{he.lot.drivingDuration}</dt>
        <dd>{rec.driving.status === "exact" ? formatMinutes(rec.driving.duration_seconds) : he.lot.routeUnavailable}</dd>
        <dt>{he.lot.walkingDuration}</dt>
        <dd>{rec.walking.status === "exact" ? formatMinutes(rec.walking.duration_seconds) : he.lot.routeUnavailable}</dd>
        <dt>{he.lot.parkingArrival}</dt>
        <dd dir="ltr">{formatTime(rec.parking_arrival_at)}</dd>
        <dt>{he.lot.destArrival}</dt>
        <dd dir="ltr">{formatTime(rec.destination_arrival_at)}</dd>
        <dt>{he.lot.totalCost}</dt>
        <dd className="price">{formatPrice(rec.price.total_agorot, rec.price.status)}</dd>
        {rec.price.breakdown_note && (
          <>
            <dt></dt>
            <dd className="muted small">{rec.price.breakdown_note}</dd>
          </>
        )}
        {rec.ranking.reason && (
          <>
            <dt>{he.lot.recommendReason}</dt>
            <dd className="muted small">{rec.ranking.reason}</dd>
          </>
        )}
      </dl>

      <div className="booking-actions">
        <button
          type="button"
          className="secondary"
          onClick={(e) => { e.stopPropagation(); setShowTariffs((v) => !v); }}
        >
          {he.lot.showTariffs}
        </button>
        <a
          className="btn secondary"
          href={navigateUrl(rec.lat, rec.lon)}
          target="_blank"
          rel="noreferrer"
          onClick={(e) => e.stopPropagation()}
        >
          {he.lot.navigateLot}
        </a>
      </div>

      {showTariffs && (
        <p className="note muted small" role="note">
          {he.lot.noTariff}
        </p>
      )}
    </article>
  );
}
