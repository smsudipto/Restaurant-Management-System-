import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
} from "react";
import { useAuth } from "./AuthContext.jsx";
import {
  addCartItem,
  clearCart,
  getCart,
  removeCartItem,
  updateCartItem,
} from "../services/cartService.js";

const CartContext = createContext(null);

export function CartProvider({ children }) {
  const { user } = useAuth();
  const [cart, setCart] = useState(null);
  const [loading, setLoading] = useState(user?.role === "customer");
  const [error, setError] = useState("");
  const activeUserId = useRef(null);
  const requestVersion = useRef(0);
  const mutationQueue = useRef(Promise.resolve());

  const refreshCart = useCallback(async () => {
    const ownerId = user?.role === "customer" ? user.id : null;
    if (!ownerId) {
      setCart(null);
      setError("");
      setLoading(false);
      return null;
    }

    const version = ++requestVersion.current;
    setLoading(true);
    setError("");
    try {
      const currentCart = await getCart();
      if (
        version === requestVersion.current &&
        activeUserId.current === ownerId
      ) {
        setCart(currentCart);
      }
      return currentCart;
    } catch (requestError) {
      if (
        version === requestVersion.current &&
        activeUserId.current === ownerId
      ) {
        setError(requestError);
      }
      throw requestError;
    } finally {
      if (
        version === requestVersion.current &&
        activeUserId.current === ownerId
      ) {
        setLoading(false);
      }
    }
  }, [user?.id, user?.role]);

  useEffect(() => {
    const ownerId = user?.role === "customer" ? user.id : null;
    activeUserId.current = ownerId;
    requestVersion.current += 1;
    mutationQueue.current = Promise.resolve();

    if (!ownerId) {
      setCart(null);
      setError("");
      setLoading(false);
      return undefined;
    }

    setCart(null);
    refreshCart().catch((requestError) => {
      if (activeUserId.current === ownerId) {
        setError(requestError);
      }
    });
    return undefined;
  }, [refreshCart, user?.id, user?.role]);

  const mutateCart = useCallback(
    (operation) => {
      const ownerId = user?.role === "customer" ? user.id : null;
      if (!ownerId) {
        return Promise.reject(new Error("A customer account is required."));
      }

      const result = mutationQueue.current.then(async () => {
        requestVersion.current += 1;
        const updatedCart = await operation();
        if (activeUserId.current === ownerId) {
          setCart(updatedCart);
          setError("");
        }
        return updatedCart;
      });
      mutationQueue.current = result.catch(() => {});
      return result;
    },
    [user?.id, user?.role],
  );

  const addItem = useCallback(
    (foodId, quantity = 1) =>
      mutateCart(() => addCartItem(foodId, quantity)),
    [mutateCart],
  );
  const updateItem = useCallback(
    (itemId, quantity) =>
      mutateCart(() => updateCartItem(itemId, quantity)),
    [mutateCart],
  );
  const removeItem = useCallback(
    (itemId) => mutateCart(() => removeCartItem(itemId)),
    [mutateCart],
  );
  const emptyCart = useCallback(
    () => mutateCart(async () => (await clearCart()).cart),
    [mutateCart],
  );
  const markCartEmpty = useCallback(() => {
    requestVersion.current += 1;
    setCart((currentCart) =>
      currentCart
        ? {
            ...currentCart,
            items: [],
            subtotal: "0.00",
            total: "0.00",
            total_items: 0,
          }
        : currentCart,
    );
    setError("");
  }, []);

  return (
    <CartContext.Provider
      value={{
        cart,
        loading,
        error,
        refreshCart,
        addItem,
        updateItem,
        removeItem,
        clearCart: emptyCart,
        markCartEmpty,
      }}
    >
      {children}
    </CartContext.Provider>
  );
}

export function useCart() {
  const context = useContext(CartContext);
  if (!context) {
    throw new Error("useCart must be used within a CartProvider.");
  }
  return context;
}
