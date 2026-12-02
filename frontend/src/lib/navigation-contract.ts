export interface NavigationEta {
  durationSeconds: number;
  durationInTrafficSeconds: number | null;
  distanceMeters: number;
  estimatedArrivalAt: string; // ISO-8601 UTC
  calculatedAt: string; // ISO-8601 UTC
  provider: string;
  routeQuality: "best" | "estimate" | "unavailable";
}

export interface NavigationProvider {
  getEta(
    originLat: number,
    originLon: number,
    destLat: number,
    destLon: number,
    departureAt: Date
  ): Promise<NavigationEta>;
}
