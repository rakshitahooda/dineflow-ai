import React, { useState, useMemo } from 'react';
import { apiClient, ApiClientError } from '../../../services/apiClient';
import type { MenuItem } from '../../../types/menu';
import type { OrderDraftResponse, DraftItem } from '../../../types/assistant';
import { useCart } from '../context/CartContext';
import { formatPaise } from '../../../lib/utils';
import { Badge } from '../../../components/ui/Badge';
import {
  Sparkles,
  RefreshCw,
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Plus,
  Minus,
  Trash2,
  ShoppingBag,
  CornerDownLeft,
  X,
  MessageSquare,
  Info,
} from 'lucide-react';

export interface AiOrderPanelProps {
  menuItems: MenuItem[];
}

const EXAMPLE_PROMPTS = [
  'I want two paneer tikka and three garlic naan. Make the naan extra crispy.',
  'One butter chicken, two butter tandoori roti, and one sweet mango lassi.',
  'I want dragon fruit biryani.',
  'Three masala chai and two gulab jamun, served warm.',
];

export const AiOrderPanel: React.FC<AiOrderPanelProps> = ({ menuItems }) => {
  const [inputMessage, setInputMessage] = useState<string>('');
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [draftResponse, setDraftResponse] = useState<OrderDraftResponse | null>(null);

  // Editable draft items state so customer can edit quantities / remove items before approving
  const [editableItems, setEditableItems] = useState<DraftItem[]>([]);
  const [addedToCartSuccess, setAddedToCartSuccess] = useState<boolean>(false);

  const { addItem } = useCart();

  // Fast lookup map of live authoritative menu items by id
  const menuMap = useMemo(() => {
    return new Map<number, MenuItem>(menuItems.map((item) => [item.id, item]));
  }, [menuItems]);

  const handleSubmit = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    const trimmed = inputMessage.trim();
    if (!trimmed || loading) return;

    setLoading(true);
    setError(null);
    setAddedToCartSuccess(false);

    try {
      const response = await apiClient.interpretNaturalLanguageOrder(trimmed);
      setDraftResponse(response);

      // Validate every recognized item against live menu items & authoritative prices
      const validatedItems: DraftItem[] = [];
      for (const item of response.items) {
        const liveMenuDish = menuMap.get(item.menu_item_id);
        if (liveMenuDish && liveMenuDish.is_available) {
          // Strictly override unit price and line total with authoritative live menu paise
          validatedItems.push({
            ...item,
            name: liveMenuDish.name,
            unit_price_paise: liveMenuDish.price_paise,
            line_total_paise: item.quantity * liveMenuDish.price_paise,
            is_available: true,
          });
        }
      }

      setEditableItems(validatedItems);
    } catch (err) {
      if (err instanceof ApiClientError) {
        if (err.status === 503) {
          setError(
            'The ordering assistant is unavailable right now. You can still browse and add dishes from the menu.'
          );
        } else if (err.status === 504) {
          setError(
            'The ordering assistant took too long to respond. Please try again or choose dishes from the menu.'
          );
        } else {
          setError(err.message || 'An error occurred while communicating with the ordering assistant.');
        }
      } else if (err instanceof Error) {
        setError(err.message);
      } else {
        setError('Failed to reach the ordering assistant service.');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleApplyPrompt = (prompt: string) => {
    setInputMessage(prompt);
  };

  // Draft Item adjustments
  const handleUpdateDraftQuantity = (menuItemId: number, newQty: number) => {
    setAddedToCartSuccess(false);
    if (newQty <= 0) {
      setEditableItems((prev) => prev.filter((i) => i.menu_item_id !== menuItemId));
    } else {
      setEditableItems((prev) =>
        prev.map((i) => {
          if (i.menu_item_id === menuItemId) {
            const liveDish = menuMap.get(menuItemId);
            const unitPrice = liveDish ? liveDish.price_paise : i.unit_price_paise;
            return {
              ...i,
              quantity: newQty,
              line_total_paise: newQty * unitPrice,
            };
          }
          return i;
        })
      );
    }
  };

  const handleRemoveDraftItem = (menuItemId: number) => {
    setAddedToCartSuccess(false);
    setEditableItems((prev) => prev.filter((i) => i.menu_item_id !== menuItemId));
  };

  const handleDiscardDraft = () => {
    setDraftResponse(null);
    setEditableItems([]);
    setAddedToCartSuccess(false);
    setError(null);
  };

  // Recalculate draft pre-tax subtotal purely from authoritative prices
  const draftSubtotalPaise = useMemo(() => {
    return editableItems.reduce((acc, curr) => acc + curr.line_total_paise, 0);
  }, [editableItems]);

  // Explicit customer approval action: Add validated items into the real CartContext
  const handleApproveAndAddToCart = () => {
    if (editableItems.length === 0 || addedToCartSuccess) return;

    for (const draftItem of editableItems) {
      const liveDish = menuMap.get(draftItem.menu_item_id);
      if (liveDish && liveDish.is_available) {
        // Enforce live dish data & paise prices
        addItem(liveDish, draftItem.quantity, draftItem.special_instructions);
      }
    }

    setAddedToCartSuccess(true);
  };

  return (
    <div className="rounded-2xl border border-brand-border bg-white shadow-xs overflow-hidden transition-all">
      {/* Panel Banner Header */}
      <div className="bg-brand-plum text-brand-cream p-5 sm:p-6 border-b border-brand-plum-light">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-brand-gold text-brand-plum flex items-center justify-center shadow-xs">
              <Sparkles className="w-5 h-5 text-brand-plum-dark" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-lg font-bold tracking-tight text-brand-cream">
                  AI ordering assistant
                </h2>
              </div>
              <p className="text-xs text-brand-cream/70 mt-0.5">
                Describe what you would like. Review the suggested dishes and quantities before adding them to your order.
              </p>
            </div>
          </div>
        </div>
      </div>

      <div className="p-5 sm:p-6 space-y-5">
        {/* Natural Language Input Form */}
        <form onSubmit={handleSubmit} className="space-y-3">
          <div className="relative">
            <textarea
              rows={3}
              value={inputMessage}
              onChange={(e) => setInputMessage(e.target.value)}
              placeholder="e.g. I want two paneer tikka and three garlic naan. Make the naan extra crispy."
              disabled={loading}
              className="w-full p-3.5 pr-12 text-sm text-brand-plum placeholder:text-brand-muted/60 bg-brand-cream/40 border border-brand-border rounded-xl focus:outline-none focus:ring-2 focus:ring-brand-gold/60 focus:border-brand-plum transition-all resize-none disabled:opacity-50"
            />

            {inputMessage && !loading && (
              <button
                type="button"
                onClick={() => setInputMessage('')}
                className="absolute top-3 right-3 text-brand-muted hover:text-brand-plum p-1 rounded-md hover:bg-brand-cream transition-colors"
                aria-label="Clear order text"
              >
                <X className="w-4 h-4" />
              </button>
            )}
          </div>

          {/* Quick Example Prompt Chips */}
          <div className="space-y-1.5">
            <span className="text-[11px] font-semibold uppercase tracking-wider text-brand-muted flex items-center gap-1">
              <MessageSquare className="w-3 h-3" />
              Try an example order:
            </span>
            <div className="flex flex-wrap gap-2">
              {EXAMPLE_PROMPTS.map((prompt, idx) => (
                <button
                  key={idx}
                  type="button"
                  onClick={() => handleApplyPrompt(prompt)}
                  disabled={loading}
                  className="text-xs text-left bg-brand-cream hover:bg-brand-cream/80 text-brand-plum border border-brand-border px-3 py-1.5 rounded-lg transition-colors cursor-pointer disabled:opacity-50"
                >
                  &ldquo;{prompt}&rdquo;
                </button>
              ))}
            </div>
          </div>

          {/* Action Row */}
          <div className="flex items-center justify-between pt-2">
            <span className="text-xs text-brand-muted">
              You review the draft first. Nothing is added to your cart until you approve it.
            </span>

            <button
              type="submit"
              onClick={handleSubmit}
              disabled={!inputMessage.trim() || loading}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl text-xs font-semibold bg-brand-plum text-brand-cream hover:bg-brand-plum-light active:bg-brand-plum-dark disabled:opacity-50 disabled:cursor-not-allowed transition-all shadow-xs cursor-pointer"
            >
              {loading ? (
                <>
                  <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                  <span>Interpreting with AI...</span>
                </>
              ) : (
                <>
                  <Sparkles className="w-3.5 h-3.5 text-brand-gold" />
                  <span>Interpret Order</span>
                  <CornerDownLeft className="w-3.5 h-3.5 text-brand-cream/60" />
                </>
              )}
            </button>
          </div>
        </form>

        {/* Error Alert */}
        {error && (
          <div className="rounded-xl border border-rose-200 bg-rose-50/70 p-4 text-xs text-rose-800 flex items-start justify-between gap-3 animate-in fade-in duration-150">
            <div className="flex items-start gap-2.5">
              <AlertCircle className="w-4 h-4 text-rose-600 mt-0.5 shrink-0" />
              <div>
                <p className="font-semibold text-rose-900">Interpretation Notice</p>
                <p className="text-rose-800/90 mt-0.5 leading-relaxed">{error}</p>
              </div>
            </div>
            <button
              type="button"
              onClick={() => setError(null)}
              className="text-rose-600 hover:text-rose-900 p-1"
              aria-label="Dismiss error"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        )}

        {/* Order Draft Review Section */}
        {draftResponse && (
          <div
            data-testid="ai-order-draft"
            className="rounded-xl border border-brand-border bg-brand-cream/30 p-5 space-y-4 animate-in fade-in slide-in-from-top-2 duration-200"
          >
            {/* Header: AI Reply & Confirmation */}
            <div className="border-b border-brand-border/60 pb-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Badge variant="plum" size="sm">
                    Structured Order Draft
                  </Badge>
                  <span className="text-xs text-brand-muted">
                    {editableItems.length} {editableItems.length === 1 ? 'dish recognized' : 'dishes recognized'}
                  </span>
                </div>
                <button
                  type="button"
                  onClick={handleDiscardDraft}
                  className="text-xs text-brand-muted hover:text-rose-600 font-medium transition-colors cursor-pointer"
                >
                  Discard Draft
                </button>
              </div>

              {draftResponse.reply && (
                <p className="text-xs text-brand-plum font-medium mt-2 leading-relaxed bg-white/80 p-2.5 rounded-lg border border-brand-border/60">
                  <span className="font-semibold text-brand-plum">Assistant:</span> &ldquo;{draftResponse.reply}&rdquo;
                </p>
              )}
            </div>

            {/* Clarification Callout */}
            {draftResponse.needs_clarification && (
              <div className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900 flex items-start gap-2.5">
                <AlertTriangle className="w-4 h-4 text-amber-600 mt-0.5 shrink-0" />
                <div>
                  <span className="font-semibold block">Clarification Requested:</span>
                  <span>
                    {draftResponse.clarification_prompt ||
                      'We could not identify matching items from our menu. Please review our catalog below or rephrase your order.'}
                  </span>
                </div>
              </div>
            )}

            {/* Unrecognized items pill alert */}
            {draftResponse.unrecognized_items && draftResponse.unrecognized_items.length > 0 && (
              <div className="rounded-lg border border-amber-200 bg-amber-50/60 p-3 text-xs text-amber-800 flex items-start gap-2">
                <Info className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                <div>
                  <span className="font-medium">Could not match with catalog: </span>
                  <span className="font-mono text-[11px] font-semibold">
                    {draftResponse.unrecognized_items.join(', ')}
                  </span>
                  <span className="text-amber-700/80 block mt-0.5">
                    Please check the restaurant menu below to ensure item availability.
                  </span>
                </div>
              </div>
            )}

            {/* Unavailable items alert */}
            {draftResponse.unavailable_items && draftResponse.unavailable_items.length > 0 && (
              <div className="rounded-lg border border-rose-200 bg-rose-50/60 p-3 text-xs text-rose-800 flex items-start gap-2">
                <AlertCircle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
                <div>
                  <span className="font-medium">Currently Sold Out: </span>
                  <span className="font-mono text-[11px] font-semibold">
                    {draftResponse.unavailable_items.join(', ')}
                  </span>
                  <span className="text-rose-700/80 block mt-0.5">
                    These items are marked unavailable in the kitchen today.
                  </span>
                </div>
              </div>
            )}

            {/* Draft Items List */}
            {editableItems.length === 0 ? (
              <div className="py-6 text-center text-xs text-brand-muted">
                No active dishes in this draft. Try typing another ordering request above.
              </div>
            ) : (
              <div className="divide-y divide-brand-border/60 bg-white rounded-xl border border-brand-border p-3">
                {editableItems.map((item) => {
                  const liveDish = menuMap.get(item.menu_item_id);
                  const displayPrice = liveDish ? liveDish.price_paise : item.unit_price_paise;

                  return (
                    <div
                      key={item.menu_item_id}
                      data-testid="ai-draft-item"
                      className="py-2.5 first:pt-1 last:pb-1 flex items-center justify-between gap-3 text-xs"
                    >
                      {/* Name & Notes */}
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2">
                          <span className="font-semibold text-brand-plum text-sm truncate">
                            {item.name}
                          </span>
                          {liveDish && (
                            <span className="text-[10px] text-brand-muted uppercase tracking-wider">
                              ({liveDish.category})
                            </span>
                          )}
                        </div>

                        <div className="flex items-center gap-1.5 text-brand-muted mt-0.5 font-mono text-[11px]">
                          <span>{formatPaise(displayPrice, false)} each</span>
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
                          onClick={() => handleUpdateDraftQuantity(item.menu_item_id, item.quantity - 1)}
                          className="p-1 hover:bg-brand-border/40 rounded text-brand-plum transition-colors cursor-pointer"
                          aria-label={`Decrease draft quantity of ${item.name}`}
                        >
                          {item.quantity === 1 ? (
                            <Trash2 className="w-3 h-3 text-rose-600" />
                          ) : (
                            <Minus className="w-3 h-3" />
                          )}
                        </button>

                        <span
                          data-testid="draft-item-qty"
                          className="w-6 text-center font-mono font-semibold text-brand-plum text-xs"
                        >
                          {item.quantity}
                        </span>

                        <button
                          type="button"
                          onClick={() => handleUpdateDraftQuantity(item.menu_item_id, item.quantity + 1)}
                          className="p-1 hover:bg-brand-border/40 rounded text-brand-plum transition-colors cursor-pointer"
                          aria-label={`Increase draft quantity of ${item.name}`}
                        >
                          <Plus className="w-3 h-3" />
                        </button>
                      </div>

                      {/* Line Total & Remove */}
                      <div className="text-right min-w-[70px]">
                        <div className="font-bold text-brand-plum font-mono text-sm">
                          {formatPaise(item.line_total_paise, false)}
                        </div>
                        <button
                          type="button"
                          onClick={() => handleRemoveDraftItem(item.menu_item_id)}
                          className="text-[10px] text-brand-muted hover:text-rose-600 transition-colors mt-0.5 cursor-pointer"
                        >
                          Remove
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}

            {/* Approval Footer */}
            {editableItems.length > 0 && (
              <div className="pt-3 border-t border-brand-border/60 flex flex-col sm:flex-row items-center justify-between gap-3">
                <div>
                  <div className="flex items-baseline gap-2">
                    <span className="text-xs text-brand-muted">Draft Pre-Tax Subtotal:</span>
                    <span className="font-mono font-bold text-brand-plum text-base">
                      {formatPaise(draftSubtotalPaise)}
                    </span>
                  </div>
                  <span className="text-[10px] text-brand-muted">
                    Prices checked against the current menu
                  </span>
                </div>

                <div className="flex items-center gap-2 w-full sm:w-auto">
                  {addedToCartSuccess ? (
                    <div className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-semibold bg-emerald-100 text-emerald-800 border border-emerald-300 shadow-xs">
                      <CheckCircle2 className="w-4 h-4 text-emerald-600" />
                      <span>Added to Your Order Cart!</span>
                    </div>
                  ) : (
                    <button
                      type="button"
                      onClick={handleApproveAndAddToCart}
                      className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl text-xs font-semibold bg-brand-plum text-brand-cream hover:bg-brand-plum-light active:bg-brand-plum-dark transition-all shadow-xs cursor-pointer"
                    >
                      <ShoppingBag className="w-3.5 h-3.5 text-brand-gold" />
                      <span>Add Approved Items to Cart</span>
                    </button>
                  )}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};
