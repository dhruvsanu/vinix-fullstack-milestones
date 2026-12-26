"""Market Lane: local full-stack shopping demo (Python 3.10+)."""
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import json, os, re, secrets, sqlite3, sys

ROOT = Path(__file__).resolve().parent
DB = ROOT / "market.sqlite3"
CATALOG = [
 ("Arc Desk Lamp","Home",79900,18,"Warm light with an adjustable shade.",0),
 ("Contour Wireless Mouse","Tech",64900,25,"Quiet clicks and a comfortable grip.",1),
 ("Everyday Canvas Tote","Everyday",34900,15,"A durable reusable carryall.",2),
 ("Studio Headphones","Tech",199900,12,"Over-ear comfort for focused listening.",3),
 ("Trail Steel Bottle","Everyday",59900,20,"Insulated stainless steel bottle, 750 ml.",4),
 ("Daily Notes Journal","Home",24900,30,"A simple ruled notebook for new ideas.",5),
 ("Pocket Bluetooth Speaker","Tech",129900,16,"Compact speaker with clear sound for everyday listening.",6),
 ("Type Mechanical Keyboard","Tech",249900,11,"Comfortable tactile keys and a clean desktop design.",7),
 ("Transit Laptop Sleeve","Tech",89900,22,"Soft protective sleeve for 13–14 inch laptops.",8),
 ("Charge Power Bank","Tech",99900,18,"Portable 10,000 mAh backup battery.",9),
 ("Morning Ceramic Mug","Home",39900,24,"A smooth glazed mug for your morning brew.",10),
 ("Quiet Wall Clock","Home",79900,14,"Simple analog clock with a minimal face.",11),
 ("Amber Scented Candle","Home",54900,19,"A warm amber glass candle for cosy evenings.",12),
 ("Little Green Succulent","Home",29900,20,"An easy-care plant in a small ceramic pot.",13),
 ("Essential Leather Wallet","Everyday",69900,17,"Slim wallet with practical card compartments.",14),
 ("Trail Daypack","Everyday",159900,13,"Lightweight bag for daily travel and weekend trips.",15),
 ("Shade Sunglasses","Everyday",59900,21,"Classic black frames for sunny days.",16),
 ("Field Cotton Cap","Everyday",44900,26,"Adjustable cotton cap for a casual fit.",17)
]
def connect(path):
    db = sqlite3.connect(path,timeout=8)
    db.row_factory=sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    return db

