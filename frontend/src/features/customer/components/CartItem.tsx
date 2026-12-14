import React from 'react';
import type { CartItem as CartItemType } from '../../../types/cart';
import { formatPaise } from '../../../lib/utils';
import { Plus, Minus, Trash2 } from 'lucide-react';

export interface CartItemProps {
  item: CartItemType;
  onUpdateQuantity: (itemId: number, newQty: number, specialInstructions?: string | null) => void;
  onRemove: (itemId: number, specialInstructions?: string | null) => void;
}

export const CartItem: React.FC<CartItemProps> = ({
  item,
  onUpdateQuantity,
  onRemove,
}) => {
  return (
    <div className="py-3 border-b border-brand-border/60 last:border-b-0 flex items-center justify-between gap-3 text-xs">
      {/* Item info */}
      <div className="flex-1 min-w-0">
        <h4 className="font-semibold text-brand-plum text-sm truncate">
          {item.menuItem.name}
        </h4>
        <div className="flex items-center gap-1.5 text-brand-muted mt-0.5 font-mono text-[11px]">
          <span>{formatPaise(item.menuItem.price_paise, false)}</span>
          <span>&times;</span>
          <span>{item.quantity}</span>
        </div>
        {item.special_instructions && (
          <div className="mt-1">
            <span className="inline-block text-[10px] text-brand-plum bg-brand-gold/25 px-1.5 py-0.5 rounded border border-brand-gold/50 max-w-full truncate">
              Note: {item.special_instructions}
            </span>
          </div>
        )}
      </div>

      {/* Quantity Controls */}
      <div className="flex items-center gap-1 bg-brand-cream border border-brand-border rounded-lg p-0.5">
        <button
          type="button"
          onClick={() => onUpdateQuantity(item.menuItem.id, item.quantity - 1, item.special_instructions)}
          className="p-1 hover:bg-brand-border/40 rounded text-brand-plum transition-colors cursor-pointer"
          aria-label={`Decrease quantity of ${item.menuItem.name}`}
        >
          {item.quantity === 1 ? (
            <Trash2 className="w-3 h-3 text-rose-600" />
          ) : (
            <Minus className="w-3 h-3" />
          )}
        </button>

        <span className="w-6 text-center font-mono font-semibold text-brand-plum text-xs">
          {item.quantity}
        </span>

        <button
          type="button"
          onClick={() => onUpdateQuantity(item.menuItem.id, item.quantity + 1, item.special_instructions)}
          className="p-1 hover:bg-brand-border/40 rounded text-brand-plum transition-colors cursor-pointer"
          aria-label={`Increase quantity of ${item.menuItem.name}`}
        >
          <Plus className="w-3.5 h-3.5" />
        </button>
      </div>

      {/* Line Total & Remove */}
      <div className="text-right min-w-[64px]">
        <div className="font-bold text-brand-plum font-mono text-sm">
          {formatPaise(item.lineTotalPaise, false)}
        </div>
        <button
          type="button"
          onClick={() => onRemove(item.menuItem.id, item.special_instructions)}
          className="text-[10px] text-brand-muted hover:text-rose-600 transition-colors mt-0.5 cursor-pointer"
        >
          Remove
        </button>
      </div>
    </div>
  );
};
