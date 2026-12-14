import React, { createContext, useContext, useState, useEffect, useMemo, useCallback } from 'react';
import type { MenuItem } from '../../../types/menu';
import type { CartItem, CartContextValue } from '../../../types/cart';

const STORAGE_KEY = 'dineflow_cart_v1';

const CartContext = createContext<CartContextValue | undefined>(undefined);

function loadCartFromStorage(): CartItem[] {
  if (typeof window === 'undefined' || !window.sessionStorage) {
    return [];
  }
  try {
    const raw = window.sessionStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];

    // Sanitize and validate every stored item
    const validItems: CartItem[] = [];
    for (const item of parsed) {
      if (
        item &&
        item.menuItem &&
        typeof item.menuItem.id === 'number' &&
        typeof item.menuItem.name === 'string' &&
        item.menuItem.name.trim().length > 0 &&
        typeof item.menuItem.price_paise === 'number' &&
        Number.isInteger(item.menuItem.price_paise) &&
        item.menuItem.price_paise > 0 &&
        item.menuItem.is_available === true &&
        typeof item.quantity === 'number' &&
        item.quantity > 0
      ) {
        // Enforce deterministic paise calculation
        const safeQty = Math.floor(item.quantity);
        const instructions =
          typeof item.special_instructions === 'string' && item.special_instructions.trim().length > 0
            ? item.special_instructions.trim()
            : null;
        validItems.push({
          menuItem: item.menuItem,
          quantity: safeQty,
          lineTotalPaise: safeQty * item.menuItem.price_paise,
          special_instructions: instructions,
        });
      }
    }
    return validItems;
  } catch (err) {
    console.warn('Failed to restore cart from sessionStorage:', err);
    return [];
  }
}

function saveCartToStorage(items: CartItem[]): void {
  if (typeof window === 'undefined' || !window.sessionStorage) {
    return;
  }
  try {
    window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(items));
  } catch (err) {
    console.warn('Failed to save cart to sessionStorage:', err);
  }
}

export const CartProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [items, setItems] = useState<CartItem[]>(() => loadCartFromStorage());

  // Keep sessionStorage in sync
  useEffect(() => {
    saveCartToStorage(items);
  }, [items]);

  const addItem = useCallback((item: MenuItem, quantity = 1, specialInstructions?: string | null) => {
    // Prevent adding unavailable items
    if (!item.is_available) {
      return;
    }

    const safeQty = Math.max(1, Math.floor(quantity));
    const cleanInstructions =
      typeof specialInstructions === 'string' && specialInstructions.trim().length > 0
        ? specialInstructions.trim()
        : null;

    setItems((prevItems) => {
      // Differentiate items by ID and special instructions
      const existingIndex = prevItems.findIndex(
        (ci) =>
          ci.menuItem.id === item.id &&
          (ci.special_instructions || null) === cleanInstructions
      );
      if (existingIndex >= 0) {
        const existing = prevItems[existingIndex];
        const newQty = existing.quantity + safeQty;
        const updatedItems = [...prevItems];
        updatedItems[existingIndex] = {
          ...existing,
          quantity: newQty,
          lineTotalPaise: newQty * existing.menuItem.price_paise,
        };
        return updatedItems;
      } else {
        return [
          ...prevItems,
          {
            menuItem: item,
            quantity: safeQty,
            lineTotalPaise: safeQty * item.price_paise,
            special_instructions: cleanInstructions,
          },
        ];
      }
    });
  }, []);

  const updateQuantity = useCallback(
    (menuItemId: number, quantity: number, specialInstructions?: string | null) => {
      const safeQty = Math.floor(quantity);
      const cleanInstructions =
        typeof specialInstructions === 'string' && specialInstructions.trim().length > 0
          ? specialInstructions.trim()
          : null;

      setItems((prevItems) => {
        if (safeQty <= 0) {
          return prevItems.filter(
            (ci) =>
              !(
                ci.menuItem.id === menuItemId &&
                (specialInstructions === undefined || (ci.special_instructions || null) === cleanInstructions)
              )
          );
        }
        return prevItems.map((ci) => {
          if (
            ci.menuItem.id === menuItemId &&
            (specialInstructions === undefined || (ci.special_instructions || null) === cleanInstructions)
          ) {
            return {
              ...ci,
              quantity: safeQty,
              lineTotalPaise: safeQty * ci.menuItem.price_paise,
            };
          }
          return ci;
        });
      });
    },
    []
  );

  const removeItem = useCallback((menuItemId: number, specialInstructions?: string | null) => {
    const cleanInstructions =
      typeof specialInstructions === 'string' && specialInstructions.trim().length > 0
        ? specialInstructions.trim()
        : null;

    setItems((prevItems) =>
      prevItems.filter(
        (ci) =>
          !(
            ci.menuItem.id === menuItemId &&
            (specialInstructions === undefined || (ci.special_instructions || null) === cleanInstructions)
          )
      )
    );
  }, []);

  const clearCart = useCallback(() => {
    setItems([]);
  }, []);

  const getItemQuantity = useCallback(
    (menuItemId: number) => {
      return items
        .filter((ci) => ci.menuItem.id === menuItemId)
        .reduce((acc, ci) => acc + ci.quantity, 0);
    },
    [items]
  );

  const reconcileWithMenu = useCallback((freshMenuItems: MenuItem[]) => {
    if (!freshMenuItems || freshMenuItems.length === 0) return;

    const freshMap = new Map<number, MenuItem>(freshMenuItems.map((item) => [item.id, item]));

    setItems((prevItems) => {
      let changed = false;
      const reconciled: CartItem[] = [];

      for (const cartItem of prevItems) {
        const freshItem = freshMap.get(cartItem.menuItem.id);
        // If dish no longer exists in menu (deleted), drop it
        if (!freshItem) {
          changed = true;
          continue;
        }
        // If dish is no longer available (sold out), drop it
        if (!freshItem.is_available) {
          changed = true;
          continue;
        }
        // If price or name changed in backend, use fresh authoritative dish data
        const priceChanged = freshItem.price_paise !== cartItem.menuItem.price_paise;
        const nameChanged = freshItem.name !== cartItem.menuItem.name;
        if (priceChanged || nameChanged) {
          changed = true;
          reconciled.push({
            menuItem: freshItem,
            quantity: cartItem.quantity,
            lineTotalPaise: cartItem.quantity * freshItem.price_paise,
            special_instructions: cartItem.special_instructions || null,
          });
        } else {
          reconciled.push(cartItem);
        }
      }

      return changed ? reconciled : prevItems;
    });
  }, []);

  const { totalItemCount, subtotalPaise } = useMemo(() => {
    let count = 0;
    let subtotal = 0;
    for (const item of items) {
      count += item.quantity;
      subtotal += item.lineTotalPaise;
    }
    return { totalItemCount: count, subtotalPaise: subtotal };
  }, [items]);

  const value = useMemo<CartContextValue>(
    () => ({
      items,
      totalItemCount,
      subtotalPaise,
      addItem,
      updateQuantity,
      removeItem,
      clearCart,
      getItemQuantity,
      reconcileWithMenu,
    }),
    [
      items,
      totalItemCount,
      subtotalPaise,
      addItem,
      updateQuantity,
      removeItem,
      clearCart,
      getItemQuantity,
      reconcileWithMenu,
    ]
  );

  return <CartContext.Provider value={value}>{children}</CartContext.Provider>;
};

export function useCart(): CartContextValue {
  const context = useContext(CartContext);
  if (!context) {
    throw new Error('useCart must be used within a CartProvider');
  }
  return context;
}
