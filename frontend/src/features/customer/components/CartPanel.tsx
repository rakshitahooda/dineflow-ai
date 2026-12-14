import React from 'react';
import { useCart } from '../context/CartContext';
import { CartItem } from './CartItem';
import { formatPaise } from '../../../lib/utils';
import { ShoppingBag, RotateCcw, ArrowRight } from 'lucide-react';
import { Badge } from '../../../components/ui/Badge';

export interface CartPanelProps {
  onCloseMobileDrawer?: () => void;
  isMobileModal?: boolean;
  onProceedToCheckout?: () => void;
}

export const CartPanel: React.FC<CartPanelProps> = ({
  onCloseMobileDrawer,
  isMobileModal = false,
  onProceedToCheckout,
}) => {
  const { items, totalItemCount, subtotalPaise, updateQuantity, removeItem, clearCart } =
    useCart();

  const isEmpty = items.length === 0;

  return (
    <div
      className={`flex flex-col bg-white border border-brand-border rounded-xl shadow-xs overflow-hidden ${
        isMobileModal ? 'h-full max-h-[85vh]' : 'sticky top-24'
      }`}
    >
      {/* Cart Header */}
      <div className="p-4 border-b border-brand-border bg-brand-cream/60 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <div className="w-8 h-8 rounded-lg bg-brand-plum text-brand-gold flex items-center justify-center">
            <ShoppingBag className="w-4 h-4" />
          </div>
          <div>
            <h3 className="text-sm font-semibold text-brand-plum leading-none">
              Your Order
            </h3>
            <span className="text-[11px] text-brand-muted mt-0.5 inline-block">
              Review before you place your order
            </span>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <Badge variant="gold" size="sm" className="font-mono text-xs">
            {totalItemCount} {totalItemCount === 1 ? 'item' : 'items'}
          </Badge>

          {!isEmpty && (
            <button
              type="button"
              onClick={clearCart}
              title="Clear entire cart"
              className="text-[11px] text-brand-muted hover:text-rose-600 transition-colors inline-flex items-center gap-1 p-1 cursor-pointer"
            >
              <RotateCcw className="w-3 h-3" />
              <span className="hidden sm:inline">Clear</span>
            </button>
          )}
        </div>
      </div>

      {/* Cart Items List */}
      <div className="flex-1 overflow-y-auto p-4 max-h-[380px] min-h-[160px]">
        {isEmpty ? (
          <div className="h-full flex flex-col items-center justify-center text-center py-8 space-y-2.5">
            <div className="w-10 h-10 rounded-full bg-brand-cream border border-brand-border flex items-center justify-center text-brand-muted">
              <ShoppingBag className="w-5 h-5 text-brand-muted/70" />
            </div>
            <div className="space-y-1">
              <p className="text-xs font-semibold text-brand-plum">Your cart is empty</p>
              <p className="text-[11px] text-brand-muted max-w-[200px] mx-auto">
                Select dishes from the menu to start your order.
              </p>
            </div>
          </div>
        ) : (
          <div className="divide-y divide-brand-border/40">
            {items.map((cartItem) => (
              <CartItem
                key={cartItem.menuItem.id}
                item={cartItem}
                onUpdateQuantity={updateQuantity}
                onRemove={removeItem}
              />
            ))}
          </div>
        )}
      </div>

      {/* Cart Footer & Financial Summary */}
      <div className="p-4 border-t border-brand-border bg-brand-cream/30 space-y-3">
        <div className="space-y-1.5 text-xs">
          <div className="flex justify-between text-brand-muted">
            <span>Items Subtotal</span>
            <span className="font-mono font-medium text-brand-plum">
              {formatPaise(subtotalPaise)}
            </span>
          </div>
          <div className="flex justify-between text-brand-muted text-[11px]">
            <span>GST (5%)</span>
            <span className="font-mono text-brand-muted/80">Confirmed at checkout</span>
          </div>
          <div className="flex justify-between items-baseline pt-2 border-t border-brand-border/60">
            <div>
              <span className="font-semibold text-brand-plum text-sm block">Subtotal</span>
              <span className="text-[10px] text-brand-muted">Tax is confirmed when you place your order</span>
            </div>
            <span className="font-mono font-bold text-brand-plum text-base">
              {formatPaise(subtotalPaise)}
            </span>
          </div>
        </div>

        {/* Action Button */}
        <div>
          <button
            type="button"
            disabled={isEmpty}
            onClick={onProceedToCheckout}
            className="w-full inline-flex items-center justify-center gap-2 py-2.5 px-4 rounded-xl text-xs font-semibold bg-brand-plum text-brand-cream hover:bg-brand-plum-light disabled:opacity-40 disabled:cursor-not-allowed transition-colors shadow-xs cursor-pointer"
          >
            <span>Review order</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </button>
          <p className="text-[10px] text-center text-brand-muted mt-1.5">
            Check dishes, table and total next
          </p>
        </div>

        {isMobileModal && onCloseMobileDrawer && (
          <button
            type="button"
            onClick={onCloseMobileDrawer}
            className="w-full py-2 text-center text-xs text-brand-muted hover:text-brand-plum font-medium cursor-pointer"
          >
            Continue Browsing Menu
          </button>
        )}
      </div>
    </div>
  );
};
