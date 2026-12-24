import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { MatchesHome } from "./MatchesHome";
import type { MatchInfo } from "../../types";

const sampleMatches: MatchInfo[] = [
  {
    id: "m1",
    name: "India XI vs Australia XI — 1st T20I",
    series_name: "Krikbuzz Premier Series 2026",
    venue: "Wankhede Stadium, Mumbai",
    format: "T20",
    team_a: "India XI",
    team_b: "Australia XI",
    batting_team: "India XI",
    bowling_team: "Australia XI",
    status: "live",
    current_innings: 1,
    current_cycle: 1,
    overs_per_innings: 20,
    current_over: 5,
    next_predictable_over: 6,
    last_seq: 28,
    score: {
      runs: 46,
      wickets: 1,
      overs: "4.4",
      legal_balls: 28,
      run_rate: 9.86,
      target: null,
      runs_required: null,
      required_run_rate: null,
    },
    previous_over_summary: null,
    updated_at: "2026-12-21T12:00:00Z",
  },
];

describe("MatchesHome", () => {
  it("renders match card and opens selected match on click", async () => {
    const user = userEvent.setup();
    const onOpen = vi.fn();
    render(<MatchesHome matches={sampleMatches} onOpenMatch={onOpen} />);
    expect(screen.getAllByText("India XI vs Australia XI — 1st T20I").length).toBeGreaterThanOrEqual(1);
    expect(screen.getAllByText("46/1").length).toBeGreaterThanOrEqual(1);
    await user.click(screen.getByRole("button", { name: /Open Match Centre/i }));
    expect(onOpen).toHaveBeenCalledWith("m1");
  });
});
