import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import ProtectedRoute from "./ProtectedRoute.jsx";

const { mockUseAuth } = vi.hoisted(() => ({
  mockUseAuth: vi.fn(),
}));

vi.mock("../../context/AuthContext.jsx", () => ({
  useAuth: mockUseAuth,
}));

function renderProtectedRoute(auth) {
  mockUseAuth.mockReturnValue(auth);

  return render(
    <MemoryRouter initialEntries={["/private"]}>
      <Routes>
        <Route element={<ProtectedRoute allowedRole="customer" />}>
          <Route path="/private" element={<p>Private customer page</p>} />
        </Route>
        <Route path="/login" element={<p>Login page</p>} />
        <Route path="/unauthorized" element={<p>Unauthorized page</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("ProtectedRoute", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("redirects signed-out visitors to login", () => {
    renderProtectedRoute({ user: null, loading: false });

    expect(screen.getByText("Login page")).toBeInTheDocument();
  });

  it("redirects users with the wrong role to unauthorized", () => {
    renderProtectedRoute({
      user: { id: 1, role: "admin" },
      loading: false,
    });

    expect(screen.getByText("Unauthorized page")).toBeInTheDocument();
  });

  it("renders the protected page for an allowed role", () => {
    renderProtectedRoute({
      user: { id: 2, role: "customer" },
      loading: false,
    });

    expect(screen.getByText("Private customer page")).toBeInTheDocument();
  });
});
