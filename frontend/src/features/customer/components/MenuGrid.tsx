import React from 'react';
import type { MenuItem } from '../../../types/menu';
import { MenuCard } from './MenuCard';
import { useCart } from '../context/CartContext';
import { AlertCircle, RefreshCw, UtensilsCrossed, SearchX } from 'lucide-react';
import { Button } from '../../../components/ui/Button';

export interface MenuGridProps {
  items: MenuItem[];
  loading: boolean;
  error: string | null;
  onRetry: () => void;
  onResetFilters?: () => void;
  isFiltered?: boolean;
}

export const MenuGrid: React.FC<MenuGridProps> = ({
  items,
  loading,
  error,
  onRetry,
  onResetFilters,
  isFiltered,
}) => {
  const { addItem, updateQuantity, getItemQuantity } = useCart();

  if (loading) {
    return (
      <div className="dish-grid" aria-label="Loading menu" aria-busy="true">
        {Array.from({ length: 6 }).map((_, idx) => (
          <div key={idx} className="dish-skeleton" aria-hidden="true">
            <span /><span /><span /><span />
          </div>
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <div className="menu-state menu-state-error" role="alert">
        <span className="menu-state-icon"><AlertCircle aria-hidden="true" /></span>
        <div>
          <h3>We couldn’t load the menu</h3>
          <p>Please try again in a moment.</p>
        </div>
        <Button variant="outline" size="md" onClick={onRetry} className="menu-retry-button">
          <RefreshCw aria-hidden="true" />
          Try again
        </Button>
      </div>
    );
  }

  if (items.length === 0) {
    return (
      <div className="menu-state" role="status">
        <span className="menu-state-icon">
          {isFiltered ? <SearchX aria-hidden="true" /> : <UtensilsCrossed aria-hidden="true" />}
        </span>
        <div>
          <h3>{isFiltered ? 'No dishes match that search' : 'The menu is empty right now'}</h3>
          <p>{isFiltered ? 'Try another dish name or clear your filters.' : 'Please check back later.'}</p>
        </div>
        {isFiltered && onResetFilters && (
          <Button variant="outline" size="md" onClick={onResetFilters}>Clear search</Button>
        )}
      </div>
    );
  }

  const allUnavailable = items.every((item) => !item.is_available);

  // Loaded Menu Grid
  return (
    <div className="menu-results-list">
      {allUnavailable && (
        <p className="menu-unavailable-note" role="status">These dishes aren’t available right now. You can still browse the menu.</p>
      )}
      <div className="dish-grid">
      {items.map((item) => (
        <MenuCard
          key={item.id}
          item={item}
          quantityInCart={getItemQuantity(item.id)}
          onAddToCart={addItem}
          onUpdateQuantity={updateQuantity}
        />
      ))}
      </div>
    </div>
  );
};
