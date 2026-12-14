"""Manual stock ledger. Quantities use integer thousandths, never float arithmetic.
No inferred recipes, automatic stock deduction or menu availability changes.
"""
import json
import sqlite3
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional
from app.db.database import get_db_connection
from app.schemas.inventory import ItemCreate, ItemUpdate, StockAdjustment

MAX_MILLI = 999999999000

def milli(value: Decimal) -> int:
    return int(value * 1000)

def item_dict(row):
    q, threshold = row['quantity_milli'], row['reorder_milli']
    return dict(id=row['id'], name=row['name'], unit=row['unit'], quantity=Decimal(q)/1000,
                reorder_level=Decimal(threshold)/1000, status='out' if q == 0 else 'low' if q <= threshold else 'healthy',
                version=row['version'], created_at=row['created_at'], updated_at=row['updated_at'])

def movement_dict(row):
    return dict(id=row['id'], item_id=row['item_id'], kind=row['kind'], delta=Decimal(row['delta_milli'])/1000,
                balance=Decimal(row['balance_milli'])/1000, reason=row['reason'], created_at=row['created_at'])

class InventoryConflict(ValueError):
    pass

class InventoryService:
    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path

    def list_items(self):
        with get_db_connection(self.db_path) as conn:
            return [item_dict(r) for r in conn.execute('SELECT * FROM inventory_items ORDER BY name_key, id')]

    def create(self, payload: ItemCreate):
        now = datetime.now(timezone.utc).isoformat()
        with get_db_connection(self.db_path) as conn:
            try:
                cur = conn.execute('INSERT INTO inventory_items (name, name_key, unit, quantity_milli, reorder_milli, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)',
                    (payload.name, payload.name.casefold(), payload.unit, milli(payload.quantity), milli(payload.reorder_level), now, now))
            except sqlite3.IntegrityError as exc:
                raise InventoryConflict('An inventory item with this name already exists. Use its stock controls instead.') from exc
            item_id = cur.lastrowid
            conn.execute('INSERT INTO inventory_movements (item_id, kind, delta_milli, balance_milli, reason, created_at) VALUES (?, ?, ?, ?, ?, ?)',
                         (item_id, 'opening', milli(payload.quantity), milli(payload.quantity), 'Opening stock entered manually', now))
            return item_dict(conn.execute('SELECT * FROM inventory_items WHERE id=?', (item_id,)).fetchone())

    def update(self, item_id: int, payload: ItemUpdate):
        with get_db_connection(self.db_path) as conn:
            conn.execute('BEGIN IMMEDIATE')
            row = conn.execute('SELECT * FROM inventory_items WHERE id=?', (item_id,)).fetchone()
            if row is None:
                return None
            if row['version'] != payload.expected_version:
                raise InventoryConflict('This item changed. Refresh inventory and reopen the form before saving.')
            conn.execute('UPDATE inventory_items SET reorder_milli=?, version=version+1, updated_at=? WHERE id=?',
                         (milli(payload.reorder_level), datetime.now(timezone.utc).isoformat(), item_id))
            return item_dict(conn.execute('SELECT * FROM inventory_items WHERE id=?', (item_id,)).fetchone())

    def adjust(self, item_id: int, payload: StockAdjustment):
        signature = json.dumps([item_id, payload.kind, milli(payload.quantity), payload.reason, payload.expected_version])
        with get_db_connection(self.db_path) as conn:
            conn.execute('BEGIN IMMEDIATE')
            previous = conn.execute('SELECT * FROM inventory_movements WHERE request_id=?', (str(payload.request_id),)).fetchone()
            if previous:
                if previous['request_payload'] != signature:
                    raise InventoryConflict('This request ID was already used for a different change.')
                return item_dict(conn.execute('SELECT * FROM inventory_items WHERE id=?', (item_id,)).fetchone())
            row = conn.execute('SELECT * FROM inventory_items WHERE id=?', (item_id,)).fetchone()
            if row is None:
                return None
            if row['version'] != payload.expected_version:
                raise InventoryConflict('This item changed. Refresh inventory and reopen the form before saving.')
            amount = milli(payload.quantity)
            if payload.kind != 'count' and amount == 0:
                raise ValueError('Enter a quantity greater than zero.')
            delta = amount if payload.kind == 'receive' else -amount
            if payload.kind == 'count':
                delta = amount - row['quantity_milli']
            balance = row['quantity_milli'] + delta
            if balance < 0:
                raise ValueError('Not enough recorded stock. Use a physical count to reconcile the balance.')
            if balance > MAX_MILLI:
                raise ValueError('The resulting balance exceeds the supported quantity limit.')
            now = datetime.now(timezone.utc).isoformat()
            conn.execute('UPDATE inventory_items SET quantity_milli=?, version=version+1, updated_at=? WHERE id=?', (balance, now, item_id))
            conn.execute('INSERT INTO inventory_movements (item_id, kind, delta_milli, balance_milli, reason, request_id, request_payload, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                         (item_id, payload.kind, delta, balance, payload.reason, str(payload.request_id), signature, now))
            return item_dict(conn.execute('SELECT * FROM inventory_items WHERE id=?', (item_id,)).fetchone())

    def history(self, item_id: int, before: Optional[int], limit: int):
        with get_db_connection(self.db_path) as conn:
            if not conn.execute('SELECT id FROM inventory_items WHERE id=?', (item_id,)).fetchone():
                return None
            return [movement_dict(row) for row in conn.execute('SELECT * FROM inventory_movements WHERE item_id=? AND (? IS NULL OR id < ?) ORDER BY id DESC LIMIT ?', (item_id, before, before, limit))]
