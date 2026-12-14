import { useState, useEffect, useCallback } from 'react';
import { apiClient, ApiClientError } from '../services/apiClient';
import type { HealthResponse } from '../types';

export interface ApiStatusState {
  isOnline: boolean;
  health: HealthResponse | null;
  loading: boolean;
  error: string | null;
  lastChecked: Date | null;
}

export function useApiStatus() {
  const [state, setState] = useState<ApiStatusState>({
    isOnline: false,
    health: null,
    loading: true,
    error: null,
    lastChecked: null,
  });

  const checkStatus = useCallback(async (options?: { silent?: boolean }) => {
    if (!options?.silent) {
      setState((prev) => ({ ...prev, loading: true, error: null }));
    }
    try {
      const data = await apiClient.checkHealth();
      setState({
        isOnline: data.status === 'healthy' || data.status === 'ok',
        health: data,
        loading: false,
        error: null,
        lastChecked: new Date(),
      });
    } catch (err) {
      const message =
        err instanceof ApiClientError
          ? err.message
          : err instanceof Error
          ? err.message
          : 'Backend unreachable';
      setState({
        isOnline: false,
        health: null,
        loading: false,
        error: message,
        lastChecked: new Date(),
      });
    }
  }, []);

  useEffect(() => {
    void checkStatus();
    const timer = window.setInterval(() => {
      void checkStatus({ silent: true });
    }, 15000);
    const onMenuLoaded = () => {
      void checkStatus({ silent: true });
    };
    window.addEventListener('dineflow:menu-loaded', onMenuLoaded);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener('dineflow:menu-loaded', onMenuLoaded);
    };
  }, [checkStatus]);

  return { ...state, refresh: checkStatus };
}
