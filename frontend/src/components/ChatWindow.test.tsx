import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ChatWindow } from "./ChatWindow";

// Mock the assistant API
vi.mock("../api/services", () => ({
  assistantApi: {
    query: vi.fn(),
  },
}));

// Mock react-router-dom navigate (ChatWindow uses useNavigate)
vi.mock("react-router-dom", async () => {
  const actual = await vi.importActual<typeof import("react-router-dom")>("react-router-dom");
  return { ...actual, useNavigate: () => vi.fn() };
});

import { assistantApi } from "../api/services";

function renderChat() {
  return render(
    <MemoryRouter>
      <ChatWindow />
    </MemoryRouter>,
  );
}

describe("ChatWindow", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("discards a slow response that arrives after newConversation()", async () => {
    let resolveSlowQuery!: (val: { response: string; conversation_id: string; sources: string[]; tool_calls: string[]; pending_action: null; trace_id: string }) => void;
    const slowPromise = new Promise<{ response: string; conversation_id: string; sources: string[]; tool_calls: string[]; pending_action: null; trace_id: string }>((res) => {
      resolveSlowQuery = res;
    });

    const queryMock = vi.mocked(assistantApi.query);
    queryMock.mockReturnValueOnce(slowPromise);

    renderChat();

    // Send a message — this starts the slow in-flight request
    const input = screen.getByRole("textbox");
    fireEvent.change(input, { target: { value: "\u05e9\u05dc\u05d5\u05dd" } });
    fireEvent.submit(input.closest("form")!);

    // Verify the user message appeared
    expect(screen.getByText("\u05e9\u05dc\u05d5\u05dd")).toBeTruthy();

    // Click "New Conversation" before the response arrives
    const newConvButton = await screen.findByRole("button", { name: /\u05e9\u05d9\u05d7\u05d4 \u05d7\u05d3\u05e9\u05d4/i });
    fireEvent.click(newConvButton);

    // After reset, messages list should be empty
    expect(screen.queryByText("\u05e9\u05dc\u05d5\u05dd")).toBeNull();

    // Now resolve the stale in-flight response
    resolveSlowQuery({
      response: "\u05ea\u05e9\u05d5\u05d1\u05d4 \u05d9\u05e9\u05e0\u05d4 \u05e9\u05dc\u05d0 \u05e6\u05e8\u05d9\u05db\u05d4 \u05dc\u05d4\u05d5\u05e4\u05d9\u05e2",
      conversation_id: "old-conv-id",
      sources: [],
      tool_calls: [],
      pending_action: null,
      trace_id: "trace-old",
    });

    // Wait a tick to let any state updates propagate
    await waitFor(() => {
      // The stale response text must NOT appear in the new conversation
      expect(screen.queryByText("\u05ea\u05e9\u05d5\u05d1\u05d4 \u05d9\u05e9\u05e0\u05d4 \u05e9\u05dc\u05d0 \u05e6\u05e8\u05d9\u05db\u05d4 \u05dc\u05d4\u05d5\u05e4\u05d9\u05e2")).toBeNull();
    });
  });

  it("renders assistant response in the same conversation", async () => {
    const queryMock = vi.mocked(assistantApi.query);
    queryMock.mockResolvedValueOnce({
      response: "\u05d7\u05e0\u05d9\u05d9\u05d4 \u05d6\u05de\u05d9\u05e0\u05d4",
      conversation_id: "conv-1",
      sources: [],
      tool_calls: [],
      pending_action: null,
      trace_id: "trace-1",
    });

    renderChat();

    const input = screen.getByRole("textbox");
    fireEvent.change(input, { target: { value: "\u05d4\u05d9\u05db\u05df \u05dc\u05d7\u05e0\u05d5\u05ea?" } });
    fireEvent.submit(input.closest("form")!);

    await waitFor(() => {
      expect(screen.getByText("\u05d7\u05e0\u05d9\u05d9\u05d4 \u05d6\u05de\u05d9\u05e0\u05d4")).toBeTruthy();
    });
  });
});
