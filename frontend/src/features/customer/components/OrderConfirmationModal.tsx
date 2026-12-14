import React, { useEffect, useRef, useState } from 'react';
import { useAccessibleDialog } from '../../../hooks/useAccessibleDialog';
import type { Order } from '../../../types/order';
import { apiClient, ApiClientError } from '../../../services/apiClient';
import { formatPaise } from '../../../lib/utils';
import {
  CheckCircle2,
  Receipt,
  X,
  ChefHat,
  ArrowRight,
  Download,
  Loader2,
  AlertCircle,
} from 'lucide-react';
import { Badge } from '../../../components/ui/Badge';

export interface OrderConfirmationModalProps {
  order: Order | null;
  onClose: () => void;
}

const STATUS_COPY: Record<Order['status'], { title: string; detail: string }> = {
  Pending: {
    title: 'Order received',
    detail: 'The kitchen has your order. It has not started preparing it yet. You can follow updates in the tracking panel on the menu page.',
  },
  Preparing: {
    title: 'Preparing your order',
    detail: 'The kitchen is preparing your dishes now.',
  },
  Ready: {
    title: 'Ready to serve',
    detail: 'Your order is ready. Staff will bring it to your table.',
  },
  Served: {
    title: 'Served',
    detail: 'Your order has been served. Enjoy your meal.',
  },
  Paid: {
    title: 'Paid',
    detail: 'This order is marked paid in the restaurant system.',
  },
};

