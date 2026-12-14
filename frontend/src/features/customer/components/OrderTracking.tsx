import React, { useCallback, useEffect, useRef, useState } from 'react';
import { apiClient, ApiClientError } from '../../../services/apiClient';
import type { Order, OrderStatus } from '../../../types/order';
import { formatPaise } from '../../../lib/utils';
import { CheckCircle2, ChefHat, Clock3, Download, Loader2, RefreshCw, Receipt } from 'lucide-react';

const STEPS: { status: OrderStatus; label: string; detail: string }[] = [
  { status: 'Pending', label: 'Order received', detail: 'The kitchen has your order and has not started it yet.' },
  { status: 'Preparing', label: 'Preparing', detail: 'The kitchen is preparing your dishes.' },
  { status: 'Ready', label: 'Ready to serve', detail: 'Your order is ready. Staff will bring it to your table.' },
  { status: 'Served', label: 'Served', detail: 'Your order has been served.' },
  { status: 'Paid', label: 'Paid', detail: 'This order is marked paid in the restaurant system.' },
];

const STEP_INDEX: Record<OrderStatus, number> = {
  Pending: 0,
  Preparing: 1,
  Ready: 2,
  Served: 3,
  Paid: 4,
};

export interface OrderTrackingProps {
  initialOrder: Order;
  onDismiss?: () => void;
}

/**
 * Persistent order status view. Shows only the status the backend reports,
 * polls every 10 seconds while mounted, and keeps the last known status
 * visible if a refresh fails.
 */
