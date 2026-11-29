import type {
  AssistantResponse,
  Booking,
  CvRun,
  CvVideo,
  GateCount,
  GateLineDraft,
  Lot,
  Listing,
  ListingCreate,
  ListingSearchItem,
  ListingState,
  LotSearchResult,
  Quote,
  Routine,
  RoutineCreate,
  TokenResponse,
  User,
} from "../types";
import { API, http } from "./client";

export interface SearchParams {
  lat: number;
  lon: number;
  radius_m: number;
  /** Arrival time (UTC ISO); more than 30 min ahead switches lots to the forecast. */
  at?: string;
}

export const usersApi = {
  devLogin: (email: string, roles: string[]) =>
    http.post<TokenResponse>(`${API.users}/auth/dev-login`, { email, roles }).then((r) => r.data),
  googleCallback: (code: string, state: string) =>
    http
      .get<TokenResponse>(`${API.users}/auth/google/callback`, {
        params: { code, state },
        withCredentials: true,
      })
      .then((r) => r.data),
  me: () => http.get<User>(`${API.users}/auth/me`).then((r) => r.data),
  becomeHost: () => http.post<User>(`${API.users}/auth/me/become-host`).then((r) => r.data),
};

export const routinesApi = {
  list: () => http.get<Routine[]>(`${API.users}/v1/routines`).then((r) => r.data),
  create: (body: RoutineCreate) =>
    http.post<Routine>(`${API.users}/v1/routines`, body).then((r) => r.data),
  remove: (id: string) => http.delete(`${API.users}/v1/routines/${id}`).then(() => undefined),
};

export const lotsApi = {
  search: (p: SearchParams) =>
    http.get<LotSearchResult>(`${API.lots}/v1/lots/search`, { params: p }).then((r) => r.data),
  get: (id: string) =>
    http.get<Lot>(`${API.lots}/v1/lots/${encodeURIComponent(id)}`).then((r) => r.data),
  configureGate: (id: string, body: { capacity: number; occupied: number; cv_enabled?: boolean }) =>
    http
      .put<GateCount>(`${API.lots}/v1/lots/${encodeURIComponent(id)}/gate`, body)
      .then((r) => r.data),
};

export interface StartRunBody {
  video_id: string;
  lot_id: string;
  line: GateLineDraft;
  realtime?: boolean;
}

export const cvApi = {
  listVideos: () => http.get<CvVideo[]>(`${API.cv}/v1/cv/videos`).then((r) => r.data),
  uploadVideo: (file: File, onProgress?: (fraction: number) => void) => {
    const form = new FormData();
    form.append("file", file);
    return http
      .post<CvVideo>(`${API.cv}/v1/cv/videos`, form, {
        onUploadProgress: (e) => onProgress?.(e.total ? e.loaded / e.total : 0),
      })
      .then((r) => r.data);
  },
  /** First frame (JPEG) of a video, to draw the gate line on. */
  preview: (id: string) =>
    http
      .get<Blob>(`${API.cv}/v1/cv/videos/${id}/preview`, { responseType: "blob" })
      .then((r) => r.data),
  startRun: (body: StartRunBody) =>
    http.post<CvRun>(`${API.cv}/v1/cv/runs`, body).then((r) => r.data),
  getRun: (id: string) => http.get<CvRun>(`${API.cv}/v1/cv/runs/${id}`).then((r) => r.data),
  /** Latest annotated frame, or null before the first one. */
  runFrame: (id: string) =>
    http
      .get<Blob>(`${API.cv}/v1/cv/runs/${id}/frame`, { responseType: "blob" })
      .then((r) => (r.status === 204 ? null : r.data)),
  stopRun: (id: string) =>
    http.post<CvRun>(`${API.cv}/v1/cv/runs/${id}/stop`).then((r) => r.data),
};

export const marketplaceApi = {
  searchListings: (p: SearchParams & { start_at: string; end_at: string; max_price?: number }) =>
    http
      .get<ListingSearchItem[]>(`${API.marketplace}/v1/listings/search`, { params: p })
      .then((r) => r.data),
  myListings: () =>
    http.get<Listing[]>(`${API.marketplace}/v1/listings/mine`).then((r) => r.data),
  createListing: (body: ListingCreate) =>
    http.post<Listing>(`${API.marketplace}/v1/listings`, body).then((r) => r.data),
  setListingState: (id: string, state: ListingState) =>
    http.put<Listing>(`${API.marketplace}/v1/listings/${id}`, { state }).then((r) => r.data),
  createQuote: (listing_id: string, start_at: string, end_at: string) =>
    http
      .post<Quote>(`${API.marketplace}/v1/quotes`, { listing_id, start_at, end_at })
      .then((r) => r.data),
  getQuote: (id: string) =>
    http.get<Quote>(`${API.marketplace}/v1/quotes/${id}`).then((r) => r.data),
  confirmBooking: (quote_id: string, idempotency_key: string) =>
    http
      .post<Booking>(`${API.marketplace}/v1/bookings`, { quote_id, idempotency_key })
      .then((r) => r.data),
  myBookings: () =>
    http.get<Booking[]>(`${API.marketplace}/v1/bookings/mine`).then((r) => r.data),
  listingBookings: (listingId: string) =>
    http
      .get<Booking[]>(`${API.marketplace}/v1/listings/${listingId}/bookings`)
      .then((r) => r.data),
  cancelBooking: (id: string) =>
    http.post<Booking>(`${API.marketplace}/v1/bookings/${id}/cancel`).then((r) => r.data),
};

export const assistantApi = {
  query: (message: string, conversation_id: string | null) =>
    http
      .post<AssistantResponse>(`${API.assistant}/v1/assistant/query`, {
        message,
        conversation_id,
      })
      .then((r) => r.data),
};
