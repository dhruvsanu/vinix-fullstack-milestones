import unittest,tempfile,threading,json,urllib.request,urllib.error
from pathlib import Path
from http.server import ThreadingHTTPServer
import server
class CampusTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.db=Path(self.tmp.name)/'db.sqlite3';server.init(self.db)
        self.http=ThreadingHTTPServer(('127.0.0.1',0),server.handler(self.db));self.thread=threading.Thread(target=self.http.serve_forever,daemon=True);self.thread.start()
    def tearDown(self):
        self.http.shutdown();self.http.server_close();self.tmp.cleanup()
    def req(self,path,body=None):
        req=urllib.request.Request('http://127.0.0.1:'+str(self.http.server_port)+path,data=None if body is None else json.dumps(body).encode(),headers={'Content-Type':'application/json'})
        try:
            with urllib.request.urlopen(req) as r:return r.status,r.read()
        except urllib.error.HTTPError as e:return e.code,e.read()
    def get(self):return json.loads(self.req('/api/data')[1])
    def new(self,**kw):return dict(roll='CD-NEW',name='Demo Student',email='demo@example.test',course=server.COURSES[0],year=1,status='Active',**kw)
    def test_assets_and_seed(self):
        for p in ['/','/style.css','/app.js']:self.assertEqual(self.req(p)[0],200)
        self.assertEqual(self.req('/campus.sqlite3')[0],404);self.assertEqual(len(self.get()['students']),12)
    def test_create_update_persistence(self):
        self.assertEqual(self.req('/api/students',self.new())[0],200);s=next(s for s in self.get()['students'] if s['roll']=='CD-NEW')
        s['name']='Updated Student';self.assertEqual(self.req('/api/students',s)[0],200);server.init(self.db);self.assertTrue(any(s['name']=='Updated Student' for s in self.get()['students']))
    def test_duplicate_roll(self):
        self.req('/api/students',self.new());self.assertEqual(self.req('/api/students',self.new())[0],409)
    def test_validation(self):
        for k,v in [('year',9),('email','invalid'),('course','Unknown'),('name',''),('status','Unknown')]:
            values=self.new();values[k]=v;self.assertEqual(self.req('/api/students',values)[0],400)
    def test_attendance_upsert(self):
        sid=self.get()['students'][0]['id'];body={'day':'2026-12-27','records':[{'student_id':sid,'status':'Present'}]};self.assertEqual(self.req('/api/attendance',body)[0],200);body['records'][0]['status']='Late';self.assertEqual(self.req('/api/attendance',body)[0],200);r=[r for r in self.get()['attendance'] if r['student_id']==sid and r['day']==body['day']];self.assertEqual(len(r),1);self.assertEqual(r[0]['status'],'Late')
    def test_attendance_atomic_rollback(self):
        sid=self.get()['students'][0]['id'];body={'day':'2020-01-01','records':[{'student_id':sid,'status':'Present'},{'student_id':999999,'status':'Absent'}]};self.assertEqual(self.req('/api/attendance',body)[0],404);self.assertFalse(any(a['day']==body['day'] for a in self.get()['attendance']))
    def test_grade_validation_and_upsert(self):
        sid=self.get()['students'][0]['id'];body={'student_id':sid,'subject':server.SUBJECTS[0],'score':101};self.assertEqual(self.req('/api/grades',body)[0],400);body['score']=95;self.assertEqual(self.req('/api/grades',body)[0],200);self.assertEqual(next(g['score'] for g in self.get()['grades'] if g['student_id']==sid and g['subject']==body['subject']),95)
    def test_delete_cascade(self):
        sid=self.get()['students'][0]['id'];self.assertEqual(self.req('/api/students/delete',{'id':sid})[0],200);d=self.get();self.assertFalse(any(a['student_id']==sid for a in d['attendance']+d['grades']));self.assertEqual(self.req('/api/students/delete',{'id':sid})[0],404)
if __name__=='__main__':unittest.main()
