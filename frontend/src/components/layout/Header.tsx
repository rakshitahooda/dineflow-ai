import React from 'react';
import { Navbar } from './Navbar';
import { useApiStatus } from '../../hooks/useApiStatus';
import { RefreshCw } from 'lucide-react';

export const Header: React.FC = () => {
  const { isOnline, loading, refresh } = useApiStatus();

  return (
    <header className="dine-site-header">
      <div className="dine-status-strip">
        <div className="dine-status-inner">
          <span className={`dine-status-indicator ${loading ? 'is-loading' : isOnline ? 'is-online' : 'is-offline'}`} aria-live="polite">
            <span aria-hidden="true" />
            {loading ? 'Checking service' : isOnline ? 'Local service available' : 'Service connection unavailable'}
          </span>
          <button type="button" onClick={() => void refresh()} aria-label="Refresh service status" title="Refresh service status">
            <RefreshCw className={loading ? 'is-spinning' : ''} aria-hidden="true" />
          </button>
        </div>
      </div>
      <Navbar />
    </header>
  );
};
