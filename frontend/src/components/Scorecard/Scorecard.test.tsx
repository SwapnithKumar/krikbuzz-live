import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { PreferencesProvider } from "../../features/prefs/PreferencesContext";
import { Scorecard } from "./Scorecard";

describe("Scorecard multi-innings", () => {
  it("renders 3 Test innings tabs with declared marker and structured dismissal", () => {
    render(
      <PreferencesProvider>
        <Scorecard
          scorecard={{
            match_id: "ind-eng-test",
            name: "India XI vs England XI — 3rd Test",
            cycle: 1,
            status: "live",
            current_innings: 3,
            last_seq: 28,
            innings: [
              {
                innings_number: 1,
                batting_team: "India XI",
                bowling_team: "England XI",
                status: "declared",
                is_declared: true,
                total_runs: 342,
                wickets: 7,
                legal_balls: 540,
                overs: "90.0",
                run_rate: 3.8,
                target: null,
                runs_required: null,
                required_run_rate: null,
                fours: 30,
                sixes: 4,
                extras: { wide: 2, no_ball: 1, bye: 4, leg_bye: 3, total: 10 },
                batting: [
                  {
                    name: "R. Sharma",
                    runs: 98,
                    balls: 140,
                    fours: 12,
                    sixes: 1,
                    strike_rate: 70.0,
                    dismissed: true,
                    wicket_type: "caught",
                    dismissal_text: "c Buttler b Wood",
                  },
                ],
                bowling: [
                  {
                    name: "M. Wood",
                    legal_balls: 120,
                    overs: "20.0",
                    maidens: 4,
                    runs_conceded: 62,
                    wickets: 3,
                    wides: 1,
                    no_balls: 0,
                    economy: 3.1,
                  },
                ],
                fall_of_wickets: [],
              },
              {
                innings_number: 2,
                batting_team: "England XI",
                bowling_team: "India XI",
                status: "completed",
                total_runs: 268,
                wickets: 10,
                legal_balls: 468,
                overs: "78.0",
                run_rate: 3.44,
                target: null,
                runs_required: null,
                required_run_rate: null,
                fours: 22,
                sixes: 2,
                extras: { wide: 1, no_ball: 0, bye: 2, leg_bye: 1, total: 4 },
                batting: [],
                bowling: [],
                fall_of_wickets: [],
              },
              {
                innings_number: 3,
                batting_team: "India XI",
                bowling_team: "England XI",
                status: "in_progress",
                total_runs: 64,
                wickets: 1,
                legal_balls: 96,
                overs: "16.0",
                run_rate: 4.0,
                target: null,
                runs_required: null,
                required_run_rate: null,
                fours: 6,
                sixes: 0,
                extras: { wide: 0, no_ball: 0, bye: 0, leg_bye: 0, total: 0 },
                batting: [],
                bowling: [],
                fall_of_wickets: [],
              },
            ],
          }}
        />
      </PreferencesProvider>,
    );

    expect(screen.getByRole("tab", { name: /Inn 1: IND 342\/7d/i })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /Inn 2: ENG 268\/10/i })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: /Inn 3: IND 64\/1/i })).toBeInTheDocument();
    expect(screen.getByText("c Buttler b Wood")).toBeInTheDocument();
    expect(screen.getByText("4")).toBeInTheDocument(); // maidens
  });
});
