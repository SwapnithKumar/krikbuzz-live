import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { Prediction } from "./Prediction";
import type { MatchInfo } from "../../types";

const match: MatchInfo = {
  id: "demo",
  name: "India XI vs Australia XI — 1st T20I",
  team_a: "India XI",
  team_b: "Australia XI",
  batting_team: "India XI",
  bowling_team: "Australia XI",
  status: "live",
  current_innings: 1,
  current_cycle: 1,
  overs_per_innings: 20,
  current_over: 1,
  next_predictable_over: 2,
  last_seq: 1,
  score: {
    runs: 4,
    wickets: 0,
    overs: "0.1",
    legal_balls: 1,
    run_rate: 24,
    target: null,
    runs_required: null,
    required_run_rate: null,
  },
  previous_over_summary: null,
  updated_at: "2026-12-21T12:00:00Z",
};

describe("Prediction", () => {
  it("prompts auth when unauthenticated fan clicks submit", async () => {
    const user = userEvent.setup();
    const onRequireAuth = vi.fn();
    render(
      <Prediction
        match={match}
        token={null}
        myPredictions={[]}
        totalPoints={0}
        exactHits={0}
        onRequireAuth={onRequireAuth}
        onSubmitted={vi.fn()}
      />,
    );
    await user.click(screen.getByRole("button", { name: "Sign in to Predict" }));
    expect(onRequireAuth).toHaveBeenCalledOnce();
  });

  it("shows locked banner when prediction already exists for target over", () => {
    render(
      <Prediction
        match={match}
        token="jwt"
        myPredictions={[
          {
            id: "p1",
            user_id: "u1",
            match_id: "demo",
            cycle: 1,
            innings: 1,
            over: 2,
            bucket: "11+",
            actual_runs: null,
            actual_bucket: null,
            points: null,
            status: "pending",
            created_at: "2026-12-21T12:00:00Z",
          },
        ]}
        totalPoints={10}
        exactHits={1}
        onRequireAuth={vi.fn()}
        onSubmitted={vi.fn()}
      />,
    );
    expect(screen.getByRole("status")).toHaveTextContent(/predicted 11\+/);
  });

  it("locks over predictions when target over has already started (e.g. final over)", () => {
    render(
      <Prediction
        match={{
          ...match,
          current_over: 20,
          next_predictable_over: 20,
          score: { ...match.score, overs: "19.1", legal_balls: 115 },
        }}
        token="jwt"
        myPredictions={[]}
        totalPoints={0}
        exactHits={0}
        onRequireAuth={vi.fn()}
        onSubmitted={vi.fn()}
      />,
    );
    expect(screen.getByRole("status")).toHaveTextContent(/Over 20 has already started/);
    expect(screen.queryByRole("button", { name: /Submit/i })).not.toBeInTheDocument();
  });

  it("locks over predictions when match has completed", () => {
    render(
      <Prediction
        match={{ ...match, status: "completed" }}
        token="jwt"
        myPredictions={[]}
        totalPoints={0}
        exactHits={0}
        onRequireAuth={vi.fn()}
        onSubmitted={vi.fn()}
      />,
    );
    expect(screen.getByRole("status")).toHaveTextContent(/match has ended/i);
    expect(screen.queryByRole("button", { name: /Submit/i })).not.toBeInTheDocument();
  });
});
