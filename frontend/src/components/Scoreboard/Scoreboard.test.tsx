import { render, screen } from "@testing-library/react";
import { Scoreboard } from "./Scoreboard";
import type { BallEvent, MatchInfo } from "../../types";

const mockMatch: MatchInfo = {
  id: "demo",
  name: "Krikbuzz Premier T20",
  team_a: "India XI",
  team_b: "Australia XI",
  batting_team: "India XI",
  bowling_team: "Australia XI",
  status: "live",
  current_innings: 2,
  current_cycle: 1,
  overs_per_innings: 20,
  current_over: 13,
  next_predictable_over: 14,
  last_seq: 75,
  score: {
    runs: 112,
    wickets: 3,
    overs: "12.3",
    legal_balls: 75,
    run_rate: 8.96,
    target: 165,
    runs_required: 53,
    required_run_rate: 7.07,
  },
  previous_over_summary: {
    over: 12,
    runs: 11,
    wickets: 0,
    bowler: "M. Starc",
    balls: ["1", "4", "0", "2", "4", "0"],
  },
  updated_at: "2026-12-21T12:00:00Z",
};

const mockBall: BallEvent = {
  type: "ball",
  id: "b1",
  seq: 75,
  match_id: "demo",
  cycle: 1,
  innings: 2,
  over: 13,
  ball: 3,
  runs: 6,
  batter_runs: 6,
  extras: 0,
  extra_type: null,
  total_runs: 6,
  is_legal: true,
  wicket: false,
  wicket_type: null,
  dismissed_batter: null,
  striker: "V. Kohli",
  non_striker: "S. Yadav",
  bowler: "P. Cummins",
  commentary: "Huge six!",
  commentary_provider: "deterministic",
  score: mockMatch.score,
  timestamp: "2026-12-21T12:00:00Z",
};

describe("Scoreboard", () => {
  it("renders live score, overs, run rate, target, and recent delivery", () => {
    render(<Scoreboard match={mockMatch} recentBalls={[mockBall]} wsStatus="live" />);
    expect(screen.getByText("112/3")).toBeInTheDocument();
    expect(screen.getByText("(12.3 ov)")).toBeInTheDocument();
    expect(screen.getByText("8.96")).toBeInTheDocument();
    expect(screen.getByText("LIVE")).toBeInTheDocument();
    expect(screen.getByTitle("Over 12.3 — P. Cummins to V. Kohli")).toHaveTextContent("6");
    expect(screen.getByText("OV 13")).toBeInTheDocument();
    expect(screen.getByText(/V\. Kohli\*/)).toBeInTheDocument();
    expect(screen.getByText(/Target/)).toBeInTheDocument();
  });

  it("renders loading skeleton when match is null", () => {
    render(<Scoreboard match={null} recentBalls={[]} wsStatus="connecting" />);
    expect(screen.getByLabelText("Live scoreboard loading")).toBeInTheDocument();
  });

  it("keeps the last ball available after repeated wides and a no-ball", () => {
    const deliveries = ["wide", "wide", "no_ball", "bye", "leg_bye", null, null, null].map(
      (extra_type, i) => ({
        ...mockBall,
        id: String(i),
        seq: i + 1,
        extra_type,
        is_legal: i >= 3,
        extras: extra_type ? 1 : 0,
        batter_runs: i === 2 ? 4 : 0,
        total_runs: i === 2 ? 5 : extra_type ? 1 : 0,
      }),
    );
    const { container, rerender } = render(
      <Scoreboard match={mockMatch} recentBalls={deliveries} wsStatus="live" />,
    );
    expect(screen.getAllByText("1Wd")).toHaveLength(2);
    for (const label of ["5Nb", "1B", "1Lb", "9 runs"])
      expect(screen.getByText(label)).toBeInTheDocument();
    expect(container.querySelectorAll(".unbowled")).toHaveLength(1);
    rerender(
      <Scoreboard match={mockMatch} recentBalls={[...deliveries, mockBall]} wsStatus="live" />,
    );
    expect(container.querySelectorAll(".unbowled")).toHaveLength(0);
  });
});
