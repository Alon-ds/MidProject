export interface Place {
  id: string;
  name: string;
  lat: number;
  lon: number;
}

// Small curated list of well-known Tel Aviv destinations.
export const PLACES: Place[] = [
  { id: "dizengoff", name: "\u05db\u05d9\u05db\u05e8 \u05d3\u05d9\u05d6\u05e0\u05d2\u05d5\u05e3", lat: 32.0777, lon: 34.7745 },
  { id: "rabin", name: "\u05db\u05d9\u05db\u05e8 \u05e8\u05d1\u05d9\u05df", lat: 32.0807, lon: 34.7806 },
  { id: "habima", name: "\u05ea\u05d9\u05d0\u05d8\u05e8\u05d5\u05df \u05d4\u05d1\u05d9\u05de\u05d4", lat: 32.0728, lon: 34.7794 },
  { id: "carmel", name: "\u05e9\u05d5\u05e7 \u05d4\u05db\u05e8\u05de\u05dc", lat: 32.0687, lon: 34.7683 },
  { id: "sarona", name: "\u05e9\u05e8\u05d5\u05e0\u05d4", lat: 32.0719, lon: 34.7872 },
  { id: "jaffa", name: "\u05e0\u05de\u05dc \u05d9\u05e4\u05d5", lat: 32.0524, lon: 34.7506 },
  { id: "hatachana", name: "\u05d4\u05ea\u05d7\u05e0\u05d4", lat: 32.0553, lon: 34.7594 },
];

// Case-insensitive substring match on the place name. An empty query returns every place.
export function filterPlaces(query: string): Place[] {
  const needle = query.trim().toLowerCase();
  if (needle === "") return PLACES;
  return PLACES.filter((p) => p.name.toLowerCase().includes(needle));
}

export const TEL_AVIV_CENTER: [number, number] = [32.0780, 34.7740];

export function navigateUrl(lat: number, lon: number): string {
  return `https://www.google.com/maps/dir/?api=1&destination=${lat},${lon}`;
}
