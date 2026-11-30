import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../auth/AuthProvider";
import { he } from "../i18n/he";
import type { CvRun, GateCount, Lot, User } from "../types";
import { GateCameraPage } from "./GateCameraPage";

const me = vi.fn();
const search = vi.fn();
const getLot = vi.fn();
const configureGate = vi.fn();
const listVideos = vi.fn();
const preview = vi.fn();
const startRun = vi.fn();
const getRun = vi.fn();
const runFrame = vi.fn();

vi.mock("../api/client", async (orig) => ({
  ...(await orig<typeof import("../api/client")>()),
  getToken: () => "tok",
  setToken: vi.fn(),
  setUnauthorizedHandler: vi.fn(),
}));
vi.mock("../api/services", () => ({
  usersApi: { me: () => me() },
  lotsApi: {
    search: (p: unknown) => search(p),
    get: (id: string) => getLot(id),
    configureGate: (id: string, body: unknown) => configureGate(id, body),
  },
  cvApi: {
    listVideos: () => listVideos(),
    uploadVideo: vi.fn(),
    preview: (id: string) => preview(id),
    startRun: (body: unknown) => startRun(body),
    getRun: (id: string) => getRun(id),
    runFrame: (id: string) => runFrame(id),
    stopRun: vi.fn(),
  },
}));

const host: User = { id: "u1", email: "h@x.com", roles: ["driver", "host"] };
const lot: Lot = {
  id: "tlv_1",
  name: "\u05d7\u05e0\u05d9\u05d5\u05df \u05d3\u05d9\u05d6\u05e0\u05d2\u05d5\u05e3",
  lat: 32.07,
  lon: 34.77,
  city: "tel_aviv",
  status: "AVAILABLE",
  source: "live",
  freshness_minutes: 1,
  is_stale: false,
  tariff_day: 10,
  tariff_night: 5,
  confidence: 1,
  distance_m: null,
  score: null,
};
const count = (occupied: number): GateCount => ({
  lot_id: "tlv_1",
  capacity: 100,
  occupied,
  free_spots: 100 - occupied,
  status: "AVAILABLE",
  applied: true,
});
const baseRun: CvRun = {
  id: "r1",
  lot_id: "tlv_1",
  video_id: "sample",
  status: "running",
  frames_done: 0,
  frames_total: 300,
  video_time_s: 0,
  entered: 0,
  exited: 0,
  occupancy: null,
  events: [],
  error: null,
};

function renderPage() {
  return render(
    <MemoryRouter>
      <AuthProvider>
        <GateCameraPage />
      </AuthProvider>
    </MemoryRouter>,
  );
}

describe("GateCameraPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    me.mockResolvedValue(host);
    search.mockResolvedValue({ lots: [lot], partial_error: null });
    getLot.mockResolvedValue(lot);
    listVideos.mockResolvedValue([
      { id: "sample", filename: "gate-demo.mp4", size_bytes: 1, duration_s: 10, is_sample: true },
    ]);
    preview.mockResolvedValue(new Blob(["x"], { type: "image/jpeg" }));
    runFrame.mockResolvedValue(null);
    globalThis.URL.createObjectURL = vi.fn(() => "blob:preview");
    globalThis.URL.revokeObjectURL = vi.fn();
  });

  it("enables counting on a lot, runs the sample video and shows the count moving", async () => {
    configureGate.mockResolvedValue(count(0));
    startRun.mockResolvedValue(baseRun);
    getRun.mockResolvedValue({
      ...baseRun,
      status: "done",
      frames_done: 300,
      entered: 2,
      exited: 1,
      occupancy: count(1),
      events: [
        { type: "exited", track_id: 3, confidence: 0.8, video_time_s: 9, free_spots: 99, at: "" },
        { type: "entered", track_id: 2, confidence: 0.9, video_time_s: 5, free_spots: 98, at: "" },
        { type: "entered", track_id: 1, confidence: 0.9, video_time_s: 2, free_spots: 99, at: "" },
      ],
    });
    const user = userEvent.setup();
    renderPage();

    await user.selectOptions(await screen.findByRole("combobox"), "tlv_1");
    await user.click(screen.getByRole("button", { name: he.camera.enable }));
    expect(configureGate).toHaveBeenCalledWith("tlv_1", { capacity: 100, occupied: 0 });
    expect(await screen.findByText(he.camera.enabled(100, 100))).toBeInTheDocument();

    expect(await screen.findByTestId("gate-line-editor")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: he.camera.run }));
    expect(startRun).toHaveBeenCalledWith({
      video_id: "sample",
      lot_id: "tlv_1",
      line: { x1: 0.05, y1: 0.55, x2: 0.95, y2: 0.55, invert: false },
      realtime: true,
    });

    await waitFor(() => expect(screen.getByTestId("free-spots")).toHaveTextContent("99"), {
      timeout: 3000,
    });
    expect(screen.getByText(he.camera.runStatus.done)).toBeInTheDocument();
    const events = screen.getByTestId("gate-events");
    expect(events).toHaveTextContent(he.camera.eventEntered);
    expect(events).toHaveTextContent("\u05e0\u05d5\u05ea\u05e8\u05d5 98 \u05de\u05e7\u05d5\u05de\u05d5\u05ea");
  });

  it("flips the entry direction", async () => {
    configureGate.mockResolvedValue(count(0));
    startRun.mockResolvedValue({ ...baseRun, status: "done" });
    getRun.mockResolvedValue({ ...baseRun, status: "done" });
    const user = userEvent.setup();
    renderPage();
    await user.selectOptions(await screen.findByRole("combobox"), "tlv_1");
    await user.click(screen.getByRole("button", { name: he.camera.enable }));
    await user.click(await screen.findByRole("button", { name: he.camera.flip }));
    await user.click(screen.getByRole("button", { name: he.camera.run }));
    expect(startRun.mock.calls[0][0].line.invert).toBe(true);
  });
});
