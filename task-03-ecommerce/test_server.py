import json
import sqlite3
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import server

class MarketTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db=Path(temp.name)/"test.sqlite3"
        server.initialize(self.db)
        http=ThreadingHTTPServer(("127.0.0.1",0),server.handler(self.db))
        threading.Thread(target=http.serve_forever,daemon=True).start()
        self.addCleanup(http.server_close)
        self.addCleanup(http.shutdown)
        self.client=HTTPConnection(*http.server_address,timeout=5)
        self.addCleanup(self.client.close)
    def req(self,path,payload=None):
        self.client.request("GET" if payload is None else "POST",path,None if payload is None else json.dumps(payload),{"Content-Type":"application/json"})
        r=self.client.getresponse()
        return r.status,r.read()
    def buy(self,lines=None,**extra):
        return dict(customer="Demo",email="demo@example.test",address="Demo address",items=lines or [{"id":1,"quantity":2}],**extra)
    def stock(self,pid):
        with closing(server.connect(self.db)) as c: return c.execute("SELECT stock FROM products WHERE id=?",(pid,)).fetchone()[0]
    def test_assets_and_catalog(self):
        for path in ("/","/style.css","/app.js","/products.webp","/collection.webp"):
            self.assertEqual(self.req(path)[0],200)
        for path in ("/market.sqlite3","/server.py","/api/orders"):
            self.assertEqual(self.req(path)[0],404)
        rows=json.loads(self.req("/api/products")[1]);self.assertEqual(len(rows),18)
    def test_checkout_persistence_and_server_price(self):
        code,body=self.req("/api/orders",self.buy([{"id":1,"quantity":2},{"id":2,"quantity":1}],total=1))
        self.assertEqual(code,201)
        o=json.loads(body);self.assertEqual(o["total"],224700)
        self.assertEqual(self.stock(1),16);self.assertEqual(self.stock(2),24)
        server.initialize(self.db)
        order=json.loads(self.req("/api/orders/lookup",dict(id=o["id"]))[1])
        self.assertEqual(len(order["items"]),2);self.assertEqual(order["status"],"Placed")
        self.assertNotIn("email",order);self.assertNotIn("address",order)
    def test_catalog_upgrade_preserves_existing_inventory(self):
        code,body=self.req("/api/orders",self.buy())
        self.assertEqual(code,201)
        # A database created by the original six-product version.
        with closing(server.connect(self.db)) as c, c:
            c.execute("DELETE FROM products WHERE photo>=6")
        server.initialize(self.db)
        server.initialize(self.db)
        self.assertEqual(len(json.loads(self.req("/api/products")[1])),18)
        self.assertEqual(self.stock(1),16)
        self.assertEqual(self.req("/api/orders/lookup",{"id":json.loads(body)["id"]})[0],200)

    def test_cancel_restock_once(self):
        code,body=self.req("/api/orders",self.buy())
        self.assertEqual(code,201)
        oid=json.loads(body)["id"];self.assertEqual(self.stock(1),16)
        self.assertEqual(self.req("/api/orders/cancel",dict(id=oid))[0],200);self.assertEqual(self.stock(1),18)
        self.assertEqual(self.req("/api/orders/cancel",dict(id=oid))[0],400);self.assertEqual(self.stock(1),18)
    def test_atomic_failure(self):
        self.assertEqual(self.req("/api/orders",self.buy([{"id":1,"quantity":2},{"id":2,"quantity":99}]))[0],400)
        self.assertEqual(self.stock(1),18);self.assertEqual(self.stock(2),25)
        with closing(server.connect(self.db)) as c: self.assertEqual(c.execute("SELECT count(*) FROM orders").fetchone()[0],0)
    def test_validation(self):
        for data in [{}, {"items":[]},self.buy([{"id":1,"quantity":-2}]),self.buy([{"id":999,"quantity":1}]),self.buy([{"id":1,"quantity":True}]),self.buy([{"id":1,"quantity":1.5}]),dict(self.buy(),email="bad")]:
            self.assertEqual(self.req("/api/orders",data)[0],400)
        self.assertEqual(self.req("/api/orders/lookup",{"id":"unknown"})[0],404)
        self.assertEqual(self.req("/api/orders/cancel",{"id":"unknown"})[0],404)
    def test_duplicate_cart_lines_aggregate(self):
        self.assertEqual(self.req("/api/orders",self.buy([{"id":1,"quantity":12},{"id":1,"quantity":10}]))[0],400)
        self.assertEqual(self.stock(1),18)
    def test_concurrent_buy_no_oversell(self):
        def place(_):
            try: server.create_order(self.db,self.buy([{"id":1,"quantity":10}]));return True
            except ValueError:return False
        with ThreadPoolExecutor(max_workers=2) as pool: self.assertEqual(sum(pool.map(place,[1,2])),1)
        self.assertEqual(self.stock(1),8)

if __name__=="__main__": unittest.main()
