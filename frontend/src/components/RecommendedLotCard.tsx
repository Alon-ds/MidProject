import type { RecommendedLot } from "../api/services";
import { navigateUrl } from "../lib/places";

function minutes(seconds: number | null): string {
  return seconds === null ? "לא זמין" : `${Math.round(seconds / 60)} דק`;
}

function price(totalAgorot: number | null, status: string): string {
  return status === "exact" && totalAgorot !== null
    ? `₪${(totalAgorot / 100).toFixed(0)}`
    : "תעריף לא מאומת";
}

export function RecommendedLotCard({ lot, rank }: { lot: RecommendedLot; rank: number }) {
  return (
    <article className="card lot recommended" data-testid="recommended-lot-card">
      <header className="card-head">
        <span className="rank-badge">{rank}</span>
        <h3>{lot.name}</h3>
        <span className={`badge status-${lot.availability.tier}`}>{lot.availability.tier}</span>
      </header>
      <dl className="facts">
        {lot.address && <><dt>כתובת</dt><dd>{lot.address}</dd></>}
        <dt>נסיעה ברכב</dt><dd data-testid="drive-time">{minutes(lot.driving.duration_seconds)}</dd>
        <dt>הליכה ליעד</dt><dd data-testid="walk-time">{minutes(lot.walking.duration_seconds)}</dd>
        <dt>עלות סה&quot;כ</dt>
        <dd data-testid="total-price">{price(lot.price.total_agorot, lot.price.status)}</dd>
        <dt>מרחק</dt><dd>{Math.round(lot.distance_m)} מ&apos;</dd>
      </dl>
      {lot.ranking.limitations.length > 0 && (
        <ul className="limitations small warning-text">
          {lot.ranking.limitations.map((item, index) => <li key={index}>{item}</li>)}
        </ul>
      )}
      <a className="btn secondary" href={navigateUrl(lot.lat, lot.lon)} target="_blank" rel="noreferrer">
        נווט
      </a>
    </article>
  );
}
