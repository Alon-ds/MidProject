import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { he } from "../i18n/he";
import type { Appeal, AppealsMeta } from "../types";
import { AppealsPage } from "./AppealsPage";

const api = vi.hoisted(() => ({
  meta: vi.fn(),
  list: vi.fn(),
  get: vi.fn(),
  upload: vi.fn(),
  updateFields: vi.fn(),
  updateAnswers: vi.fn(),
  createDraft: vi.fn(),
  editDraft: vi.fn(),
  approve: vi.fn(),
  autofill: vi.fn(),
  markSubmitted: vi.fn(),
  cancel: vi.fn(),
  document: vi.fn(),
  deleteDocument: vi.fn(),
}));
vi.mock("../api/services", () => ({ appealsApi: api }));

const t = he.appeals;
const HASH = "a".repeat(64);

const meta: AppealsMeta = {
  grounds: [{ key: "signage_unclear", label: "השילוט לא ברור" }],
  authorities: [{ key: "tel_aviv", label: "עיריית תל אביב-יפו" }],
  disclaimer: "Just4Park לא שולחת את הבקשה בשמך.",
};

function field(value: string | null, confidence = 0.95, uncertain = false) {
  return { value, confidence, uncertain, problem: null, source: "extracted" as const };
}

const extracted: Appeal = {
  id: "ap1",
  status: "extracted",
  fields: {
    ticket_number: field("12345678"),
    authority: field("tel_aviv"),
    violation_date: field("2026-11-20"),
    violation_reason: field("חניה באדום לבן"),
    vehicle_plate: field("12-345-67", 0.6, true),
    location: field(null, 0, true),
    amount: field("250"),
  },
  ground: null,
  facts: null,
  evidence: null,
  review: { deadline: null, route: null, rules: [], questions: [], warnings: [], can_draft: false },
  draft: null,
  document: {
    content_type: "image/png",
    size_bytes: 10,
    uploaded_at: "2026-11-29T10:00:00Z",
    purge_after: "2027-02-27T10:00:00Z",
    deleted: false,
  },
  extraction_ok: true,
  autofill_target: null,
  autofill_sites: ["demo", "authority"],
  submission_reference: null,
  submitted_at: null,
  created_at: "2026-11-29T10:00:00Z",
  disclaimer: meta.disclaimer,
};

const drafted: Appeal = {
  ...extracted,
  status: "drafted",
  ground: "signage_unclear",
  facts: "התמרור היה מוסתר",
  review: {
    ...extracted.review,
    deadline: { deadline: "2027-02-18", days_left: 81, status: "ok" },
    can_draft: true,
  },
  draft: {
    id: "d1",
    version: 1,
    body: "לכבוד\nהתובע העירוני\n[שם מלא]",
    text_hash: HASH,
    citations: [{ id: "gen-signage", title: "שילוט", source: "general.md", quote: "הסדר חניה מחייב רק כשהוא מסומן." }],
    edited_by_user: false,
    approved: false,
    unfilled_placeholders: ["[שם מלא]"],
  },
};

const approved: Appeal = {
  ...drafted,
  status: "approved",
  draft: { ...drafted.draft!, body: "לכבוד\nישראל ישראלי", approved: true, unfilled_placeholders: [] },
};

async function openWith(appeal: Appeal) {
  api.list.mockResolvedValue([
    {
      id: appeal.id,
      status: appeal.status,
      ticket_number: "12345678",
      authority: "tel_aviv",
      violation_date: "2026-11-20",
      created_at: appeal.created_at,
      submission_reference: null,
    },
  ]);
  api.get.mockResolvedValue(appeal);
  render(<AppealsPage />);
  const row = await screen.findByTestId("appeal-row");
  await userEvent.click(within(row).getByRole("button", { name: t.open }));
  await screen.findByText(t.stepFields);
}

