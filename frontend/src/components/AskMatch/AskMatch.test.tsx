import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { api } from "../../services/api";
import type { AskResponse } from "../../types";
import { AskMatch } from "./AskMatch";

describe("AskMatch", () => {
  it("renders suggested questions and prompts auth if signed out", async () => {
    const user = userEvent.setup();
    const onRequireAuth = vi.fn();
    render(<AskMatch matchId="demo" token={null} onRequireAuth={onRequireAuth} />);
    const suggestion = screen.getByRole("button", { name: "Who is the highest scorer?" });
    await user.click(suggestion);
    expect(onRequireAuth).toHaveBeenCalledOnce();
    expect(screen.queryByTitle(/SQL/i)).not.toBeInTheDocument();
  });

  it("shows user message and thinking indicator immediately while waiting for answer", async () => {
    const user = userEvent.setup();
    let resolveAsk!: (value: AskResponse) => void;
    const askSpy = vi.spyOn(api, "askMatch").mockImplementation(
      () =>
        new Promise<AskResponse>((resolve) => {
          resolveAsk = resolve;
        }),
    );

    render(<AskMatch matchId="demo" token="test-token" onRequireAuth={vi.fn()} />);
    await user.click(screen.getByRole("button", { name: "Who is the highest scorer?" }));

    expect(screen.getByText("Checking the scorecard…")).toBeInTheDocument();

    resolveAsk({
      answer: "Virat Kohli scored 72 runs.",
      grounded: true,
      intent: "top_scorer",
      data_snapshot: {},
      provider: "deterministic",
      generated_sql: "SELECT name, runs FROM batters LIMIT 1",
    });

    expect(await screen.findByText("Virat Kohli scored 72 runs.")).toBeInTheDocument();
    expect(screen.queryByText("Checking the scorecard…")).not.toBeInTheDocument();

    expect(
      screen.queryByText(/Verified from DB|View SQL|SELECT name|deterministic/i),
    ).not.toBeInTheDocument();
    askSpy.mockRestore();
  });

  it("shows error with Retry button on failure and recovers on retry", async () => {
    const user = userEvent.setup();
    const askSpy = vi
      .spyOn(api, "askMatch")
      .mockRejectedValueOnce(new Error("Network error"))
      .mockResolvedValueOnce({
        answer: "12 dot balls bowled so far.",
        grounded: true,
        intent: "dot_balls",
        data_snapshot: {},
        provider: "deterministic",
        generated_sql: null,
      });

    render(<AskMatch matchId="demo" token="test-token" onRequireAuth={vi.fn()} />);
    await user.click(screen.getByRole("button", { name: "How many dot balls in this match?" }));

    expect(await screen.findByText("Could not reach match assistant.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Retry" }));

    expect(await screen.findByText("12 dot balls bowled so far.")).toBeInTheDocument();
    askSpy.mockRestore();
  });
});
