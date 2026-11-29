export interface Place {
  id: string;
  name: string;
  lat: number;
  lon: number;
}

// Small curated list of well-known Tel Aviv destinations.
export const PLACES: Place[] = [
  { id: "dizengoff", name: "כיכר דיזנגוף", lat: 32.0777, lon: 34.7745 },
  { id: "rabin", name: "כיכר רבין", lat: 32.0807, lon: 34.7806 },
  { id: "habima", name: "תיאטרון הבימה", lat: 32.0728, lon: 34.7794 },
  { id: "carmel", name: "שוק הכרמל", lat: 32.0687, lon: 34.7683 },
  { id: "sarona", name: "שרונה", lat: 32.0719, lon: 34.7872 },
  { id: "jaffa", name: "נמל יפו", lat: 32.0524, lon: 34.7506 },
  { id: "hatachana", name: "התחנה", lat: 32.0553, lon: 34.7594 },
];

export const TEL_AVIV_CENTER: [number, number] = [32.0780, 34.7740];

export function navigateUrl(lat: number, lon: number): string {
  return `https://www.google.com/maps/dir/?api=1&destination=${lat},${lon}`;
}
