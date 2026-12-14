import React from 'react';
import type { MenuItem } from '../../../types/menu';
import { formatPaise } from '../../../lib/utils';
import { Plus, Minus } from 'lucide-react';

export interface MenuCardProps {
  item: MenuItem;
  quantityInCart: number;
  onAddToCart: (item: MenuItem) => void;
  onUpdateQuantity: (itemId: number, newQty: number) => void;
}

export const MenuCard: React.FC<MenuCardProps> = ({
  item,
  quantityInCart,
  onAddToCart,
  onUpdateQuantity,
}) => {
  const isAvailable = item.is_available;

  return (
    <article className={`dish-card ${isAvailable ? '' : 'is-unavailable'}`}>
      <div className="dish-card-topline">
        <span className="dish-category">{item.category}</span>
        {!isAvailable && <span className="dish-sold-out">Sold out</span>}
      </div>
      <div className="dish-card-content">
        <h3>{item.name}</h3>
        {item.description && <p>{item.description}</p>}
      </div>
      <div className="dish-card-footer">
        <span className="dish-price">{formatPaise(item.price_paise, false)}</span>
        {!isAvailable ? (
          <span className="dish-unavailable-label">Not available right now</span>
        ) : quantityInCart === 0 ? (
          <button type="button" className="dish-add-button" onClick={() => onAddToCart(item)} aria-label={`Add ${item.name} to your order`}>
            Add <Plus aria-hidden="true" />
          </button>
        ) : (
          <div className="dish-quantity-control" aria-label={`${quantityInCart} ${item.name} in your order`}>
            <button type="button" onClick={() => onUpdateQuantity(item.id, quantityInCart - 1)} aria-label={`Remove one ${item.name}`}>
              <Minus aria-hidden="true" />
            </button>
            <span aria-live="polite">{quantityInCart}</span>
            <button type="button" onClick={() => onUpdateQuantity(item.id, quantityInCart + 1)} aria-label={`Add one ${item.name}`}>
              <Plus aria-hidden="true" />
            </button>
          </div>
        )}
      </div>
    </article>
  );
};
