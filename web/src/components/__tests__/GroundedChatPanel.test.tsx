import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, test, vi } from "vitest";

import { GroundedChatPanel } from "../GroundedChatPanel";

afterEach(() => {
  vi.unstubAllGlobals();
});

function mockAskResponse(body: unknown, status = 200) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () =>
      new Response(JSON.stringify(body), {
        status,
        headers: { "Content-Type": "application/json" },
      }),
    ),
  );
}

describe("GroundedChatPanel", () => {
  test("shows the empty state initially", () => {
    render(<GroundedChatPanel />);
    expect(screen.getByText("Ask about the knowledge base")).toBeInTheDocument();
  });

  test("sends a question and renders the answer with citations", async () => {
    mockAskResponse({
      answer: "Renew the VPN certificate monthly [DOC-1].",
      citations: [
        {
          document_id: "DOC-1",
          document_title: "VPN Guide",
          source_uri: "file:///vpn.md",
          chunk_id: "DOC-1#c0",
          score: 0.9,
        },
      ],
      grounded: true,
      top_score: 0.9,
    });
    const user = userEvent.setup();
    render(<GroundedChatPanel />);

    await user.type(screen.getByLabelText("Ask a question"), "vpn renewal?");
    await user.click(screen.getByRole("button", { name: "Ask" }));

    expect(await screen.findByText(/Renew the VPN certificate monthly/)).toBeInTheDocument();
    expect(screen.getByText("VPN Guide (DOC-1)")).toBeInTheDocument();
  });

  test("shows the no-answer state when not grounded", async () => {
    mockAskResponse({
      answer: "I couldn't find relevant information in the knowledge base.",
      citations: [],
      grounded: false,
      top_score: 0.1,
    });
    const user = userEvent.setup();
    render(<GroundedChatPanel />);

    await user.type(screen.getByLabelText("Ask a question"), "capital of France?");
    await user.click(screen.getByRole("button", { name: "Ask" }));

    expect(await screen.findByText(/couldn't find relevant information/)).toBeInTheDocument();
    expect(screen.getByText(/Not grounded in the corpus/)).toBeInTheDocument();
  });

  test("shows an error and rolls back on failure", async () => {
    mockAskResponse({ detail: "boom" }, 500);
    const user = userEvent.setup();
    render(<GroundedChatPanel />);

    await user.type(screen.getByLabelText("Ask a question"), "vpn?");
    await user.click(screen.getByRole("button", { name: "Ask" }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toBeInTheDocument();
    });
    // The optimistic user message was rolled back.
    expect(screen.queryByText("vpn?")).not.toBeInTheDocument();
  });
});
