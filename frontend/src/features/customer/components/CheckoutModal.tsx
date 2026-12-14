import React, { useRef, useState, useEffect } from 'react';
import { useAccessibleDialog } from '../../../hooks/useAccessibleDialog';
import { useCart } from '../context/CartContext';
import { apiClient, ApiClientError } from '../../../services/apiClient';
import type { Order, OrderCreate, OrderItemInput } from '../../../types/order';
import { formatPaise } from '../../../lib/utils';
import {
  X,
  UtensilsCrossed,
  AlertCircle,
  Loader2,
  ArrowRight,
  Info,
} from 'lucide-react';
import { Badge } from '../../../components/ui/Badge';

export interface CheckoutModalProps {
  isOpen: boolean;
  onClose: () => void;
  onOrderSuccess: (order: Order) => void;
}

export const CheckoutModal: React.FC<CheckoutModalProps> = ({
  isOpen,
  onClose,
  onOrderSuccess,
}) => {
  const { items, subtotalPaise } = useCart();

  const [tableNumber, setTableNumber] = useState('');
  const [customerName, setCustomerName] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isUncertain, setIsUncertain] = useState(false);
  const panelRef = useRef<HTMLDivElement>(null);
  useAccessibleDialog(panelRef, isOpen, !isSubmitting, onClose);

  // Reset submission state and errors whenever the modal is opened
  useEffect(() => {
    if (isOpen) {
      setIsSubmitting(false);
      setError(null);
      setIsUncertain(false);
    }
  }, [isOpen]);

  if (!isOpen) return null;

  const isEmpty = items.length === 0;

  // Estimated 5% GST using integer paise half-up rounding (matching backend billing engine)
  const estimatedTaxPaise = Math.round(subtotalPaise * 0.05);
  const estimatedTotalPaise = subtotalPaise + estimatedTaxPaise;

  const handleSubmitOrder = async (e?: React.FormEvent | React.MouseEvent) => {
    if (e) e.preventDefault();
    if (isEmpty || isSubmitting) return;

    setError(null);
    setIsUncertain(false);
    setIsSubmitting(true);

    try {
      // Consolidate items sharing the same menu_item_id to satisfy backend unique item constraint
      const consolidatedMap = new Map<number, OrderItemInput>();
      for (const cartItem of items) {
        const id = cartItem.menuItem.id;
        const existing = consolidatedMap.get(id);
        const currentInstruction = cartItem.special_instructions?.trim() || null;

        if (existing) {
          existing.quantity += cartItem.quantity;
          if (currentInstruction) {
            existing.special_instructions = existing.special_instructions
              ? `${existing.special_instructions}, ${currentInstruction}`
              : currentInstruction;
          }
        } else {
          consolidatedMap.set(id, {
            menu_item_id: id,
            quantity: cartItem.quantity,
            special_instructions: currentInstruction,
          });
        }
      }

      const payload: OrderCreate = {
        table_number: tableNumber.trim() ? tableNumber.trim() : null,
        customer_name: customerName.trim() ? customerName.trim() : null,
        items: Array.from(consolidatedMap.values()),
      };

      // Authoritative order placement via POST /api/orders
      const createdOrder = await apiClient.createOrder(payload);

      // Successfully placed: invoke parent callback to clear cart and display confirmation
      onOrderSuccess(createdOrder);
    } catch (err) {
      if (err instanceof ApiClientError) {
        if (err.status === 400) {
          setError(
            err.message ||
              'One or more items in your cart are currently sold out. Please review the menu and update your cart.'
          );
        } else if (err.status === 404) {
          setError(
            err.message || 'One or more items in your cart could not be found in our menu catalog.'
          );
        } else if (err.status === 422) {
          setError(err.message || 'Validation error occurred while creating your order.');
        } else {
          setError(err.message || 'An error occurred while placing your order. Please try again.');
        }
      } else {
        // A network failure after submit is ambiguous: the kitchen may already
        // have accepted this order. Keep the cart and warn against resubmitting.
        setIsUncertain(true);
        setError(
          'We could not confirm whether this order was placed. Your cart is still here, so please do not place the order again yet. Reconnect, then check with staff or your order tracking before trying again.'
        );
      }
      setIsSubmitting(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-4 bg-brand-plum/60 backdrop-blur-xs animate-in fade-in duration-200"
      onClick={isSubmitting ? undefined : onClose}
      role="dialog"
      aria-modal="true"
      aria-labelledby="checkout-modal-title"
    >
      <div
        ref={panelRef}
        tabIndex={-1}
        className="w-full max-w-xl bg-white rounded-2xl shadow-2xl border border-brand-border overflow-hidden flex flex-col max-h-[92vh] animate-in zoom-in-95 duration-200 outline-none"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="p-4 sm:p-5 border-b border-brand-border bg-brand-cream/60 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-brand-plum text-brand-gold flex items-center justify-center shadow-xs">
              <UtensilsCrossed className="w-5 h-5" />
            </div>
            <div>
              <h2 id="checkout-modal-title" className="text-base sm:text-lg font-bold text-brand-plum leading-tight">
                Review your order
              </h2>
              <p className="text-xs text-brand-muted mt-0.5">
                Confirm your dishes, table information and guest details
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            disabled={isSubmitting}
            className="p-1.5 rounded-lg text-brand-muted hover:text-brand-plum hover:bg-brand-cream transition-colors disabled:opacity-40 cursor-pointer"
            aria-label="Close checkout review"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content Body */}
        <form onSubmit={handleSubmitOrder} className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-5">
          {/* Error Alert */}
          {error && (
            <div role="alert" className={`rounded-xl border p-3.5 text-xs flex items-start justify-between gap-3 animate-in fade-in duration-150 ${isUncertain ? 'border-amber-300 bg-amber-50 text-amber-900' : 'border-rose-200 bg-rose-50/80 text-rose-800'}`}>
              <div className="flex items-start gap-2.5">
                <AlertCircle className="w-4 h-4 text-rose-600 mt-0.5 shrink-0" />
                <div>
                  <p className={`font-semibold ${isUncertain ? 'text-amber-950' : 'text-rose-900'}`}>{isUncertain ? 'Order status not confirmed' : 'Order Submission Notice'}</p>
                  <p className={`mt-0.5 leading-relaxed ${isUncertain ? 'text-amber-900' : 'text-rose-800/90'}`}>{error}</p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setError(null)}
                className="text-rose-600 hover:text-rose-900 p-1"
                aria-label="Dismiss order error"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>
          )}

          {/* Guest / Table Information Card */}
          <div className="space-y-3 bg-brand-cream/30 p-4 rounded-xl border border-brand-border/70">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-brand-muted">
              Dining Details
            </h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
              <div>
                <label htmlFor="checkout-table" className="block text-xs font-medium text-brand-plum mb-1">
                  Table Identifier <span className="text-brand-muted font-normal">(Optional)</span>
                </label>
                <input
                  id="checkout-table"
                  type="text"
                  maxLength={20}
                  value={tableNumber}
                  onChange={(e) => setTableNumber(e.target.value)}
                  disabled={isSubmitting}
                  placeholder="e.g. Table 4, T-12, Bar"
                  className="w-full px-3 py-2 text-xs text-brand-plum bg-white border border-brand-border rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-gold/60 focus:border-brand-plum transition-all disabled:opacity-50"
                />
              </div>

              <div>
                <label htmlFor="checkout-name" className="block text-xs font-medium text-brand-plum mb-1">
                  Customer Name <span className="text-brand-muted font-normal">(Optional)</span>
                </label>
                <input
                  id="checkout-name"
                  type="text"
                  maxLength={100}
                  value={customerName}
                  onChange={(e) => setCustomerName(e.target.value)}
                  disabled={isSubmitting}
                  placeholder="e.g. Rahul Sharma"
                  className="w-full px-3 py-2 text-xs text-brand-plum bg-white border border-brand-border rounded-lg focus:outline-none focus:ring-2 focus:ring-brand-gold/60 focus:border-brand-plum transition-all disabled:opacity-50"
                />
              </div>
            </div>
          </div>

          {/* Itemized Cart Review */}
          <div className="space-y-2.5">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-brand-muted">
                Order Items ({items.length})
              </h3>
              <Badge variant="plum" size="sm" className="font-mono text-[10px]">
                {items.reduce((acc, curr) => acc + curr.quantity, 0)} total servings
              </Badge>
            </div>

            {isEmpty ? (
              <div className="text-center py-8 bg-brand-cream/20 rounded-xl border border-dashed border-brand-border text-xs text-brand-muted">
                Your cart is empty. Please add items before checking out.
              </div>
            ) : (
              <div className="divide-y divide-brand-border/60 border border-brand-border rounded-xl bg-white overflow-hidden max-h-56 overflow-y-auto">
                {items.map((ci) => (
                  <div
                    key={`${ci.menuItem.id}-${ci.special_instructions || 'plain'}`}
                    className="p-3 flex items-center justify-between gap-3 text-xs"
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-brand-plum truncate">
                          {ci.menuItem.name}
                        </span>
                        <span className="text-[10px] text-brand-muted uppercase tracking-wider">
                          ({ci.menuItem.category})
                        </span>
                      </div>
                      <div className="flex items-center gap-2 text-[11px] text-brand-muted mt-0.5">
                        <span className="font-mono">
                          {ci.quantity} &times; {formatPaise(ci.menuItem.price_paise, false)}
                        </span>
                        {ci.special_instructions && (
                          <span className="inline-block px-1.5 py-0.2 text-[10px] bg-brand-gold/25 text-brand-plum rounded border border-brand-gold/40 truncate max-w-[200px]">
                            Note: {ci.special_instructions}
                          </span>
                        )}
                      </div>
                    </div>

                    <div className="text-right font-mono font-bold text-brand-plum text-xs shrink-0">
                      {formatPaise(ci.lineTotalPaise, false)}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Financial Breakdown Preview */}
          <div className="p-4 rounded-xl bg-brand-cream/40 border border-brand-border/80 space-y-2">
            <div className="flex justify-between text-xs text-brand-muted">
              <span>Items Subtotal</span>
              <span className="font-mono font-medium text-brand-plum">
                {formatPaise(subtotalPaise)}
              </span>
            </div>

            <div className="flex justify-between text-xs text-brand-muted">
              <span className="flex items-center gap-1">
                <span>Estimated 5% GST</span>
                <span className="text-[10px] text-brand-muted/70">(Preview only)</span>
              </span>
              <span className="font-mono font-medium text-brand-plum">
                {formatPaise(estimatedTaxPaise)}
              </span>
            </div>

            <div className="pt-2 border-t border-brand-border/60 flex justify-between items-baseline">
              <div>
                <span className="font-bold text-brand-plum text-sm block">Estimated Grand Total</span>
                <span className="text-[10px] text-brand-muted flex items-center gap-1 mt-0.5">
                  <Info className="w-3 h-3 text-brand-muted/80" />
                  The confirmed total is shown on your receipt after you place the order
                </span>
              </div>
              <span className="font-mono font-extrabold text-brand-plum text-base">
                {formatPaise(estimatedTotalPaise)}
              </span>
            </div>
          </div>

          {/* Action Row */}
          <div className="pt-2 flex flex-col sm:flex-row items-center justify-end gap-2.5">
            <button
              type="button"
              onClick={onClose}
              disabled={isSubmitting}
              className="w-full sm:w-auto px-4 py-2.5 text-xs font-semibold text-brand-muted hover:text-brand-plum hover:bg-brand-cream/80 border border-brand-border rounded-xl transition-colors disabled:opacity-50 cursor-pointer"
            >
              Back to Menu
            </button>

            <button
              type="submit"
              onClick={handleSubmitOrder}
              disabled={isEmpty || isSubmitting}
              className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-6 py-2.5 text-xs font-semibold bg-brand-plum text-brand-cream hover:bg-brand-plum-light active:bg-brand-plum-dark rounded-xl shadow-xs transition-all disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
            >
              {isSubmitting ? (
                <>
                  <Loader2 className="w-3.5 h-3.5 animate-spin text-brand-gold" />
                  <span>Placing your order...</span>
                </>
              ) : (
                <>
                  <span>Place order</span>
                  <ArrowRight className="w-3.5 h-3.5 text-brand-gold" />
                </>
              )}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