export const OrderTracking: React.FC<OrderTrackingProps> = ({ initialOrder, onDismiss }) => {
  const [order, setOrder] = useState<Order>(initialOrder);
  const [refreshError, setRefreshError] = useState<string | null>(null);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [isDownloading, setIsDownloading] = useState(false);
  const [downloadError, setDownloadError] = useState<string | null>(null);
  const [lastChecked, setLastChecked] = useState<Date | null>(null);
  const sequence = useRef(0);
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
      sequence.current++;
    };
  }, []);

  useEffect(() => {
    setOrder(initialOrder);
  }, [initialOrder]);

  const refresh = useCallback(async () => {
    const request = ++sequence.current;
    setIsRefreshing(true);
    try {
      const latest = await apiClient.getOrder(order.id);
      if (!mounted.current || request !== sequence.current) return;
      setOrder(latest);
      setRefreshError(null);
      setLastChecked(new Date());
    } catch (err) {
      if (!mounted.current || request !== sequence.current) return;
      setRefreshError(
        err instanceof ApiClientError
          ? err.message
          : 'Could not refresh the order status. Showing the last status we received.',
      );
    } finally {
      if (mounted.current && request === sequence.current) setIsRefreshing(false);
    }
  }, [order.id]);

  useEffect(() => {
    const timer = window.setInterval(() => {
      void refresh();
    }, 10000);
    return () => window.clearInterval(timer);
  }, [refresh]);

  const handleDownloadInvoice = async () => {
    if (isDownloading) return;
    setIsDownloading(true);
    setDownloadError(null);
    try {
      const blob = await apiClient.downloadInvoicePdf(order.id);
      const blobUrl = window.URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = blobUrl;
      link.download = `invoice-${order.order_number}.pdf`;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      window.URL.revokeObjectURL(blobUrl);
    } catch {
      setDownloadError('The invoice could not be downloaded right now. You can try again.');
    } finally {
      setIsDownloading(false);
    }
  };

  const currentIndex = STEP_INDEX[order.status];
  const currentStep = STEPS[currentIndex];

  return (
    <section
      aria-label="Order tracking"
      className="rounded-2xl border border-brand-border bg-white p-5 shadow-xs sm:p-6"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-brand-muted">
            <Receipt className="h-4 w-4" aria-hidden="true" /> Your order
          </p>
          <h2 className="mt-1 text-xl font-bold text-brand-plum">{order.order_number}</h2>
          <p className="mt-1 text-sm text-brand-muted">
            {order.table_number ? `Table ${order.table_number} · ` : ''}
            {order.customer_name ? `${order.customer_name} · ` : ''}
            Total {formatPaise(order.total_paise)}
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => void refresh()}
            disabled={isRefreshing}
            className="inline-flex items-center gap-1.5 rounded-lg border border-brand-border bg-white px-3 py-2 text-xs font-medium text-brand-plum hover:bg-brand-cream disabled:opacity-50"
          >
            {isRefreshing ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
            ) : (
              <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            Refresh status
          </button>
          {onDismiss && (
            <button
              type="button"
              onClick={onDismiss}
              className="rounded-lg border border-brand-border bg-white px-3 py-2 text-xs font-medium text-brand-muted hover:text-brand-plum"
            >
              Hide
            </button>
          )}
        </div>
      </div>

      <div className="mt-5" aria-live="polite">
        <p className="flex items-center gap-2 text-sm font-semibold text-brand-plum">
          <ChefHat className="h-4 w-4 text-brand-gold-dark" aria-hidden="true" />
          {currentStep.label}
          <span className="rounded-full bg-brand-cream px-2 py-0.5 text-[11px] font-semibold text-brand-muted">
            Status: {order.status}
          </span>
        </p>
        <p className="mt-1 text-sm text-brand-muted">{currentStep.detail}</p>
        <ol className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-5">
          {STEPS.map((step, index) => {
            const done = index < currentIndex;
            const current = index === currentIndex;
            return (
              <li
                key={step.status}
                className={`rounded-xl border px-3 py-2.5 text-xs ${
                  current
                    ? 'border-brand-plum bg-brand-plum text-brand-cream'
                    : done
                      ? 'border-brand-border bg-brand-cream text-brand-plum'
                      : 'border-brand-border bg-white text-brand-muted'
                }`}
                aria-current={current ? 'step' : undefined}
              >
                <span className="flex items-center gap-1.5 font-semibold">
                  {done || current ? (
                    <CheckCircle2 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                  ) : (
                    <Clock3 className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                  )}
                  {step.label}
                </span>
              </li>
            );
          })}
        </ol>
        <p className="mt-3 text-xs text-brand-muted">
          Status updates automatically every 10 seconds while this panel is open.
          {lastChecked ? ` Last checked ${lastChecked.toLocaleTimeString()}.` : ''}
        </p>
      </div>

      {refreshError && (
        <p role="alert" className="mt-3 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs text-amber-900">
          {refreshError}
        </p>
      )}

      <div className="mt-4 border-t border-brand-border/60 pt-4">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-brand-muted">
          Items ({order.items.length})
        </h3>
        <ul className="mt-2 divide-y divide-brand-border/50 text-sm">
          {order.items.map((item) => (
            <li key={item.id} className="flex items-center justify-between gap-3 py-2">
              <span className="min-w-0">
                <span className="font-medium text-brand-plum">{item.quantity} x {item.item_name_snapshot}</span>
                {item.special_instructions && (
                  <span className="block text-xs text-brand-muted">Note: {item.special_instructions}</span>
                )}
              </span>
              <span className="font-mono text-xs text-brand-plum">{formatPaise(item.line_total_paise, false)}</span>
            </li>
          ))}
        </ul>
        <div className="mt-2 space-y-1 text-xs text-brand-muted">
          <p className="flex justify-between"><span>Subtotal</span><span className="font-mono">{formatPaise(order.subtotal_paise)}</span></p>
          <p className="flex justify-between"><span>GST (5%)</span><span className="font-mono">{formatPaise(order.tax_paise)}</span></p>
          <p className="flex justify-between font-semibold text-brand-plum"><span>Total</span><span className="font-mono">{formatPaise(order.total_paise)}</span></p>
        </div>

        <button
          type="button"
          onClick={() => void handleDownloadInvoice()}
          disabled={isDownloading}
          className="mt-4 inline-flex items-center gap-2 rounded-xl border border-brand-border bg-white px-4 py-2.5 text-xs font-semibold text-brand-plum hover:bg-brand-cream disabled:opacity-50"
        >
          {isDownloading ? (
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
          ) : (
            <Download className="h-4 w-4" aria-hidden="true" />
          )}
          {isDownloading ? 'Preparing invoice...' : 'Download invoice (PDF)'}
        </button>
        {downloadError && (
          <p role="alert" className="mt-2 text-xs text-rose-700">{downloadError}</p>
        )}
      </div>
    </section>
  );
};
