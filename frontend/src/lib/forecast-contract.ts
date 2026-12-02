export interface ForecastRequest {
  lotId: string;
  arrivalAt: string; // ISO-8601 UTC
}

export type ForecastReliability = "high" | "medium" | "low" | "insufficient_data";

export interface ForecastResult {
  lotId: string;
  arrivalAt: string;
  issuedAt: string;
  predictedStatus: "AVAILABLE" | "LIMITED" | "FULL" | "UNKNOWN";
  availabilityProbability: number | null; // null if categorical-only
  predictionInterval: [number, number] | null;
  reliability: ForecastReliability;
  modelVersion: string;
  evidenceVolume: number;
  contributingFactors: string[];
}
