export interface PriceQuoteRequest {
  lotOrListingId: string;
  arrivalAt: string; // ISO-8601 UTC
  exitAt: string; // ISO-8601 UTC
  tariffVersion?: string;
}

export interface PriceLineItem {
  label: string;
  amountAgorot: number; // integer minor units (agorot = 1/100 shekel)
}

export interface PriceQuote {
  id: string;
  lotOrListingId: string;
  arrivalAt: string;
  exitAt: string;
  /** null when calculation_status is "unavailable" — never coerce to 0 */
  totalAgorot: number | null;
  currency: "ILS";
  lineItems: PriceLineItem[];
  tariffSource: string;
  spansMidnight: boolean;
  spansWeekend: boolean;
  calculationStatus: "exact" | "estimated" | "unavailable";
  validUntil: string;
  /** Machine-readable reason when calculationStatus is "unavailable" */
  unavailableReason: string | null;
}
