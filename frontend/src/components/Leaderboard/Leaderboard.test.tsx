import { render, screen } from "@testing-library/react";
import { Leaderboard } from "./Leaderboard";

describe("Leaderboard", () => {
  it("renders empty message when no predictions are scored", () => {
    render(<Leaderboard entries={[]} />);
    expect(screen.getByText(/No scored predictions yet/)).toBeInTheDocument();
  });

  it("renders ranked entries with accuracy and highlights current user", () => {
    render(
      <Leaderboard
        currentUserId="u1"
        entries={[
          {
            rank: 1,
            user_id: "u1",
            username: "Alice",
            total_points: 20,
            correct_predictions: 2,
            total_predictions: 2,
            accuracy_pct: 100,
          },
          {
            rank: 2,
            user_id: "u2",
            username: "Bob",
            total_points: 6,
            correct_predictions: 0,
            total_predictions: 2,
            accuracy_pct: 0,
          },
        ]}
      />,
    );
    expect(screen.getByText("Alice")).toBeInTheDocument();
    expect(screen.getByText("You")).toBeInTheDocument();
    expect(screen.getByText("20")).toBeInTheDocument();
    expect(screen.getByText("100%")).toBeInTheDocument();
  });
});
