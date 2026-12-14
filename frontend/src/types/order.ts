export type OrderStatus =
  | 'Pending'
  | 'Preparing'
  | 'Ready'
  | 'Served'
  | 'Paid';

export interface OrderItem {
  id: number;
  order_id: number;
  menu_item_id: number | null;
  item_name_snapshot: string;
  unit_price_paise: number;
  quantity: number;
  line_total_paise: number;
  special_instructions: string | null;
}

export interface Order {
  id: number;
  order_number: string;
  table_number: string | null;
  customer_name: string | null;
  status: OrderStatus;
  subtotal_paise: number;
  tax_paise: number;
  total_paise: number;
  items: OrderItem[];
  created_at: string;
  updated_at: string;
}

export interface OrderItemInput {
  menu_item_id: number;
  quantity: number;
  special_instructions?: string | null;
}

export interface OrderCreate {
  table_number?: string | null;
  customer_name?: string | null;
  items: OrderItemInput[];
}
