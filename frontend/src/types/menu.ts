export interface MenuItem {
  id: number;
  name: string;
  description: string | null;
  category: string;
  price_paise: number;
  is_available: boolean;
  created_at: string;
  updated_at: string;
}

export interface MenuItemCreate {
  name: string;
  description?: string | null;
  category: string;
  price_paise: number;
  is_available?: boolean;
}

export interface MenuItemUpdate {
  name?: string;
  description?: string | null;
  category?: string;
  price_paise?: number;
  is_available?: boolean;
}
