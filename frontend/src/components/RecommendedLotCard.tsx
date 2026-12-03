import { navigateUrl } from "../lib/places";
import type { RecommendedLot } from "../api/services";

function formatMinutes(seconds: number | null): string | null {
  if (seconds === null) return null;
  return `${Math.round(seconds / 60)} דק`;  // "X דק"
}

function formatIls(agorot: number): string {
  return `₪${(agorot / 100).toFixed(0)}`;  // "₪XX"
}

function StatusBadge({ tier }: { tier: string }) {
  const labels: Record<string, string> = {
    AVAILABLE: "פנוי",        // פנוי
    LIMITED: "מוגבל",     // מוגבל
    FULL: "מלא",                      // מלא
    CLOSED: "סגור",              // סגור
    UNKNOWN: "לא ידוע", // לא ידוע
  };
  return (
    <span className={`badge status-${tier}`}>
      {labels[tier] ?? tier}
    </span>
  );
}

export function RecommendedLotCard({ lot, rank }: { lot: RecommendedLot; rank: number }) {
  const drive = formatMinutes(lot.driving.duration_seconds);
  const walk = formatMinutes(lot.walking.duration_seconds);
  const price =
    lot.price.status === "exact" && lot.price.total_agorot !== null
      ? formatIls(lot.price.total_agorot)
      : null;

  return (
    <article className="card lot recommended" data-testid="recommended-lot-card">
      <header className="card-head">
        <span className="rank-badge">{rank}</span>
        <h3>{lot.name}</h3>
        <StatusBadge tier={lot.availability.tier} />
      </header>

      {lot.availability.is_stale && (
        <p className="warning" role="alert">
          {/* נתון לא עדכני */}
          ⚠ נתון לא עדכני
        </p>
      )}

      <dl className="facts">
        {lot.address && (
          <>
            <dt>כתובת</dt>{/* כתובת */}
            <dd>{lot.address}</dd>
          </>
        )}
        {drive ? (
          <>
            <dt>נסיעה ברכב</dt>{/* נסיעה ברכב */}
            <dd data-testid="drive-time">{drive}</dd>
          </>
        ) : (
          <>
            <dt>נסיעה ברכב</dt>
            <dd className="muted">לא זמין</dd>{/* לא זמין */}
          </>
        )}
        {walk ? (
          <>
            <dt>הליכה ליעד</dt>{/* הליכה ליעד */}
            <dd data-testid="walk-time">{walk}</dd>
          </>
        ) : (
          <>
            <dt>הליכה ליעד</dt>
            <dd className="muted">לא זמין</dd>
          </>
        )}
        {price ? (
          <>
            <dt>עלות סה"כ</dt>{/* עלות סה"כ */}
            <dd data-testid="total-price">{price}</dd>
          </>
        ) : (
          <>
            <dt>עלות סה"כ</dt>
            <dd className="muted">תעריף לא מאומת</dd>{/* תעריף לא מאומת */}
          </>
        )}
        <>
          <dt>מרחק</dt>{/* מרחק */}
          <dd>{Math.round(lot.distance_m)} מ'</dd>
        </>
      </dl>

      {lot.ranking.reasons.length > 0 && (
        <ul className="reasons small muted">
          {lot.ranking.reasons.map((r, i) => (
            <li key={i}>{r}</li>
          ))}
        </ul>
      )}

      {lot.ranking.limitations.length > 0 && (
        <ul className="limitations small warning-text">
          {lot.ranking.limitations.map((l, i) => (
            <li key={i}>{l}</li>
          ))}
        </ul>
      )}

      <a
        className="btn secondary"
        href={navigateUrl(lot.lat, lot.lon)}
        target="_blank"
        rel="noreferrer"
      >
        {/* נווט */}
        נווט
      </a>
    </article>
  );
}