describe("AppealsPage", () => {
  beforeEach(() => {
    Object.values(api).forEach((f) => f.mockReset());
    api.meta.mockResolvedValue(meta);
    api.list.mockResolvedValue([]);
    vi.spyOn(window, "confirm").mockReturnValue(true);
  });

  it("shows the no-auto-submit disclaimer and uploads a ticket", async () => {
    api.upload.mockResolvedValue(extracted);
    render(<AppealsPage />);
    expect(await screen.findByRole("note")).toHaveTextContent("לא שולחת את הבקשה");
    const file = new File(["x"], "ticket.png", { type: "image/png" });
    await userEvent.upload(screen.getByLabelText(t.upload), file);
    await userEvent.click(screen.getByRole("button", { name: t.upload }));
    expect(api.upload).toHaveBeenCalledWith(file);
    expect(await screen.findByText(t.stepFields)).toBeInTheDocument();
  });

  it("marks uncertain fields and sends the corrected values", async () => {
    await openWith(extracted);
    expect(within(screen.getByTestId("field-vehicle_plate")).getByText(t.uncertain)).toBeInTheDocument();
    expect(within(screen.getByTestId("field-ticket_number")).queryByText(t.uncertain)).toBeNull();
    expect(screen.getByTestId("field-ticket_number")).toHaveTextContent("95%");
    const plate = within(screen.getByTestId("field-vehicle_plate")).getByRole("textbox");
    await userEvent.clear(plate);
    await userEvent.type(plate, "1234567");
    api.updateFields.mockResolvedValue({ ...extracted, status: "confirmed" });
    await userEvent.click(screen.getByRole("button", { name: t.confirmFields }));
    expect(api.updateFields).toHaveBeenCalledWith(
      "ap1",
      expect.objectContaining({ ticket_number: "12345678", vehicle_plate: "1234567", location: null }),
    );
  });

  it("blocks approval while placeholders remain", async () => {
    await openWith(drafted);
    expect(screen.getByTestId("placeholders")).toHaveTextContent("[שם מלא]");
    expect(screen.getByRole("button", { name: t.approve })).toBeDisabled();
    expect(screen.getByTestId("deadline")).toHaveTextContent("18/02/2027");
    const box = screen.getByRole("textbox", { name: t.stepDraft });
    await userEvent.clear(box);
    await userEvent.type(box, "לכבוד ישראל");
    api.editDraft.mockResolvedValue(approved);
    await userEvent.click(screen.getByRole("button", { name: t.saveDraft }));
    expect(api.editDraft).toHaveBeenCalledWith("ap1", "לכבוד ישראל");
  });

  it("needs explicit consent before preparing the autofill, then the user reports the send", async () => {
    await openWith(approved);
    const prepare = screen.getByRole("button", { name: t.download });
    expect(prepare).toBeDisabled();
    expect(screen.getByText(t.sendIntro)).toBeInTheDocument();
    await userEvent.click(screen.getByLabelText(t.consent));
    api.autofill.mockResolvedValue({ version: 1, never_submit: true, fields: [] });
    api.get.mockResolvedValue({ ...approved, status: "pending_user_submit", autofill_target: "demo" });
    URL.createObjectURL = vi.fn(() => "blob:x");
    URL.revokeObjectURL = vi.fn();
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    await userEvent.click(prepare);
    expect(api.autofill).toHaveBeenCalledWith("ap1", {
      text_hash: HASH,
      target: "demo",
      confirm: true,
      full_name: undefined,
      id_number: undefined,
    });

    const report = await screen.findByRole("button", { name: t.report });
    expect(report).toBeDisabled();
    await userEvent.type(screen.getByLabelText(t.confirmationNumber), "DEMO-123456");
    expect(report).toBeDisabled(); // still needs "I pressed send myself"
    await userEvent.click(screen.getByLabelText(t.reportConsent));
    api.markSubmitted.mockResolvedValue({
      ...approved,
      status: "submitted_by_user",
      autofill_target: "demo",
      submission_reference: "DEMO-123456",
    });
    await userEvent.click(report);
    expect(api.markSubmitted).toHaveBeenCalledWith("ap1", "DEMO-123456", expect.any(String));
    expect(await screen.findByTestId("submitted")).toHaveTextContent("DEMO-123456");
  });
});
