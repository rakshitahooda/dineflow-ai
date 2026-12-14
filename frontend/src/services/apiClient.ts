import type {
  HealthResponse,
  MenuItem,
  MenuItemCreate,
  MenuItemUpdate,
  Order,
  OrderCreate,
  OrderStatus,
  OrderDraftResponse,
  ChatMessage,
} from '../types';

export class ApiClientError extends Error {
  public status: number;
  public statusText: string;
  public detail: unknown;

  constructor(status: number, statusText: string, detail: unknown) {
    const message =
      typeof detail === 'string'
        ? detail
        : Array.isArray(detail)
        ? detail.map((d) => d.msg || JSON.stringify(d)).join('; ')
        : `API request failed with status ${status}: ${statusText}`;
    super(message);
    this.name = 'ApiClientError';
    this.status = status;
    this.statusText = statusText;
    this.detail = detail;
  }
}

class ApiClient {
  private baseUrl: string;

  constructor() {
    // Read from environment variable or default to empty string for relative proxying
    const rawBaseUrl = import.meta.env.VITE_API_BASE_URL || '';
    this.baseUrl = rawBaseUrl.endsWith('/') ? rawBaseUrl.slice(0, -1) : rawBaseUrl;
  }

  public getBaseUrl(): string {
    return this.baseUrl || '(proxy: /api -> 127.0.0.1:8000)';
  }

  private buildUrl(endpoint: string): string {
    const cleanEndpoint = endpoint.startsWith('/') ? endpoint : `/${endpoint}`;
    return `${this.baseUrl}${cleanEndpoint}`;
  }

  public async request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
    const url = this.buildUrl(endpoint);
    const headers = new Headers(options.headers || {});

    if (options.body && !(options.body instanceof FormData) && !headers.has('Content-Type')) {
      headers.set('Content-Type', 'application/json');
    }

    headers.set("X-Dineflow-Request", "1");
    const response = await fetch(url, {
      credentials: "same-origin",
      ...options,
      headers,
    });

    if (response.status === 401 && !endpoint.startsWith("/api/auth/")) window.dispatchEvent(new Event("dineflow-session-expired"));

    if (response.status === 204) {
      return undefined as unknown as T;
    }

    let payload: unknown;
    const contentType = response.headers.get('content-type') || '';
    if (contentType.includes('application/json')) {
      payload = await response.json();
    } else {
      payload = await response.text();
    }

    if (!response.ok) {
      const detail = (payload && typeof payload === 'object' && 'detail' in payload)
        ? (payload as { detail: unknown }).detail
        : payload;
      throw new ApiClientError(response.status, response.statusText, detail);
    }

    return payload as T;
  }

  public get<T>(endpoint: string, options?: RequestInit): Promise<T> {
    return this.request<T>(endpoint, { ...options, method: 'GET' });
  }

  public post<T>(endpoint: string, data?: unknown, options?: RequestInit): Promise<T> {
    return this.request<T>(endpoint, {
      ...options,
      method: 'POST',
      body: data !== undefined ? JSON.stringify(data) : undefined,
    });
  }

  public patch<T>(endpoint: string, data?: unknown, options?: RequestInit): Promise<T> {
    return this.request<T>(endpoint, {
      ...options,
      method: 'PATCH',
      body: data !== undefined ? JSON.stringify(data) : undefined,
    });
  }

  public delete<T>(endpoint: string, options?: RequestInit): Promise<T> {
    return this.request<T>(endpoint, { ...options, method: 'DELETE' });
  }

  // Domain API helpers
  public checkHealth(): Promise<HealthResponse> {
    return this.get<HealthResponse>('/health');
  }

  public getMenuItems(category?: string): Promise<MenuItem[]> {
    const query = category ? `?category=${encodeURIComponent(category)}` : '';
    return this.get<MenuItem[]>(`/api/menu${query}`);
  }

  public getMenuItem(id: number): Promise<MenuItem> {
    return this.get<MenuItem>(`/api/menu/${id}`);
  }

  public createMenuItem(data: MenuItemCreate): Promise<MenuItem> {
    return this.post<MenuItem>('/api/menu', data);
  }

  public updateMenuItem(id: number, data: MenuItemUpdate): Promise<MenuItem> {
    return this.patch<MenuItem>(`/api/menu/${id}`, data);
  }

  public deleteMenuItem(id: number): Promise<void> {
    return this.delete<void>(`/api/menu/${id}`);
  }

  public getOrders(status?: OrderStatus): Promise<Order[]> {
    const query = status ? `?status=${encodeURIComponent(status)}` : '';
    return this.get<Order[]>(`/api/orders${query}`);
  }

  public getOrder(id: number): Promise<Order> {
    return this.get<Order>(`/api/orders/${id}`);
  }

  public createOrder(data: OrderCreate): Promise<Order> {
    return this.post<Order>('/api/orders', data);
  }

  public updateOrderStatus(id: number, status: OrderStatus): Promise<Order> {
    return this.patch<Order>(`/api/orders/${id}/status`, { status });
  }

  public async downloadInvoicePdf(orderId: number): Promise<Blob> {
    const url = this.buildUrl(`/api/orders/${orderId}/invoice`);
    const response = await fetch(url);

    if (!response.ok) {
      let detail: unknown;
      try {
        const text = await response.text();
        const json = JSON.parse(text);
        detail = json.detail || text;
      } catch {
        detail = response.statusText;
      }
      throw new ApiClientError(response.status, response.statusText, detail);
    }

    return await response.blob();
  }

  public interpretNaturalLanguageOrder(
    message: string,
    conversationContext?: ChatMessage[]
  ): Promise<OrderDraftResponse> {
    return this.post<OrderDraftResponse>('/api/assistant/interpret', {
      message,
      conversation_context: conversationContext || [],
    });
  }
}

export const apiClient = new ApiClient();
