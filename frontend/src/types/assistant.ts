export interface ChatMessage {
  role: 'user' | 'assistant' | 'system';
  content: string;
}

export interface InterpretRequest {
  message: string;
  conversation_context?: ChatMessage[];
}

export interface DraftItem {
  menu_item_id: number;
  name: string;
  quantity: number;
  unit_price_paise: number;
  line_total_paise: number;
  special_instructions?: string | null;
  is_available: boolean;
}

export interface OrderDraftResponse {
  customer_message: string;
  reply: string;
  items: DraftItem[];
  subtotal_paise: number;
  tax_paise: number;
  total_paise: number;
  needs_clarification: boolean;
  clarification_prompt?: string | null;
  unrecognized_items: string[];
  unavailable_items: string[];
}