export const OrderConfirmationModal: React.FC<OrderConfirmationModalProps> = ({
  order,
  onClose,
}) => {
  const [isDownloading, setIsDownloading] = useState(false);
  const [downloadError, setDownloadError] = useState<string | null>(null);
  const [liveOrder, setLiveOrder] = useState<Order | null>(order);
  const panelRef = useRef<HTMLDivElement>(null);
  useAccessibleDialog(panelRef, order !== null, true, onClose);

  useEffect(() => {
    setLiveOrder(order);
  }, [order]);

  useEffect(() => {
    if (!order) return;
    if (order.status === 'Served' || order.status === 'Paid') return;
    let cancelled = false;
    const timer = window.setInterval(async () => {
      try {
        const latest = await apiClient.getOrder(order.id);
        if (!cancelled) setLiveOrder(latest);
      } catch {
        // Keep showing the last confirmed status; tracking panel reports refresh problems.
      }
    }, 10000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [order?.id, order?.status]);

  const displayOrder = liveOrder ?? order;

  if (!displayOrder) return null;

  const handleDownloadInvoice = async () => {
    if (!displayOrder || isDownloading) return;
    setIsDownloading(true);
    setDownloadError(null);

    try {
      const blob = await apiClient.downloadInvoicePdf(displayOrder.id);
      const blobUrl = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = blobUrl;
      link.download = `invoice-${displayOrder.order_number}.pdf`;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      window.URL.revokeObjectURL(blobUrl);
    } catch (err) {
      const message =
        err instanceof ApiClientError
          ? err.message
          : err instanceof Error
          ? err.message
          : 'Failed to download invoice PDF. Please try again.';
      setDownloadError(message);
    } finally {
      setIsDownloading(false);
    }
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-4 bg-brand-plum/60 backdrop-blur-xs animate-in fade-in duration-200"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-labelledby="order-success-title"
    >
      <div
        ref={panelRef}
        tabIndex={-1}
        className="w-full max-w-xl bg-white rounded-2xl shadow-2xl border border-brand-border overflow-hidden flex flex-col max-h-[92vh] animate-in zoom-in-95 duration-200 outline-none"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Banner Header */}
        <div className="p-5 sm:p-6 bg-brand-plum text-brand-cream border-b border-brand-plum-light relative overflow-hidden">
          <div className="flex items-start justify-between relative z-10">
            <div className="flex items-center gap-3">
              <div className="w-12 h-12 rounded-xl bg-brand-gold text-brand-plum flex items-center justify-center shadow-md">
                <CheckCircle2 className="w-6 h-6 text-brand-plum-dark" />
              </div>
              <div>
                <span className="text-[11px] font-semibold tracking-wider uppercase text-brand-gold">
                  Order Successfully Placed
                </span>
                <h2 id="order-success-title" className="text-xl font-bold tracking-tight text-brand-cream leading-tight">
                  {STATUS_COPY[displayOrder.status].title}
                </h2>
              </div>
            </div>

            <button
              type="button"
              onClick={onClose}
              className="p-1.5 rounded-lg text-brand-cream/60 hover:text-brand-cream hover:bg-brand-plum-light transition-colors cursor-pointer"
              aria-label="Close order confirmation"
            >
              <X className="w-5 h-5" />
            </button>
          </div>

          {/* Quick Details Bar */}
          <div className="mt-4 pt-3.5 border-t border-brand-cream/15 flex flex-wrap items-center justify-between gap-3 text-xs">
            <div className="flex items-center gap-2">
              <span className="text-brand-cream/70">Order Number:</span>
              <span className="font-mono font-bold text-brand-gold px-2 py-0.5 rounded bg-brand-plum-dark border border-brand-gold/30">
                {displayOrder.order_number}
              </span>
            </div>

            <div className="flex items-center gap-2">
              <Badge variant="gold" size="sm" className="font-mono text-[10px]">
                Status: {displayOrder.status}
              </Badge>
            </div>
          </div>
        </div>

        {/* Modal Body */}
        <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-5">
          {/* Download Error Banner */}
          {downloadError && (
            <div className="rounded-xl border border-rose-200 bg-rose-50/80 p-3 text-xs text-rose-800 flex items-start justify-between gap-2.5 animate-in fade-in duration-150">
              <div className="flex items-start gap-2">
                <AlertCircle className="w-4 h-4 text-rose-600 mt-0.5 shrink-0" />
                <div>
                  <p className="font-semibold text-rose-900">Invoice Download Error</p>
                  <p className="text-rose-800/90 mt-0.5 leading-relaxed">{downloadError}</p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setDownloadError(null)}
                className="text-rose-600 hover:text-rose-900 p-1"
                aria-label="Dismiss download error"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>
          )}

          {/* Table & Guest Context */}
          <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 p-3.5 bg-brand-cream/40 rounded-xl border border-brand-border/70 text-xs">
            <div>
              <span className="text-[11px] text-brand-muted block">Table</span>
              <span className="font-semibold text-brand-plum font-mono">
                {displayOrder.table_number || 'Takeout / Direct'}
              </span>
            </div>
            <div>
              <span className="text-[11px] text-brand-muted block">Customer</span>
              <span className="font-semibold text-brand-plum truncate block">
                {displayOrder.customer_name || 'Guest'}
              </span>
            </div>
            <div className="col-span-2 sm:col-span-1">
              <span className="text-[11px] text-brand-muted block">Placed At</span>
              <span className="font-mono text-[11px] text-brand-plum">
                {new Date(displayOrder.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
              </span>
            </div>
          </div>

          {/* Itemized Receipt List */}
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-brand-muted flex items-center gap-1.5">
                <Receipt className="w-3.5 h-3.5" />
                Confirmed Dishes ({displayOrder.items.length})
              </h3>
            </div>

            <div className="divide-y divide-brand-border/60 border border-brand-border rounded-xl bg-white overflow-hidden">
              {displayOrder.items.map((item) => (
                <div key={item.id} className="p-3 flex items-center justify-between gap-3 text-xs">
                  <div className="min-w-0 flex-1">
                    <div className="font-semibold text-brand-plum truncate">
                      {item.item_name_snapshot}
                    </div>
                    <div className="flex items-center gap-2 text-[11px] text-brand-muted mt-0.5">
                      <span className="font-mono">
                        {item.quantity} &times; {formatPaise(item.unit_price_paise, false)}
                      </span>
                      {item.special_instructions && (
                        <span className="inline-block px-1.5 py-0.2 text-[10px] bg-brand-gold/25 text-brand-plum rounded border border-brand-gold/40 truncate max-w-[200px]">
                          Note: {item.special_instructions}
                        </span>
                      )}
                    </div>
                  </div>

                  <div className="font-mono font-bold text-brand-plum text-xs text-right">
                    {formatPaise(item.line_total_paise, false)}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Authoritative Financial Breakdown directly from backend */}
          <div className="p-4 rounded-xl bg-brand-cream/50 border border-brand-border space-y-2 text-xs">
            <div className="flex justify-between text-brand-muted">
              <span>Items Subtotal</span>
              <span className="font-mono font-medium text-brand-plum">
                {formatPaise(displayOrder.subtotal_paise)}
              </span>
            </div>

            <div className="flex justify-between text-brand-muted">
              <span>GST (5%)</span>
              <span className="font-mono font-medium text-brand-plum">
                {formatPaise(displayOrder.tax_paise)}
              </span>
            </div>

            <div className="pt-2 border-t border-brand-border/70 flex justify-between items-baseline">
              <div>
                <span className="font-bold text-brand-plum text-sm block">Final Total Bill</span>
                <span className="text-[10px] text-brand-muted">
                  Totals confirmed when your order was placed
                </span>
              </div>
              <span className="font-mono font-extrabold text-brand-plum text-base">
                {formatPaise(displayOrder.total_paise)}
              </span>
            </div>
          </div>

          {/* Kitchen Notification Card */}
          <div className="p-3.5 rounded-xl border border-emerald-200 bg-emerald-50/70 text-xs text-emerald-900 flex items-start gap-2.5">
            <ChefHat className="w-4 h-4 text-emerald-700 mt-0.5 shrink-0" />
            <div>
              <p className="font-semibold text-emerald-950">{STATUS_COPY[displayOrder.status].title}</p>
              <p className="text-emerald-800/90 mt-0.5 leading-relaxed">
                {STATUS_COPY[displayOrder.status].detail} This view updates from the kitchen status.
              </p>
            </div>
          </div>
        </div>

        {/* Modal Footer */}
        <div className="p-4 sm:p-5 border-t border-brand-border bg-brand-cream/40 flex flex-col sm:flex-row items-center justify-between gap-3">
          <button
            type="button"
            onClick={handleDownloadInvoice}
            disabled={isDownloading}
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-5 py-2.5 text-xs font-semibold bg-white border border-brand-border text-brand-plum hover:bg-brand-cream hover:border-brand-gold/60 active:bg-brand-cream/80 disabled:opacity-50 disabled:cursor-not-allowed rounded-xl shadow-xs transition-all cursor-pointer"
          >
            {isDownloading ? (
              <>
                <Loader2 className="w-3.5 h-3.5 animate-spin text-brand-gold" />
                <span>Generating Invoice...</span>
              </>
            ) : (
              <>
                <Download className="w-3.5 h-3.5 text-brand-plum" />
                <span>Download Invoice (PDF)</span>
              </>
            )}
          </button>

          <button
            type="button"
            onClick={onClose}
            className="w-full sm:w-auto inline-flex items-center justify-center gap-2 px-6 py-2.5 text-xs font-semibold bg-brand-plum text-brand-cream hover:bg-brand-plum-light active:bg-brand-plum-dark rounded-xl shadow-xs transition-colors cursor-pointer"
          >
            <span>Order More Items</span>
            <ArrowRight className="w-3.5 h-3.5 text-brand-gold" />
          </button>
        </div>
      </div>
    </div>
  );
};
