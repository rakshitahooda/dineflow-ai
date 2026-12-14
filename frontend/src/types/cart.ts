import type { MenuItem } from './menu';

export interface CartItem {
  menuItem: MenuItem;
  quantity: number;
  lineTotalPaise: number;
  special_instructions?: string | null;
}

export interface CartContextValue {
  items: CartItem[];
  totalItemCount: number;
  subtotalPaise: number;
  addItem: (item: MenuItem, quantity?: number, specialInstructions?: string | null) => void;
  updateQuantity: (menuItemId: number, quantity: number, specialInstructions?: string | null) => void;
  removeItem: (menuItemId: number, specialInstructions?: string | null) => void;
  clearCart: () => void;
  getItemQuantity: (menuItemId: number) => number;
  reconcileWithMenu: (freshMenuItems: MenuItem[]) => void;
}
