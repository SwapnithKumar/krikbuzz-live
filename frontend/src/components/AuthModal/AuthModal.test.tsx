import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "../../services/api";
import { AuthModal } from "./AuthModal";

const mockLogin = vi.fn();
const mockSignup = vi.fn();

vi.mock("../../features/auth/AuthContext", () => ({
  useAuth: () => ({
    user: null,
    token: null,
    login: mockLogin,
    signup: mockSignup,
    logout: vi.fn(),
  }),
}));

describe("AuthModal", () => {
  beforeEach(() => {
    mockLogin.mockReset();
    mockSignup.mockReset();
    HTMLDialogElement.prototype.showModal = vi.fn(function (this: HTMLDialogElement) {
      this.setAttribute("open", "");
    });
    HTMLDialogElement.prototype.close = vi.fn(function (this: HTMLDialogElement) {
      this.removeAttribute("open");
    });
  });

  it("switches between Log In and Sign Up tabs and submits login", async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    mockLogin.mockResolvedValueOnce(undefined);

    render(<AuthModal open={true} onClose={onClose} />);
    expect(screen.getByText("Sign in to Krikbuzz Live")).toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: "Sign Up" }));
    expect(screen.getByText("Create your Fan Account")).toBeInTheDocument();
    expect(screen.getByPlaceholderText("Cricket Fan")).toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: "Log In" }));
    await user.type(screen.getByPlaceholderText("fan@example.com"), "fan@krikbuzz.live");
    await user.type(screen.getByPlaceholderText("Your password"), "password123");
    await user.click(screen.getByRole("button", { name: "Log In" }));

    expect(mockLogin).toHaveBeenCalledWith("fan@krikbuzz.live", "password123");
    expect(onClose).toHaveBeenCalledOnce();
  });

  it("displays API error when login fails", async () => {
    const user = userEvent.setup();
    mockLogin.mockRejectedValueOnce(new ApiError(401, "Invalid credentials"));

    render(<AuthModal open={true} onClose={vi.fn()} />);
    await user.type(screen.getByPlaceholderText("fan@example.com"), "bad@krikbuzz.live");
    await user.type(screen.getByPlaceholderText("Your password"), "wrongpass");
    await user.click(screen.getByRole("button", { name: "Log In" }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Invalid credentials");
  });
});
