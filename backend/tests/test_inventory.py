from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.api.routes.inventory import get_inventory_service
from app.db.database import init_db, get_db_connection
from app.schemas.inventory import StockAdjustment
from app.services.inventory_service import InventoryService, InventoryConflict

@pytest.fixture
def inventory_client(test_db_path):
    app.dependency_overrides[get_inventory_service] = lambda: InventoryService(test_db_path)
    with TestClient(app, headers={"X-Dineflow-Request": "1"}) as c:
        assert c.post("/api/auth/login", json={"password": "Test-only-password-981!"}).status_code == 200
        yield c
    app.dependency_overrides.clear()

def create(c, **changes):
    data = dict(name='Paneer', unit='kg', quantity='5.125', reorder_level='2')
    data.update(changes)
    r=c.post('/api/inventory',json=data)
    assert r.status_code==201,r.text
    return r.json()

def adjust(c, item, **changes):
    data=dict(kind='receive',quantity='1.001',reason='Supplier delivery',expected_version=item['version'],request_id=str(uuid4()))
    data.update(changes)
    return c.post(f"/api/inventory/{item['id']}/adjustments",json=data)

def test_starts_empty_and_persists(inventory_client,test_db_path):
    c=inventory_client
    assert c.get('/api/inventory').json()==[]
    item=create(c)
    assert item['quantity']=='5.125'
    assert item['status']=='healthy'
    assert InventoryService(test_db_path).list_items()[0]['name']=='Paneer'
    rows=c.get(f"/api/inventory/{item['id']}/movements").json()
    assert len(rows)==1 and rows[0]['kind']=='opening'

def test_duplicate_normalizes_name(inventory_client):
    create(inventory_client,name='  Green   Peas  ')
    r=inventory_client.post('/api/inventory',json=dict(name='green peas',unit='g'))
    assert r.status_code==409
    assert len(inventory_client.get('/api/inventory').json())==1

@pytest.mark.parametrize('changes',[{'name':'   '},{'quantity':'-1'},{'quantity':'0.0001'},{'quantity':'NaN'},{'quantity':'Infinity'},{'quantity':'1000000000'},{'unit':'bags'},{'reorder_level':'-1'},{'extra':'bad'}])
def test_invalid_create(inventory_client,changes):
    data=dict(name='Flour',unit='kg',quantity='1',reorder_level='0'); data.update(changes)
    assert inventory_client.post('/api/inventory',json=data).status_code==422
    assert inventory_client.get('/api/inventory').json()==[]

def test_receive_usage_waste_count_and_threshold(inventory_client):
    c=inventory_client; i=create(c,quantity='1.001')
    i=adjust(c,i).json(); assert i['quantity']=='2.002'
    i=adjust(c,i,kind='use',quantity='0.002',reason='Lunch prep').json(); assert i['quantity']=='2' and i['status']=='low'
    i=adjust(c,i,kind='waste',quantity='1.5',reason='Spoiled').json(); assert i['quantity']=='0.5'
    i=adjust(c,i,kind='count',quantity='0',reason='Counted empty').json(); assert i['quantity']=='0' and i['status']=='out'
    log=c.get(f"/api/inventory/{i['id']}/movements").json()
    assert [r['kind'] for r in log]==['count','waste','use','receive','opening']
    assert log[0]['delta']=='-0.5'
    assert c.patch(f"/api/inventory/{i['id']}",json={'reorder_level':'3.25','expected_version':i['version']}).json()['reorder_level']=='3.25'

def test_overdraw_rolls_back(inventory_client):
    c=inventory_client;i=create(c)
    assert adjust(c,i,kind='use',quantity='6').status_code==422
    assert c.get('/api/inventory').json()[0]==i
    assert len(c.get(f"/api/inventory/{i['id']}/movements").json())==1

