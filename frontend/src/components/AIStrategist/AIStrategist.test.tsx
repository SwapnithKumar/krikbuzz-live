import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { AIStrategist } from "./AIStrategist";

describe("AIStrategist", () => {
  it("renders all four evidence-separated sections and disclaimer", () => {
    render(
      <AIStrategist
        report={{
          match_id: "demo",
          format: "T20",
          data_source: "demo_simulation",
          provider: "deterministic",
          headline: "T20 Strategic Briefing",
          direct_answer: "Keep wickets in hand.",
          verified_stats: ["India XI: 120/2 in 14.0"],
          calculated_insights: ["Current Run Rate: 8.57 per over."],
          model_estimates: ["Estimated win probability: 68%."],
          tactical_suggestions: ["Target 45 runs in the next 5 overs."],
          disclaimer: "Probabilities are estimates only.",
        }}
      />,
    );

    expect(screen.getByText("Match stats")).toBeInTheDocument();
    expect(screen.getByText("Calculated Insights")).toBeInTheDocument();
    expect(screen.getByText("Model Estimates")).toBeInTheDocument();
    expect(screen.getByText("Tactical Suggestions")).toBeInTheDocument();
    expect(screen.getByText(/India XI: 120\/2/)).toBeInTheDocument();
    expect(screen.getByText("Probabilities are estimates only.")).toBeInTheDocument();
  });

  it("renders skeleton loading state and empty state", () => {
    const { rerender } = render(<AIStrategist report={null} loading={true} />);
    expect(screen.getByLabelText("Loading AI Cricket Strategist")).toBeInTheDocument();
    expect(screen.getByText(/Preparing match insights/i)).toBeInTheDocument();

    rerender(<AIStrategist report={null} loading={false} />);
    expect(screen.getByText("AI strategy insights will appear here shortly.")).toBeInTheDocument();
  });
});