def initialize(path):
    with closing(connect(path)) as db, db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS products(
            id INTEGER PRIMARY KEY, name TEXT NOT NULL, category TEXT NOT NULL,
            price INTEGER CHECK(price>=0), stock INTEGER CHECK(stock>=0),
            description TEXT NOT NULL, photo INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS orders(
            id TEXT PRIMARY KEY, customer TEXT NOT NULL, email TEXT NOT NULL,
            address TEXT NOT NULL, total INTEGER NOT NULL, status TEXT NOT NULL
            CHECK(status IN ('Placed','Cancelled')), created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS items(
            order_id TEXT REFERENCES orders(id), product_id INTEGER REFERENCES products(id),
            quantity INTEGER CHECK(quantity>0), unit_price INTEGER NOT NULL,
            PRIMARY KEY(order_id,product_id));
        """)
        # Add new catalog products to an existing database without changing orders or stock.
        existing = {r[0] for r in db.execute("SELECT photo FROM products")}
        db.executemany("INSERT INTO products(name,category,price,stock,description,photo) VALUES(?,?,?,?,?,?)",
                       [p for p in CATALOG if p[-1] not in existing])

def products(db):
    return [dict(r) for r in db.execute("SELECT * FROM products ORDER BY id")]

def field(data,key,maxlen):
    v=data.get(key)
    if not isinstance(v,str) or not v.strip() or len(v.strip())>maxlen: raise ValueError("Invalid "+key)
    return v.strip()

def create_order(path,data):
    if not isinstance(data,dict): raise ValueError("Invalid request")
    customer=field(data,"customer",80)
    email=field(data,"email",254)
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",email): raise ValueError("Invalid email address")
    address=field(data,"address",300)
    lines=data.get("items")
    if not isinstance(lines,list) or not 1<=len(lines)<=30: raise ValueError("Cart is empty or too large")
    quantities={}
    for line in lines:
        if not isinstance(line,dict): raise ValueError("Invalid item")
        pid,qty=line.get("id"),line.get("quantity")
        if type(pid) is not int or type(qty) is not int or not 1<=qty<=99: raise ValueError("Invalid quantity")
        quantities[pid]=quantities.get(pid,0)+qty
        if quantities[pid]>99: raise ValueError("Maximum 99 units per product")
    with closing(connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        total=0
        confirmed=[]
        for pid,qty in quantities.items():
            p=db.execute("SELECT id,name,price,stock FROM products WHERE id=?",(pid,)).fetchone()
            if not p: raise ValueError("Unknown product")
            if qty>p["stock"]: raise ValueError(f"Only {p['stock']} units of {p['name']} remain")
            total+=p["price"]*qty
            confirmed.append((pid,qty,p["price"]))
            db.execute("UPDATE products SET stock=stock-? WHERE id=?",(qty,pid))
        oid=secrets.token_urlsafe(18)
        db.execute("INSERT INTO orders(id,customer,email,address,total,status) VALUES(?,?,?,?,?,'Placed')",(oid,customer,email,address,total))
        db.executemany("INSERT INTO items VALUES(?,?,?,?)",[(oid,*line) for line in confirmed])
        return {"id":oid,"total":total,"status":"Placed"}

def order_status(path,oid):
    with closing(connect(path)) as db:
        order=db.execute("SELECT id,total,status,created_at FROM orders WHERE id=?",(oid,)).fetchone()
        if not order: raise LookupError("Order not found")
        data=dict(order)
        data["items"]=[dict(x) for x in db.execute("SELECT products.name,items.quantity,items.unit_price FROM items JOIN products ON products.id=items.product_id WHERE order_id=?",(oid,))]
        return data

def cancel(path,oid):
    with closing(connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        order=db.execute("SELECT status FROM orders WHERE id=?",(oid,)).fetchone()
        if not order: raise LookupError("Order not found")
        if order["status"]=="Cancelled": raise ValueError("Order is already cancelled")
        for row in db.execute("SELECT product_id,quantity FROM items WHERE order_id=?",(oid,)).fetchall():
            db.execute("UPDATE products SET stock=stock+? WHERE id=?",(row["quantity"],row["product_id"]))
        db.execute("UPDATE orders SET status='Cancelled' WHERE id=?",(oid,))
    return order_status(path,oid)

def handler(path):
    class Handler(BaseHTTPRequestHandler):
        def response(self,status,body,mime="application/json"):
            if not isinstance(body,bytes): body=json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type",mime)
            self.send_header("Content-Length",str(len(body)))
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("Referrer-Policy","no-referrer")
            self.send_header("Content-Security-Policy","default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
            self.send_header("Cache-Control","no-store")
            self.end_headers()
            self.wfile.write(body)
        def payload(self):
            if self.headers.get_content_type()!="application/json": raise ValueError("Expected JSON")
            size=int(self.headers.get("Content-Length","0"))
            if not 0<size<=32000: raise ValueError("Invalid request size")
            return json.loads(self.rfile.read(size))
        def do_GET(self):
            route=urlsplit(self.path).path
            assets={"/":("index.html","text/html; charset=utf-8"),"/style.css":("style.css","text/css"),"/app.js":("app.js","text/javascript"),"/products.webp":("products.webp","image/webp"),"/collection.webp":("collection.webp","image/webp")}
            if route in assets:
                file,mime=assets[route]
                if (ROOT/file).exists(): return self.response(200,(ROOT/file).read_bytes(),mime)
            if route=="/api/products":
                with closing(connect(path)) as db: return self.response(200,products(db))
            self.response(404,{"error":"Not found"})
        def do_POST(self):
            try:
                route=urlsplit(self.path).path
                data=self.payload()
                if route=="/api/orders": return self.response(201,create_order(path,data))
                if route=="/api/orders/lookup": return self.response(200,order_status(path,field(data,"id",64)))
                if route=="/api/orders/cancel": return self.response(200,cancel(path,field(data,"id",64)))
                self.response(404,{"error":"Not found"})
            except LookupError as e: self.response(404,{"error":str(e)})
            except (ValueError,TypeError,AttributeError,RecursionError) as e: self.response(400,{"error":str(e)})
            except sqlite3.Error: self.response(503,{"error":"Storage unavailable, please retry"})
    return Handler

if __name__=="__main__":
    initialize(DB)
    port=int(os.environ.get("PORT",sys.argv[1] if len(sys.argv)>1 else "8000"))
    print(f"Market Lane — http://127.0.0.1:{port}",flush=True)
    ThreadingHTTPServer(("127.0.0.1",port),handler(DB)).serve_forever()
