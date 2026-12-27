"""CampusDesk — dependency-free local full-stack demo."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from contextlib import closing
from datetime import date, timedelta
from urllib.parse import urlsplit, parse_qs
import json, sqlite3, re, os
ROOT=Path(__file__).resolve().parent
DB=ROOT/'campus.sqlite3'
COURSES=('Computer Science','Business Administration','Data Science','Electronics')
SUBJECTS=('Programming','Mathematics','Communication','Project Work')
STATUSES=('Active','Inactive')
ATTENDANCE=('Present','Absent','Late')
def connect(path):
    con=sqlite3.connect(path,timeout=10);con.row_factory=sqlite3.Row;con.execute('PRAGMA foreign_keys=ON');return con
def init(path):
    with closing(connect(path)) as con,con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS students(id INTEGER PRIMARY KEY AUTOINCREMENT,roll TEXT UNIQUE COLLATE NOCASE NOT NULL,name TEXT NOT NULL,email TEXT NOT NULL,course TEXT NOT NULL,year INTEGER NOT NULL,status TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS attendance(student_id INTEGER REFERENCES students(id) ON DELETE CASCADE,day TEXT NOT NULL,status TEXT NOT NULL,PRIMARY KEY(student_id,day));
        CREATE TABLE IF NOT EXISTS grades(student_id INTEGER REFERENCES students(id) ON DELETE CASCADE,subject TEXT NOT NULL,score INTEGER CHECK(score BETWEEN 0 AND 100),PRIMARY KEY(student_id,subject));
        CREATE TABLE IF NOT EXISTS metadata(key TEXT PRIMARY KEY);
        """)
        if con.execute("SELECT 1 FROM metadata WHERE key='seeded'").fetchone():return
        names=['Aarav Mehta','Ananya Rao','Ishaan Kapoor','Diya Sharma','Kabir Patel','Meera Joshi','Rohan Verma','Sana Khan','Arjun Nair','Kavya Singh','Vivaan Shah','Tara Bose']
        for i,name in enumerate(names):
            sid=con.execute('INSERT INTO students(roll,name,email,course,year,status) VALUES(?,?,?,?,?,?)',(f'CD-{2026}-{i+1:03}',name,f'student{i+1}@example.test',COURSES[i%4],i%3+1,'Inactive' if i==11 else 'Active')).lastrowid
            for n in range(5):
                day=(date.today()-timedelta(days=4-n)).isoformat();status='Absent' if (i+n)%9==0 else 'Late' if (i+n)%11==0 else 'Present'
                con.execute('INSERT INTO attendance VALUES(?,?,?)',(sid,day,status))
            for j,subject in enumerate(SUBJECTS):
                con.execute('INSERT INTO grades VALUES(?,?,?)',(sid,subject,60+(i*7+j*9)%39))
        con.execute("INSERT INTO metadata VALUES('seeded')")
def validate_student(data):
    def field(k,limit):
        v=data.get(k)
        if not isinstance(v,str) or not v.strip() or len(v.strip())>limit:raise ValueError('Invalid '+k)
        return v.strip()
    roll,name,email,course,status=(field(k,n) for k,n in [('roll',24),('name',80),('email',100),('course',40),('status',12)])
    year=data.get('year')
    if not re.fullmatch(r'[A-Za-z0-9-]+',roll):raise ValueError('Roll number may contain letters, digits and hyphens only')
    if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email):raise ValueError('Enter a valid email')
    if course not in COURSES or status not in STATUSES or type(year)!=int or year not in range(1,5):raise ValueError('Invalid course, status or year')
    return roll,name,email,course,year,status
def day_value(value):
    if not isinstance(value,str) or date.fromisoformat(value).isoformat()!=value:raise ValueError('Invalid date')
    return value
def positive_id(value):
    if type(value)!=int or value<1:raise ValueError('Invalid student ID')
    return value
def snapshot(con):
    return dict(students=[dict(r) for r in con.execute('SELECT * FROM students ORDER BY name,id')],attendance=[dict(r) for r in con.execute('SELECT * FROM attendance ORDER BY day DESC,student_id')],grades=[dict(r) for r in con.execute('SELECT * FROM grades ORDER BY student_id,subject')],courses=COURSES,subjects=SUBJECTS)
