import React from 'react';
import { Search, X } from 'lucide-react';

export interface SearchBarProps {
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  totalResults?: number;
}

export const SearchBar: React.FC<SearchBarProps> = ({
  value,
  onChange,
  placeholder = 'Search dishes by name or ingredients...',
  totalResults,
}) => {
  return (
    <div className="menu-search">
      <Search aria-hidden="true" />

      <input
        type="search"
        aria-label="Search dishes"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        className="menu-search-input"
      />

      <div className="menu-search-actions">
        {totalResults !== undefined && (
          <span className="menu-search-count" aria-live="polite">
            {totalResults} {totalResults === 1 ? 'dish' : 'dishes'}
          </span>
        )}

        {value && (
          <button
            type="button"
            onClick={() => onChange('')}
            className="menu-search-clear"
            aria-label="Clear search"
          >
            <X aria-hidden="true" />
          </button>
        )}
      </div>
    </div>
  );
};
