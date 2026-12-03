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
    fireEvent.change(input, { target: { value: "שלום" } });
    fireEvent.submit(input.closest("form")!);

    // Verify the user message appeared
    expect(screen.getByText("שלום")).toBeTruthy();

    // Click "New Conversation" before the response arrives
    const newConvButton = await screen.findByRole("button", { name: /שיחה חדשה/i });
    fireEvent.click(newConvButton);

    // After reset, messages list should be empty
    expect(screen.queryByText("שלום")).toBeNull();

    // Now resolve the stale in-flight response
    resolveSlowQuery({
      response: "תשובה ישנה שלא צריכה להופיע",
      conversation_id: "old-conv-id",
      sources: [],
      tool_calls: [],
      pending_action: null,
      trace_id: "trace-old",
    });

    // Wait a tick to let any state updates propagate
    await waitFor(() => {
      // The stale response text must NOT appear in the new conversation
      expect(screen.queryByText("תשובה ישנה שלא צריכה להופיע")).toBeNull();
    });
  });

  it("renders assistant response in the same conversation", async () => {
    const queryMock = vi.mocked(assistantApi.query);
    queryMock.mockResolvedValueOnce({
      response: "חנייה זמינה",
      conversation_id: "conv-1",
      sources: [],
      tool_calls: [],
      pending_action: null,
      trace_id: "trace-1",
    });

    renderChat();

    const input = screen.getByRole("textbox");
    fireEvent.change(input, { target: { value: "היכן לחנות?" } });
    fireEvent.submit(input.closest("form")!);

    await waitFor(() => {
      expect(screen.getByText("חנייה זמינה")).toBeTruthy();
    });
  });
});
