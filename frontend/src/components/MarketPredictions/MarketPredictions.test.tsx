import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ApiError, api } from "../../services/api";
import type { MarketPredictionRecord, PredictionMarket } from "../../types";
import { MarketPredictions } from "./MarketPredictions";

const MARKETS: PredictionMarket[] = [
  {
    market_type: "match_winner",
    title: "Match Winner",
    options: ["India XI", "Australia XI"],
    points: 20,
    locked: false,
  },
];

describe("MarketPredictions", () => {
  it("prompts auth when signed-out user clicks an option", async () => {
    const user = userEvent.setup();
    const onRequireAuth = vi.fn();
    render(
      <MarketPredictions
        matchId="demo"
        markets={MARKETS}
        myPicks={[]}
        token={null}
        onRequireAuth={onRequireAuth}
        onSubmitted={vi.fn()}
      />,
    );

    await user.click(screen.getByRole("button", { name: "India XI" }));
    expect(onRequireAuth).toHaveBeenCalledOnce();
  });

  it("shows immediate saving state on clicked option and calls onSubmitted", async () => {
    const user = userEvent.setup();
    let resolveSubmit!: (val: MarketPredictionRecord) => void;
    const spy = vi.spyOn(api, "submitMarketPrediction").mockImplementation(
      () =>
        new Promise<MarketPredictionRecord>((resolve) => {
          resolveSubmit = resolve;
        }),
    );
    const onSubmitted = vi.fn();

    render(
      <MarketPredictions
        matchId="demo"
        currentInnings={2}
        markets={MARKETS}
        myPicks={[]}
        token="jwt"
        onRequireAuth={vi.fn()}
        onSubmitted={onSubmitted}
      />,
    );

    await user.click(screen.getByRole("button", { name: "India XI" }));
    expect(spy).toHaveBeenCalledWith(
      "demo",
      { market_type: "match_winner", selection: "India XI", innings: 2 },
      "jwt",
    );
    expect(screen.getByRole("button", { name: /Saving India XI/i })).toBeDisabled();

    await act(async () => {
      resolveSubmit({
        id: "mp1",
        market_type: "match_winner",
        selection: "India XI",
        innings: 1,
        status: "pending",
        points: 0,
        created_at: "2026-12-23T12:00:00Z",
      });
    });

    await vi.waitFor(() => expect(onSubmitted).toHaveBeenCalledOnce());
    spy.mockRestore();
  });

  it("shows inline error alert if market prediction fails", async () => {
    const user = userEvent.setup();
    const spy = vi
      .spyOn(api, "submitMarketPrediction")
      .mockRejectedValueOnce(new ApiError(409, "Market locked"));

    render(
      <MarketPredictions
        matchId="demo"
        markets={MARKETS}
        myPicks={[]}
        token="jwt"
        onRequireAuth={vi.fn()}
        onSubmitted={vi.fn()}
      />,
    );

    await user.click(screen.getByRole("button", { name: "India XI" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Market locked");
    spy.mockRestore();
  });
});