def handler(db):
    class Handler(BaseHTTPRequestHandler):
        def reply(self,status,body):
            raw=json.dumps(body).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(raw)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(raw)
        def do_GET(self):
            path=urlsplit(self.path).path
            assets={'/':('index.html','text/html'),'/style.css':('style.css','text/css'),'/app.js':('app.js','text/javascript')}
            if path in assets:
                filename,mime=assets[path];raw=(ROOT/filename).read_bytes();self.send_response(200);self.send_header('Content-Type',mime+'; charset=utf-8');self.send_header('Content-Length',str(len(raw)));self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(raw);return
            if path=='/api/data':
                with closing(connect(db)) as con:self.reply(200,snapshot(con))
            else:self.reply(404,{'error':'Not found'})
        def payload(self):
            if self.headers.get_content_type()!='application/json':raise ValueError('JSON required')
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=65536:raise ValueError('Invalid request size')
            data=json.loads(self.rfile.read(n))
            if not isinstance(data,dict):raise ValueError('Invalid request')
            return data
        def do_POST(self):
            path=urlsplit(self.path).path
            try:
                data=self.payload()
                with closing(connect(db)) as con,con:
                    if path=='/api/students':
                        values=validate_student(data);sid=data.get('id')
                        if sid is None:con.execute('INSERT INTO students(roll,name,email,course,year,status) VALUES(?,?,?,?,?,?)',values)
                        else:
                            if not con.execute('UPDATE students SET roll=?,name=?,email=?,course=?,year=?,status=? WHERE id=?',(*values,positive_id(sid))).rowcount:raise LookupError('Student not found')
                    elif path=='/api/students/delete':
                        if not con.execute('DELETE FROM students WHERE id=?',(positive_id(data.get('id')),)).rowcount:raise LookupError('Student not found')
                    elif path=='/api/attendance':
                        day=day_value(data.get('day'));records=data.get('records')
                        if not isinstance(records,list) or not records or len(records)>1000:raise ValueError('Select attendance records')
                        seen=set()
                        for r in records:
                            if not isinstance(r,dict):raise ValueError('Invalid attendance row')
                            sid=positive_id(r.get('student_id'));status=r.get('status')
                            if sid in seen or status not in ATTENDANCE:raise ValueError('Invalid or duplicate attendance')
                            seen.add(sid)
                            if not con.execute('SELECT 1 FROM students WHERE id=?',(sid,)).fetchone():raise LookupError('Student not found')
                            con.execute('INSERT INTO attendance VALUES(?,?,?) ON CONFLICT(student_id,day) DO UPDATE SET status=excluded.status',(sid,day,status))
                    elif path=='/api/grades':
                        sid=positive_id(data.get('student_id'));subject=data.get('subject');score=data.get('score')
                        if subject not in SUBJECTS or type(score)!=int or not 0<=score<=100:raise ValueError('Score must be a whole number from 0 to 100')
                        if not con.execute('SELECT 1 FROM students WHERE id=?',(sid,)).fetchone():raise LookupError('Student not found')
                        con.execute('INSERT INTO grades VALUES(?,?,?) ON CONFLICT(student_id,subject) DO UPDATE SET score=excluded.score',(sid,subject,score))
                    else:raise LookupError('Not found')
                    result=snapshot(con)
                self.reply(200,result)
            except sqlite3.IntegrityError:self.reply(409,{'error':'Roll number already exists or record conflicts'})
            except LookupError as e:self.reply(404,{'error':str(e)})
            except (ValueError,TypeError,AttributeError,OverflowError) as e:self.reply(400,{'error':str(e)})
            except sqlite3.Error:self.reply(503,{'error':'Database unavailable; retry'})
    return Handler
if __name__=='__main__':
    init(DB);port=int(os.environ.get('PORT','8000'));print(f'CampusDesk — http://127.0.0.1:{port}',flush=True);ThreadingHTTPServer(('127.0.0.1',port),handler(DB)).serve_forever()
