import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { AnalyticsPanel } from "./AnalyticsPanel";

describe("AnalyticsPanel", () => {
  it("shows simulated estimate notice and switches between Wagon Wheel, Pitch Map, and Matchups", async () => {
    const user = userEvent.setup();
    render(
      <AnalyticsPanel
        analytics={{
          match_id: "demo",
          format: "T20",
          data_source: "demo_simulation",
          spatial_telemetry_mode: "simulated_estimate",
          turning_points: [
            {
              kind: "wicket",
              innings: 1,
              over_ball: "1.2",
              title: "Wicket: R. Sharma",
              detail: "M. Starc struck",
              impact_score: 80,
            },
          ],
          innings: [
            {
              innings_number: 1,
              batting_team: "India XI",
              bowling_team: "Australia XI",
              batters: [
                {
                  name: "V. Kohli",
                  runs: 24,
                  balls: 14,
                  dots: 3,
                  fours: 3,
                  sixes: 1,
                  strike_rate: 171.4,
                  dot_pct: 21.4,
                  boundary_pct: 75.0,
                  phase_runs: { powerplay: 24 },
                },
              ],
              bowlers: [],
              phases: [
                {
                  phase: "powerplay",
                  overs: "2.0",
                  runs: 24,
                  wickets: 1,
                  run_rate: 12.0,
                  fours: 3,
                  sixes: 1,
                  dots: 3,
                },
              ],
              matchups: [
                {
                  batter: "V. Kohli",
                  bowler: "M. Starc",
                  runs: 14,
                  balls: 6,
                  dismissals: 0,
                  strike_rate: 233.3,
                },
              ],
              partnerships: [
                { wicket: 1, runs: 24, balls: 12, unbroken: true, batters: [{ name: "V. Kohli", runs: 24, balls: 12 }] },
              ],
              wagon_wheel: [
                {
                  seq: 1,
                  over_ball: "0.1",
                  batter: "V. Kohli",
                  bowler: "M. Starc",
                  runs: 4,
                  zone: "Cover",
                  angle: 110,
                  distance: 0.85,
                },
              ],
              wagon_zones: { Cover: 12, "Long Off": 8 },
              pitch_map: [
                {
                  seq: 1,
                  over_ball: "0.1",
                  bowler: "M. Starc",
                  batter: "V. Kohli",
                  line: "off",
                  length: "full",
                  runs: 4,
                  wicket: false,
                },
              ],
            },
          ],
        }}
      />,
    );

    expect(screen.getByText(/simulated estimates/i)).toBeInTheDocument();
    expect(screen.getByLabelText("Wagon wheel shot chart")).toBeInTheDocument();
    expect(screen.getByText("Wicket: R. Sharma")).toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: "Pitch Map" }));
    expect(screen.getByLabelText("Pitch line and length map")).toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: "Matchups" }));
    expect(screen.getByText("233.3")).toBeInTheDocument();

    // Verify anchored batter dropdown opens and selects batter
    await user.click(screen.getByRole("combobox", { name: "Filter by batter" }));
    expect(screen.getByRole("listbox", { name: "Filter by batter" })).toBeInTheDocument();
    await user.click(screen.getByRole("option", { name: "V. Kohli" }));
    expect(screen.getByRole("combobox", { name: "Filter by batter" })).toHaveTextContent("V. Kohli");
  });
});
