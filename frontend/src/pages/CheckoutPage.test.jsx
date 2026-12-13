import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import CheckoutPage from "./CheckoutPage.jsx";

const cartContext = vi.hoisted(() => ({ current: null }));
const checkoutServices = vi.hoisted(() => ({
  createOrder: vi.fn(),
  orderErrorMessage: vi.fn((error) => error.message),
  cartErrorMessage: vi.fn((error) => error.message),
  getAvailableTables: vi.fn(),
  tableErrorMessage: vi.fn((error) => error.message),
}));

vi.mock("../context/CartContext.jsx", () => ({
  useCart: () => cartContext.current,
}));

vi.mock("../services/orderService.js", () => ({
  createOrder: checkoutServices.createOrder,
  orderErrorMessage: checkoutServices.orderErrorMessage,
}));

vi.mock("../services/cartService.js", () => ({
  cartErrorMessage: checkoutServices.cartErrorMessage,
}));

vi.mock("../services/tableService.js", () => ({
  getAvailableTables: checkoutServices.getAvailableTables,
  tableErrorMessage: checkoutServices.tableErrorMessage,
}));

function renderCheckoutPage() {
  return render(
    <MemoryRouter initialEntries={["/checkout"]}>
      <Routes>
        <Route path="/checkout" element={<CheckoutPage />} />
        <Route path="/cart" element={<p>Cart destination</p>} />
        <Route path="/my-orders/:id" element={<p>Order destination</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("CheckoutPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    checkoutServices.orderErrorMessage.mockImplementation(
      (error) => error.message,
    );
    checkoutServices.cartErrorMessage.mockImplementation(
      (error) => error.message,
    );
    checkoutServices.tableErrorMessage.mockImplementation(
      (error) => error.message,
    );
    checkoutServices.getAvailableTables.mockResolvedValue([
      { id: 11, table_number: "T-11", seating_capacity: 4 },
    ]);
    checkoutServices.createOrder.mockResolvedValue({
      id: 42,
      order_number: "ORD-2026-TEST",
    });
    cartContext.current = {
      cart: {
        items: [{
          id: 3,
          food_name: "Test burger",
          food_image: null,
          unit_price: "10.00",
          quantity: 1,
          item_subtotal: "10.00",
          is_available: true,
        }],
        total_items: 1,
        subtotal: "10.00",
        total: "10.00",
      },
      refreshCart: vi.fn().mockResolvedValue({
        items: [{
          id: 3,
          food_name: "Test burger",
          is_available: true,
        }],
      }),
      markCartEmpty: vi.fn(),
    };
  });

  it("shows a loading state while refreshing the cart", () => {
    cartContext.current.refreshCart.mockReturnValue(new Promise(() => {}));

    renderCheckoutPage();

    expect(screen.getByRole("status")).toHaveTextContent("Loading checkout...");
  });

  it("shows an error and retry action when loading the cart fails", async () => {
    cartContext.current.refreshCart.mockRejectedValue(
      new Error("Cart service unavailable"),
    );

    renderCheckoutPage();

    expect(
      await screen.findByText("Cart service unavailable"),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Try again" })).toBeInTheDocument();
  });

  it("redirects to the cart when the backend cart is empty", async () => {
    cartContext.current.refreshCart.mockResolvedValue({ items: [] });

    renderCheckoutPage();

    await waitFor(() => {
      expect(screen.getByText("Cart destination")).toBeInTheDocument();
    });
  });

  it("submits the selected available table with the order", async () => {
    renderCheckoutPage();

    fireEvent.change(
      await screen.findByRole("combobox", { name: "Select an available table" }),
      { target: { value: "11" } },
    );
    fireEvent.click(screen.getByRole("button", { name: "Place Order" }));

    await waitFor(() => {
      expect(checkoutServices.createOrder).toHaveBeenCalledWith(11);
      expect(screen.getByText("Order destination")).toBeInTheDocument();
    });
  });
});
