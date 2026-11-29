import { Link } from "react-router-dom";
import { he } from "../i18n/he";
import type { ListingSearchItem } from "../types";

interface Props {
  listing: ListingSearchItem;
  /** UTC ISO range requested in the search, passed on to the booking page. */
  startAt: string;
  endAt: string;
  selected?: boolean;
}

export function ListingCard({ listing, startAt, endAt, selected }: Props) {
  const qs = new URLSearchParams({ listing: listing.id, start: startAt, end: endAt });
  return (
    <article className={`card listing ${selected ? "selected" : ""}`} data-testid="listing-card">
      <header className="card-head">
        <h3>{he.listing.title}</h3>
        <span className="badge private">{he.listing.package[listing.package_type]}</span>
      </header>
      <dl className="facts">
        <dt>{he.listing.total}</dt>
        <dd className="price">
          {he.common.shekel}
          {Number(listing.total).toFixed(2)}
        </dd>
        <dt>{he.listing.distance}</dt>
        <dd>
          {Math.round(listing.distance_m)} {he.common.meters}
        </dd>
      </dl>
      <Link className="btn" to={`/book?${qs.toString()}`}>
        {he.listing.book}
      </Link>
    </article>
  );
}
