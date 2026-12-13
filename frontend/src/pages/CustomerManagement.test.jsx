import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import CustomerManagement from "./CustomerManagement.jsx";

const customerService = vi.hoisted(() => ({
  getAdminCustomerDetails: vi.fn(),
  getAdminCustomers: vi.fn(),
  updateAdminCustomer: vi.fn(),
  customerErrorMessage: vi.fn((error) => error.message),
}));

vi.mock("../services/customerService.js", () => customerService);

function renderCustomerManagement() {
  return render(
    <MemoryRouter>
      <CustomerManagement />
    </MemoryRouter>,
  );
}

describe("CustomerManagement", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    customerService.customerErrorMessage.mockImplementation(
      (error) => error.message,
    );
  });

  it("shows a loading state while the customer list is pending", async () => {
    customerService.getAdminCustomers.mockReturnValue(new Promise(() => {}));

    renderCustomerManagement();

    expect(screen.getByRole("status")).toHaveTextContent("Loading customers...");
    await waitFor(() => expect(customerService.getAdminCustomers).toHaveBeenCalled());
  });

  it("shows an error when the customer list request fails", async () => {
    customerService.getAdminCustomers.mockRejectedValue(
      new Error("Unable to load customers"),
    );

    renderCustomerManagement();

    expect(await screen.findByText("Unable to load customers")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();
  });

  it("shows the empty state when there are no customer accounts", async () => {
    customerService.getAdminCustomers.mockResolvedValue({
      count: 0,
      results: [],
    });

    renderCustomerManagement();

    expect(await screen.findByText("No customer accounts yet")).toBeInTheDocument();
    expect(
      screen.getByText("Registered customer accounts will appear here."),
    ).toBeInTheDocument();
  });
});
