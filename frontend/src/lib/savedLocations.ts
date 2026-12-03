/** Client-only shape and key generation for authenticated saved locations. */

export interface SavedLocation {
  key: string; // "home" | "work" | uuid
  name: string;
  lat: number;
  lon: number;
  address: string;
}

export function newLocationKey(): string {
  return typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : `loc-${Date.now()}-${Math.random().toString(16).slice(2)}`;
}
