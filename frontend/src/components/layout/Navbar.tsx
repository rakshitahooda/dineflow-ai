import React, { useEffect, useState } from 'react';
import { NavLink } from 'react-router-dom';
import {
  UtensilsCrossed,
  LayoutDashboard,
  ChefHat,
  Package,
  BrainCircuit,
  Menu as MenuIcon,
  X as CloseIcon,
  ChevronDown,
} from 'lucide-react';
import { cn } from '../../lib/utils';

const staffNavigation = [
  { name: 'Kitchen', href: '/kitchen', icon: ChefHat, description: 'Order queue' },
  { name: 'Menu & orders', href: '/admin', icon: LayoutDashboard, description: 'Restaurant admin' },
  { name: 'Inventory', href: '/inventory', icon: Package, description: 'Stock and movement log' },
  { name: 'Operations', href: '/operations', icon: BrainCircuit, description: 'Shift brief and assistant' },
];

export const Navbar: React.FC = () => {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [staffMenuOpen, setStaffMenuOpen] = useState(false);

  useEffect(() => {
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setStaffMenuOpen(false);
        setMobileMenuOpen(false);
      }
    };
    window.addEventListener('keydown', closeOnEscape);
    return () => window.removeEventListener('keydown', closeOnEscape);
  }, []);

  return (
    <nav className="dine-nav" aria-label="Main navigation">
      <div className="dine-nav-inner">
        <NavLink to="/" className="dine-brand" onClick={() => setMobileMenuOpen(false)}>
          <span className="dine-brand-mark"><UtensilsCrossed aria-hidden="true" /></span>
          <span className="dine-brand-wordmark">DineFlow<span>AI</span></span>
        </NavLink>

        <div className="dine-nav-desktop">
          <NavLink to="/" end className={({ isActive }) => cn('dine-nav-home', isActive && 'is-active')}>
            Customer menu
          </NavLink>
          <div className="dine-staff-menu-wrap">
            <button
              type="button"
              className="dine-staff-menu-trigger"
              aria-expanded={staffMenuOpen}
              aria-controls="dine-staff-menu"
              onClick={() => setStaffMenuOpen((open) => !open)}
            >
              Staff tools <ChevronDown aria-hidden="true" />
            </button>
            {staffMenuOpen && (
              <div id="dine-staff-menu" className="dine-staff-menu">
                <p>Staff workspace</p>
                {staffNavigation.map(({ name, href, icon: Icon, description }) => (
                  <NavLink key={href} to={href} onClick={() => setStaffMenuOpen(false)}>
                    <Icon aria-hidden="true" />
                    <span><strong>{name}</strong><small>{description}</small></span>
                  </NavLink>
                ))}
              </div>
            )}
          </div>
        </div>

        <button
          type="button"
          className="dine-nav-mobile-toggle"
          onClick={() => setMobileMenuOpen((open) => !open)}
          aria-label={mobileMenuOpen ? 'Close navigation menu' : 'Open navigation menu'}
          aria-expanded={mobileMenuOpen}
          aria-controls="dine-mobile-menu"
        >
          {mobileMenuOpen ? <CloseIcon aria-hidden="true" /> : <MenuIcon aria-hidden="true" />}
        </button>
      </div>

      {mobileMenuOpen && (
        <div id="dine-mobile-menu" className="dine-mobile-menu">
          <NavLink to="/" end onClick={() => setMobileMenuOpen(false)} className={({ isActive }) => cn('dine-mobile-home', isActive && 'is-active')}>
            Customer menu
          </NavLink>
          <p>Staff workspace</p>
          {staffNavigation.map(({ name, href, icon: Icon, description }) => (
            <NavLink key={href} to={href} onClick={() => setMobileMenuOpen(false)}>
              <Icon aria-hidden="true" />
              <span><strong>{name}</strong><small>{description}</small></span>
            </NavLink>
          ))}
        </div>
      )}
    </nav>
  );
};
