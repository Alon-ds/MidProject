import { he } from "../i18n/he";
import { navigateUrl } from "../lib/places";
import type { Lot, LotStatus } from "../types";

export function statusLabel(status: LotStatus): string {
  return he.status[status] ?? he.status.UNKNOWN;
}

function tariff(value: number | null): string {
  return value === null ? he.lot.noTariff : `${he.common.shekel}${value} ${he.lot.perHour}`;
}

export function LotCard({ lot, selected }: { lot: Lot; selected?: boolean }) {
  const forecast = lot.source === "forecast";
  const noData = lot.source === "none";
  const sample = lot.source === "sample";
  return (
    <article className={`card lot ${selected ? "selected" : ""}`} data-testid="lot-card">
      <header className="card-head">
        <h3>{lot.name}</h3>
        <span className={`badge status-${lot.status}`}>{statusLabel(lot.status)}</span>
      </header>

      {lot.is_stale && (
        <p className="warning" role="alert">
          <strong>⚠ {he.lot.stale}</strong> {he.lot.staleDetail(lot.freshness_minutes)}
        </p>
      )}
      {forecast && (
        <p className="note">
          <strong>{he.lot.forecast}</strong>: {he.lot.forecastDetail}
        </p>
      )}
      {sample && (
        <p className="note">
          <span className="badge sample">{he.lot.sample}</span> {he.lot.sampleDetail}
        </p>
      )}
      {noData && <p className="note">{he.lot.unknownSource}</p>}
      {!lot.is_stale && !forecast && !noData && !sample && lot.freshness_minutes !== null && (
        <p className="muted small">
          {he.lot.live} · {he.lot.freshness(lot.freshness_minutes)}
        </p>
      )}

      <dl className="facts">
        {lot.free_spots != null && lot.capacity != null && !forecast && !noData && (
          <>
            <dt>{he.lot.freeSpots}</dt>
            <dd data-testid="free-spots">{he.lot.freeSpotsValue(lot.free_spots, lot.capacity)}</dd>
          </>
        )}
        <dt>{he.lot.tariffDay}</dt>
        <dd>{tariff(lot.tariff_day)}</dd>
        <dt>{he.lot.tariffNight}</dt>
        <dd>{tariff(lot.tariff_night)}</dd>
        {lot.distance_m !== null && (
          <>
            <dt>{he.lot.distance}</dt>
            <dd>
              {Math.round(lot.distance_m)} {he.common.meters}
            </dd>
          </>
        )}
      </dl>

      <a className="btn secondary" href={navigateUrl(lot.lat, lot.lon)} target="_blank" rel="noreferrer">
        {he.common.navigate}
      </a>
    </article>
  );
}
