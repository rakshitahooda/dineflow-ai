import React from 'react';

export interface CategoryCount {
  name: string;
  count: number;
}

export interface CategoryFilterProps {
  categories: CategoryCount[];
  selectedCategory: string | null;
  onSelectCategory: (category: string | null) => void;
  totalCount: number;
}

export const CategoryFilter: React.FC<CategoryFilterProps> = ({
  categories,
  selectedCategory,
  onSelectCategory,
  totalCount,
}) => {
  return (
    <div className="menu-categories" role="group" aria-label="Filter dishes by category">
      {/* "All" Filter Button */}
      <button
        type="button"
        onClick={() => onSelectCategory(null)}
        className={`menu-category ${selectedCategory === null ? 'is-active' : ''}`}
        aria-pressed={selectedCategory === null}
      >
        <span>All Dishes</span>
        <span className="menu-category-count">
          {totalCount}
        </span>
      </button>

      {/* Dynamic Category Buttons */}
      {categories.map((cat) => {
        const isSelected = selectedCategory === cat.name;
        return (
          <button
            key={cat.name}
            type="button"
            onClick={() => onSelectCategory(cat.name)}
            className={`menu-category ${isSelected ? 'is-active' : ''}`}
            aria-pressed={isSelected}
          >
            <span>{cat.name}</span>
            <span className="menu-category-count">
              {cat.count}
            </span>
          </button>
        );
      })}
    </div>
  );
};
