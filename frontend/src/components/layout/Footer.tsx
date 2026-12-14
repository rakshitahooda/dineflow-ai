import React from 'react';

export const Footer: React.FC = () => (
  <footer className="border-t border-brand-border bg-white mt-auto">
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-5">
      <div className="flex flex-col sm:flex-row items-center justify-between gap-2 text-xs text-brand-muted">
        <span className="font-semibold text-brand-plum">DineFlow AI</span>
        <span>Thoughtful ordering, clearer service.</span>
      </div>
    </div>
  </footer>
);
