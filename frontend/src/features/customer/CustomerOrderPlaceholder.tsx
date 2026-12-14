import React, { useState, useEffect, useMemo, useCallback } from 'react';
import { apiClient, ApiClientError } from '../../services/apiClient';
import type { MenuItem } from '../../types/menu';
import type { Order } from '../../types/order';
import { CartProvider, useCart } from './context/CartContext';
import { AiOrderPanel } from './components/AiOrderPanel';
import { SearchBar } from './components/SearchBar';
import { CategoryFilter } from './components/CategoryFilter';
import { MenuGrid } from './components/MenuGrid';
import { CartPanel } from './components/CartPanel';
import { CheckoutModal } from './components/CheckoutModal';
import { OrderConfirmationModal } from './components/OrderConfirmationModal';
import { OrderTracking } from './components/OrderTracking';
import { formatPaise } from '../../lib/utils';
import { ArrowDown, ArrowRight, ChevronDown, ShoppingBag, Sparkles, Utensils } from 'lucide-react';

const CustomerMenuContent: React.FC = () => {
  const [menuItems, setMenuItems] = useState<MenuItem[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  const [searchQuery, setSearchQuery] = useState<string>('');
  const [selectedCategory, setSelectedCategory] = useState<string | null>(null);
  const [isMobileCartOpen, setIsMobileCartOpen] = useState<boolean>(false);
  const [isCheckoutOpen, setIsCheckoutOpen] = useState<boolean>(false);
  const [confirmedOrder, setConfirmedOrder] = useState<Order | null>(null);
  const [trackedOrder, setTrackedOrder] = useState<Order | null>(null);
  const [trackingDismissed, setTrackingDismissed] = useState(false);

  const { totalItemCount, subtotalPaise, reconcileWithMenu, clearCart } = useCart();
  const menuLoaded = !loading && !error;
  const availableCount = menuItems.filter((item) => item.is_available).length;

  const handleProceedToCheckout = () => {
    setIsMobileCartOpen(false);
    setIsCheckoutOpen(true);
  };

  const handleOrderSuccess = (order: Order) => {
    clearCart();
    setIsCheckoutOpen(false);
    setConfirmedOrder(order);
    setTrackedOrder(order);
    setTrackingDismissed(false);
    try {
      window.localStorage.setItem('dineflow-last-order-id', String(order.id));
    } catch {
      // Tracking still works for this visit if storage is unavailable.
    }
  };

  useEffect(() => {
    let cancelled = false;
    let savedId: string | null = null;
    try {
      savedId = window.localStorage.getItem('dineflow-last-order-id');
    } catch {
      savedId = null;
    }
    if (!savedId) return;
    const numericId = Number(savedId);
    if (!Number.isInteger(numericId) || numericId <= 0) return;
    apiClient
      .getOrder(numericId)
      .then((order) => {
        if (!cancelled) {
          setTrackedOrder(order);
          setTrackingDismissed(false);
        }
      })
      .catch(() => {
        // Another browser, an old order, or a signed-out session: show nothing.
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const loadMenu = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiClient.getMenuItems();
      setMenuItems(data);
      if (typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent('dineflow:menu-loaded'));
      }
      reconcileWithMenu(data);
    } catch (err) {
      const message =
        err instanceof ApiClientError
          ? err.message
          : err instanceof Error
          ? err.message
          : 'Failed to connect to menu service';
      setError(message);
    } finally {
      setLoading(false);
    }
  }, [reconcileWithMenu]);

  useEffect(() => {
    loadMenu();
  }, [loadMenu]);

  const categoryCounts = useMemo(() => {
    const map = new Map<string, number>();
    for (const item of menuItems) {
      map.set(item.category, (map.get(item.category) || 0) + 1);
    }
    return Array.from(map.entries()).map(([name, count]) => ({ name, count }));
  }, [menuItems]);

  const filteredItems = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return menuItems.filter((item) => {
      const matchesCategory = selectedCategory === null || item.category === selectedCategory;
      const matchesSearch =
        q.length === 0 ||
        item.name.toLowerCase().includes(q) ||
        (item.description && item.description.toLowerCase().includes(q));
      return matchesCategory && matchesSearch;
    });
  }, [menuItems, selectedCategory, searchQuery]);

  const handleResetFilters = () => {
    setSearchQuery('');
    setSelectedCategory(null);
  };

  const isFiltered = searchQuery.trim().length > 0 || selectedCategory !== null;

  return (
    <div className="customer-menu">
      <section className="menu-intro" aria-labelledby="menu-intro-title">
        <div className="menu-intro-copy">
          <div className="menu-eyebrow">
            <span className="menu-eyebrow-mark" aria-hidden="true" />
            <span>A more considered way to order</span>
          </div>
          <h1 id="menu-intro-title" className="menu-display-title">
            Find your next<br />
            <em>favourite.</em>
          </h1>
          <p className="menu-intro-text">
            Take a look around, choose what sounds good, and build your order at your own pace.
          </p>
          <div className="menu-intro-bottom">
            {menuLoaded ? (
              <span className="menu-availability" aria-live="polite">
                <span className="menu-availability-dot" aria-hidden="true" />
                {availableCount} {availableCount === 1 ? 'dish' : 'dishes'} available
              </span>
            ) : loading ? (
              <span className="menu-availability menu-availability-muted" aria-live="polite">Loading the menu</span>
            ) : (
              <span className="menu-availability menu-availability-muted" aria-live="polite">Menu temporarily unavailable</span>
            )}
            <a href="#menu-browse" className="menu-explore-link">
              Explore the menu <ArrowDown aria-hidden="true" />
            </a>
          </div>
        </div>
        <div className="menu-intro-art" aria-hidden="true">
          <div className="menu-plate menu-plate-outer">
            <div className="menu-plate menu-plate-inner">
              <div className="menu-plate-center"><Utensils /></div>
            </div>
          </div>
          <span className="menu-art-caption">THE MENU<br /><span>01 / 08</span></span>
          <span className="menu-art-orbit menu-art-orbit-one" />
          <span className="menu-art-orbit menu-art-orbit-two" />
        </div>
      </section>

      {trackedOrder && !trackingDismissed && (
        <div className="menu-tracking">
          <OrderTracking
            initialOrder={trackedOrder}
            onDismiss={() => setTrackingDismissed(true)}
          />
        </div>
      )}

      <section id="menu-browse" className="menu-browse" aria-labelledby="menu-heading">
        <div className="menu-section-heading">
          <div>
            <p className="menu-section-kicker">Made to be explored</p>
            <h2 id="menu-heading">The menu</h2>
          </div>
          {menuLoaded && menuItems.length > 0 && (
            <span className="menu-item-total">{menuItems.length} {menuItems.length === 1 ? 'dish' : 'dishes'}</span>
          )}
        </div>

        <div className="menu-tools">
          <SearchBar
            value={searchQuery}
            onChange={setSearchQuery}
            placeholder="Search dishes or descriptions"
            totalResults={menuLoaded ? filteredItems.length : undefined}
          />
          {menuLoaded && categoryCounts.length > 0 && (
            <CategoryFilter
              categories={categoryCounts}
              selectedCategory={selectedCategory}
              onSelectCategory={setSelectedCategory}
              totalCount={menuItems.length}
            />
          )}
        </div>

        <div className="menu-results">
          <MenuGrid
            items={filteredItems}
            loading={loading}
            error={error}
            onRetry={loadMenu}
            onResetFilters={handleResetFilters}
            isFiltered={isFiltered}
          />
        </div>
      </section>

      <details className="menu-ai-disclosure">
        <summary>
          <span className="menu-ai-icon"><Sparkles aria-hidden="true" /></span>
          <span className="menu-ai-copy">
            <strong>Have a dish in mind?</strong>
            <span>Describe your order and review a draft before adding it.</span>
          </span>
          <span className="menu-ai-tag">Optional</span>
          <ChevronDown className="menu-ai-chevron" aria-hidden="true" />
        </summary>
        <div className="menu-ai-content"><AiOrderPanel menuItems={menuItems} /></div>
      </details>

      {totalItemCount > 0 && (
        <div className="menu-mobile-cart">
          <div className="menu-mobile-cart-summary">
            <span className="menu-mobile-cart-icon"><ShoppingBag aria-hidden="true" /></span>
            <span><strong>{totalItemCount} {totalItemCount === 1 ? 'item' : 'items'}</strong><small>{formatPaise(subtotalPaise)}</small></span>
          </div>
          <button type="button" onClick={() => setIsMobileCartOpen(true)}>
            View order <ArrowRight aria-hidden="true" />
          </button>
        </div>
      )}

      <aside className="menu-desktop-cart" aria-label="Your order">
        <CartPanel onProceedToCheckout={handleProceedToCheckout} />
      </aside>

      {isMobileCartOpen && (
        <div className="menu-cart-overlay" onClick={() => setIsMobileCartOpen(false)}>
          <div className="menu-cart-drawer" onClick={(e) => e.stopPropagation()}>
            <div className="menu-cart-drawer-heading">
              <span>Your order</span>
              <button type="button" onClick={() => setIsMobileCartOpen(false)} aria-label="Close order drawer">×</button>
            </div>
            <div className="menu-cart-drawer-body">
              <CartPanel
                onCloseMobileDrawer={() => setIsMobileCartOpen(false)}
                onProceedToCheckout={handleProceedToCheckout}
                isMobileModal={true}
              />
            </div>
          </div>
        </div>
      )}

      <CheckoutModal
        isOpen={isCheckoutOpen}
        onClose={() => setIsCheckoutOpen(false)}
        onOrderSuccess={handleOrderSuccess}
      />
      <OrderConfirmationModal
        order={confirmedOrder}
        onClose={() => setConfirmedOrder(null)}
      />
    </div>
  );
};

export const CustomerOrderPlaceholder: React.FC = () => {
  return (
    <CartProvider>
      <CustomerMenuContent />
    </CartProvider>
  );
};

export default CustomerOrderPlaceholder;
