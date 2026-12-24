import { render, screen } from "@testing-library/react";
import { BallFeed } from "./BallFeed";
import type { BallEvent } from "../../types";

const sampleBall: BallEvent = {
  type: "ball",
  id: "b10",
  seq: 10,
  match_id: "demo",
  cycle: 1,
  innings: 1,
  over: 2,
  ball: 4,
  runs: 4,
  batter_runs: 4,
  extras: 0,
  extra_type: null,
  total_runs: 4,
  is_legal: true,
  wicket: false,
  wicket_type: null,
  dismissed_batter: null,
  striker: "R. Sharma",
  non_striker: "V. Kohli",
  bowler: "M. Starc",
  commentary: null,
  commentary_provider: null,
  score: {
    runs: 18,
    wickets: 0,
    overs: "1.4",
    legal_balls: 10,
    run_rate: 10.8,
    target: null,
    runs_required: null,
    required_run_rate: null,
  },
  timestamp: "2026-12-21T12:00:00Z",
};

describe("BallFeed", () => {
  it("renders empty state when no deliveries exist", () => {
    render(<BallFeed balls={[]} commentaryBySeq={{}} inningsSummary={null} />);
    expect(screen.getByText(/No deliveries yet/)).toBeInTheDocument();
  });

  it("renders ball event and attaches async AI commentary", () => {
    render(
      <BallFeed
        balls={[sampleBall]}
        commentaryBySeq={{ 10: { text: "Cracked through covers for four!", provider: "deterministic" } }}
        inningsSummary={{
          type: "innings_summary",
          match_id: "demo",
          cycle: 1,
          innings: 1,
          batting_team: "India XI",
          headline: "India XI posted 172/6.",
          highlights: ["Highlight 1", "Highlight 2", "Highlight 3"],
          provider: "deterministic",
          timestamp: "2026-12-21T12:00:00Z",
        }}
      />,
    );
    expect(screen.getByText("4")).toBeInTheDocument();
    expect(screen.getByText("Cracked through covers for four!")).toBeInTheDocument();
    expect(screen.getByText("India XI posted 172/6.")).toBeInTheDocument();
  });

  it("renders instant grounded commentary immediately when async commentary has not arrived yet", () => {
    render(<BallFeed balls={[sampleBall]} commentaryBySeq={{}} inningsSummary={null} />);
    expect(screen.queryByText(/Commentary incoming/i)).not.toBeInTheDocument();
    expect(screen.getByText(/FOUR! R\. Sharma finds the boundary off M\. Starc/i)).toBeInTheDocument();
  });
});