def test_stale_write_rejected(inventory_client):
    c=inventory_client;i=create(c)
    assert adjust(c,i).status_code==200
    assert adjust(c,i).status_code==409
    assert c.patch(f"/api/inventory/{i['id']}",json={'reorder_level':'1','expected_version':i['version']}).status_code==409

def test_idempotent_adjustment_and_request_conflict(inventory_client):
    c=inventory_client;i=create(c);request=str(uuid4())
    first=adjust(c,i,request_id=request)
    second=adjust(c,i,request_id=request)
    assert first.status_code==second.status_code==200
    assert first.json()==second.json()
    assert adjust(c,i,request_id=request,quantity='2').status_code==409
    assert len(c.get(f"/api/inventory/{i['id']}/movements").json())==2

@pytest.mark.parametrize('change',[dict(quantity='0'),dict(reason=' '),dict(kind='sale'),dict(request_id='invalid')])
def test_invalid_adjustments(inventory_client,change):
    c=inventory_client;i=create(c)
    assert adjust(c,i,**change).status_code==422
    assert c.get('/api/inventory').json()[0]==i

def test_unknown_items_and_immutable_unit(inventory_client):
    c=inventory_client
    assert c.get('/api/inventory/999/movements').status_code==404
    assert c.patch('/api/inventory/999',json={'reorder_level':'0','expected_version':1}).status_code==404
    i=create(c)
    assert c.patch(f"/api/inventory/{i['id']}",json={'unit':'g','reorder_level':'0','expected_version':1}).status_code==422
    assert c.get(f"/api/inventory/{i['id']}/movements?limit=101").status_code==422

def test_history_paginates(inventory_client):
    c=inventory_client;i=create(c)
    for _ in range(4):i=adjust(c,i).json()
    one=c.get(f"/api/inventory/{i['id']}/movements?limit=2").json()
    two=c.get(f"/api/inventory/{i['id']}/movements?limit=2&before={one[-1]['id']}").json()
    three=c.get(f"/api/inventory/{i['id']}/movements?limit=2&before={two[-1]['id']}").json()
    assert len({m['id'] for m in one+two+three})==5

def test_additive_migration_preserves_existing_rows(test_db_path):
    with get_db_connection(test_db_path) as conn:
        conn.execute("INSERT INTO menu_items (name,category,price_paise,created_at,updated_at) VALUES ('Keep menu','Main',100,'now','now')")
        conn.execute("INSERT INTO orders (order_number,status,subtotal_paise,tax_paise,total_paise,created_at,updated_at) VALUES ('KEEP','Paid',100,5,105,'now','now')")
        before=[tuple(r) for r in conn.execute('SELECT * FROM menu_items')], [tuple(r) for r in conn.execute('SELECT * FROM orders')]
    init_db(test_db_path);init_db(test_db_path)
    with get_db_connection(test_db_path) as conn:
        after=[tuple(r) for r in conn.execute('SELECT * FROM menu_items')], [tuple(r) for r in conn.execute('SELECT * FROM orders')]
        assert before==after
        assert conn.execute('SELECT count(*) FROM inventory_items').fetchone()[0]==0

def test_concurrent_writes_do_not_lose_stock(test_db_path):
    from app.schemas.inventory import ItemCreate
    service=InventoryService(test_db_path)
    i=service.create(ItemCreate(name='Rice',unit='kg',quantity=Decimal('1')))
    def change(_):
        try:return service.adjust(i['id'],StockAdjustment(kind='use',quantity=Decimal('.75'),reason='Prep',expected_version=1,request_id=uuid4()))
        except InventoryConflict:return None
    with ThreadPoolExecutor(max_workers=2) as pool: results=list(pool.map(change,range(2)))
    assert sum(r is not None for r in results)==1
    assert service.list_items()[0]['quantity']==Decimal('.25')

def test_balance_limit(inventory_client):
    c=inventory_client;i=create(c,quantity='999999999')
    assert adjust(c,i,quantity='.001').status_code==422
