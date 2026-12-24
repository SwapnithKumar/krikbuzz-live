import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { api } from "../../services/api";
import type { ChatMessage } from "../../types";
import { FanChat } from "./FanChat";

describe("FanChat", () => {
  it("renders chat messages and AI moderated badge", () => {
    render(
      <FanChat
        matchId="demo"
        token="jwt"
        currentUserId="u1"
        onRequireAuth={vi.fn()}
        messages={[
          {
            type: "chat",
            id: "c1",
            match_id: "demo",
            user_id: "u2",
            user_name: "Priya",
            text: "What a yorker!",
            moderation_status: "approved",
            timestamp: "2026-12-21T12:00:00Z",
          },
        ]}
      />,
    );
    expect(screen.getByText("AI Moderated")).toBeInTheDocument();
    expect(screen.getByText("Priya")).toBeInTheDocument();
    expect(screen.getByText("What a yorker!")).toBeInTheDocument();
  });

  it("shows optimistic user message immediately while sending", async () => {
    const user = userEvent.setup();
    let resolvePost!: (msg: ChatMessage) => void;
    const postSpy = vi.spyOn(api, "postChat").mockImplementation(
      () =>
        new Promise<ChatMessage>((resolve) => {
          resolvePost = resolve;
        }),
    );

    render(
      <FanChat
        matchId="demo"
        token="jwt"
        currentUserId="u1"
        onRequireAuth={vi.fn()}
        messages={[]}
      />,
    );

    const input = screen.getByLabelText("Send a chat message");
    await user.type(input, "Sixer!");
    await user.click(screen.getByRole("button", { name: "Send message" }));

    expect(screen.getByText("Sixer!")).toBeInTheDocument();
    expect(screen.getByText("Sending…")).toBeInTheDocument();

    resolvePost({
      type: "chat",
      id: "c2",
      match_id: "demo",
      user_id: "u1",
      user_name: "You",
      text: "Sixer!",
      moderation_status: "approved",
      timestamp: "2026-12-21T12:01:00Z",
    });

    expect(await screen.findByText("Delivering…")).toBeInTheDocument();
    postSpy.mockRestore();
  });

  it("prompts auth when signed out and restores draft on moderation/rate-limit error", async () => {
    const user = userEvent.setup();
    const onRequireAuth = vi.fn();
    const { rerender } = render(
      <FanChat matchId="demo" token={null} currentUserId={null} onRequireAuth={onRequireAuth} messages={[]} />,
    );

    await user.type(screen.getByLabelText("Send a chat message"), "Hello!");
    await user.click(screen.getByRole("button", { name: "Send message" }));
    expect(onRequireAuth).toHaveBeenCalledOnce();

    const postSpy = vi.spyOn(api, "postChat").mockRejectedValueOnce(new Error("Rate limited"));
    rerender(
      <FanChat matchId="demo" token="jwt" currentUserId="u1" onRequireAuth={onRequireAuth} messages={[]} />,
    );
    await user.click(screen.getByRole("button", { name: "Send message" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Failed to send message. Please retry.");
    expect(screen.getByLabelText("Send a chat message")).toHaveValue("Hello!");
    postSpy.mockRestore();
  });
});
