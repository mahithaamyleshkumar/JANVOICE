from fastapi import FastAPI, HTTPException, UploadFile, File, Header
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from pathlib import Path
import sqlite3, uuid, os, datetime, json, re, math, unicodedata
from difflib import SequenceMatcher
from dotenv import load_dotenv

ROOT=Path(__file__).resolve().parent
DATA_DIR=Path(os.getenv('JANVOICE_DATA_DIR', str(ROOT)))
DATA_DIR.mkdir(parents=True,exist_ok=True)
DB=DATA_DIR/'janvoice.db'
UP=DATA_DIR/'uploads'
UP.mkdir(parents=True,exist_ok=True)
load_dotenv(ROOT.parent/'.env')
app=FastAPI(title='JANVOICE Civic Intelligence API',version='1.0.0')

def db():
 c=sqlite3.connect(DB); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON'); return c

def init():
 with db() as c:
  c.executescript('''CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,name TEXT NOT NULL,email TEXT UNIQUE NOT NULL,role TEXT NOT NULL DEFAULT 'citizen',created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS incidents(id TEXT PRIMARY KEY,category TEXT NOT NULL,title TEXT NOT NULL,description TEXT NOT NULL,location TEXT NOT NULL,lat REAL,lon REAL,severity INTEGER NOT NULL DEFAULT 2,status TEXT NOT NULL DEFAULT 'Reported',department TEXT,created TEXT NOT NULL,updated TEXT NOT NULL,priority INTEGER NOT NULL DEFAULT 0,location_accuracy_m REAL);
CREATE TABLE IF NOT EXISTS complaints(id TEXT PRIMARY KEY,user_id TEXT NOT NULL REFERENCES users(id),incident_id TEXT NOT NULL REFERENCES incidents(id),text TEXT NOT NULL,language TEXT,created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY AUTOINCREMENT,incident_id TEXT NOT NULL REFERENCES incidents(id),actor TEXT NOT NULL,action TEXT NOT NULL,note TEXT,created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS evidence(id INTEGER PRIMARY KEY AUTOINCREMENT,incident_id TEXT NOT NULL REFERENCES incidents(id),filename TEXT NOT NULL,created TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS supports(id INTEGER PRIMARY KEY AUTOINCREMENT,incident_id TEXT NOT NULL REFERENCES incidents(id),user_id TEXT NOT NULL REFERENCES users(id),created TEXT NOT NULL,UNIQUE(incident_id,user_id));''')
  cols={row['name'] for row in c.execute('PRAGMA table_info(incidents)').fetchall()}
  if 'location_accuracy_m' not in cols: c.execute('ALTER TABLE incidents ADD COLUMN location_accuracy_m REAL')
init()
class Auth(BaseModel): name:str=Field(min_length=2,max_length=80); email:str; role:str='citizen'
class Report(BaseModel): name:str; email:str; text:str=Field(min_length=8,max_length=2500); category:str='Other'; location:str=Field(min_length=2,max_length=160); lat:float|None=None; lon:float|None=None; accuracy:float|None=Field(default=None,ge=0,le=10000); severity:int=Field(default=2,ge=1,le=4); language:str='en'
class Update(BaseModel): status:str; department:str|None=None; note:str=Field(min_length=3,max_length=500)
class Support(BaseModel): email:str

def normalized_words(value):
 value=unicodedata.normalize('NFKC',value or '').casefold()
 return re.findall(r'[^\W_]{2,}',value,flags=re.UNICODE)
def overlap_score(a,b):
 aa=set(normalized_words(a)); bb=set(normalized_words(b)); token=len(aa&bb)/max(1,len(aa|bb))
 def grams(text):
  text=' '.join(normalized_words(text)); return {text[i:i+3] for i in range(max(0,len(text)-2))}
 ga=grams(a); gb=grams(b); char=len(ga&gb)/max(1,len(ga|gb))
 ratio=SequenceMatcher(None,' '.join(normalized_words(a)),' '.join(normalized_words(b))).ratio()
 return max(token,char,ratio*.5)
def meters_between(lat1,lon1,lat2,lon2):
 p1,p2=math.radians(lat1),math.radians(lat2); dp=math.radians(lat2-lat1); dl=math.radians(lon2-lon1)
 a=math.sin(dp/2)**2+math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
 return 6371000*2*math.asin(min(1,math.sqrt(a)))
def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat()
def score(sev,n,age): return min(100,sev*16+min(n,20)*2+min(age,72)//12*3)
def pri(v): return 'Critical' if v>=82 else 'High' if v>=60 else 'Medium' if v>=35 else 'Low'
def incident_dict(c,r):
 item=dict(r); n=c.execute('SELECT COUNT(*) FROM complaints WHERE incident_id=?',(r['id'],)).fetchone()[0]; age=max(0,(datetime.datetime.now(datetime.timezone.utc)-datetime.datetime.fromisoformat(r['created'])).total_seconds()/3600); s=score(r['severity'],n,age)
 reasons=[f"Severity level {r['severity']} of 4",f"{n} distinct report(s) linked",f"Reported {int(age)} hours ago"]
 if r['location_accuracy_m'] is not None: reasons.append(f"GPS reported accuracy ±{round(r['location_accuracy_m'])} m")
 item.update(report_count=n,priority_score=s,priority=pri(s),reasons=reasons); return item

def department_map():
 out={}
 for entry in os.getenv('DEPARTMENT_USERS','').split(';'):
  if '=' in entry:
   email,department=entry.split('=',1); out[email.strip().lower()]=department.strip()
 return out

def get_user(c,email,name=None):
 email=email.strip().lower()
 if not re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$',email): raise HTTPException(422,'Enter a valid email address.')
 row=c.execute('SELECT * FROM users WHERE email=?',(email,)).fetchone()
 if row: return row
 uid=str(uuid.uuid4()); role='admin' if email in [x.strip().lower() for x in os.getenv('ADMIN_EMAILS','').split(',') if x.strip()] else 'citizen'
 c.execute('INSERT INTO users VALUES(?,?,?,?,?)',(uid,name or email.split('@')[0],email,role,now())); return c.execute('SELECT * FROM users WHERE id=?',(uid,)).fetchone()
@app.get('/api/health')
def health(): return {'status':'ok','database':'sqlite persistent','ai_configured':bool(os.getenv('OPENAI_API_KEY')),'municipal_integration':False}
@app.post('/api/auth')
def auth(x:Auth):
 with db() as c:
  u=get_user(c,x.email,x.name); email=u['email']; admins=[a.strip().lower() for a in os.getenv('ADMIN_EMAILS','').split(',') if a.strip()]; depts=department_map()
  if x.role=='admin' and email not in admins: raise HTTPException(403,'This email is not enabled for administrator access. Add it to ADMIN_EMAILS in .env, restart JanVoice, then sign in again.')
  if x.role=='department' and email not in depts:
   configured=', '.join(sorted(set(depts.values()))) or 'none loaded'
   raise HTTPException(403,f'This email is not assigned to a department. This running server loaded {len(depts)} department email mapping(s) for: {configured}. In the .env beside START-WINDOWS.bat, add the exact sign-in email before = under DEPARTMENT_USERS, restart the server, then try again.')
  role='admin' if email in admins else ('department' if email in depts else 'citizen')
  c.execute('UPDATE users SET role=? WHERE id=?',(role,u['id']))
  return {'id':u['id'],'name':x.name,'email':email,'role':role,'department':depts.get(email)}
@app.get('/api/incidents')
def incidents(q:str|None=None,status:str|None=None,x_actor:str=Header(default='')):
 with db() as c:
  sql='SELECT * FROM incidents WHERE 1=1'; args=[]
  if q: sql+=' AND (title LIKE ? OR location LIKE ? OR description LIKE ?)'; args += [f'%{q}%']*3
  if status and status!='All': sql+=' AND status=?'; args.append(status)
  depts=department_map(); actor=c.execute('SELECT role,email FROM users WHERE email=?',(x_actor.lower(),)).fetchone() if x_actor else None
  if actor and actor['role']=='department': sql+=' AND department=?'; args.append(depts.get(actor['email'],'__unassigned__'))
  rows=c.execute(sql+' ORDER BY created DESC',args).fetchall(); return [incident_dict(c,r) for r in rows]
@app.get('/api/incidents/{iid}')
def detail(iid:str):
 with db() as c:
  r=c.execute('SELECT * FROM incidents WHERE id=?',(iid,)).fetchone()
  if not r: raise HTTPException(404,'Incident not found.')
  d=incident_dict(c,r); d['reports']=[dict(x) for x in c.execute('SELECT id,text,language,created FROM complaints WHERE incident_id=? ORDER BY created',(iid,)).fetchall()]; d['timeline']=[dict(x) for x in c.execute('SELECT actor,action,note,created FROM events WHERE incident_id=? ORDER BY created',(iid,)).fetchall()]; d['evidence']=[dict(x) for x in c.execute('SELECT id,filename,created FROM evidence WHERE incident_id=?',(iid,)).fetchall()]; return d
@app.post('/api/reports')
def report(x:Report):
 with db() as c:
  u=get_user(c,x.email,x.name); candidate=None
  for r in c.execute('SELECT * FROM incidents WHERE status NOT IN ("Resolved","Rejected") AND category=? ORDER BY created DESC LIMIT 200',(x.category,)).fetchall():
   sim=overlap_score(x.text,r['description']); place=SequenceMatcher(None,' '.join(normalized_words(x.location)),' '.join(normalized_words(r['location']))).ratio(); distance=None
   if x.lat is not None and x.lon is not None and r['lat'] is not None and r['lon'] is not None: distance=meters_between(x.lat,x.lon,r['lat'],r['lon'])
   near=distance is not None and distance<=max(60,min(250,30+(x.accuracy or 25)+(r['location_accuracy_m'] or 25)))
   if distance is None: near=place>=.88
   if near and (sim>=.18 or (place>=.88 and sim>=.10)): candidate=r; break
  if candidate:
   iid=candidate['id']; match='Possible match found by issue category, Unicode-aware text similarity, and geographic proximity or matching landmark. Linked to existing incident.'
  else:
   iid='CIV-'+datetime.datetime.now().strftime('%y%m%d')+'-'+uuid.uuid4().hex[:5].upper(); title=x.text.strip().split('.')[0][:110]; t=now(); c.execute('INSERT INTO incidents(id,category,title,description,location,lat,lon,severity,status,department,created,updated,priority,location_accuracy_m) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)',(iid,x.category,title,x.text,x.location,x.lat,x.lon,x.severity,'Reported',None,t,t,0,x.accuracy)); match='New incident created; no matching open incident met the confidence threshold.'
  cid='JV-'+uuid.uuid4().hex[:9].upper(); c.execute('INSERT INTO complaints VALUES(?,?,?,?,?,?)',(cid,u['id'],iid,x.text,x.language,now())); c.execute('INSERT INTO events(incident_id,actor,action,note,created) VALUES(?,?,?,?,?)',(iid,u['name'],'Citizen report received',f'Complaint {cid} recorded.',now())); return {'complaint_id':cid,'incident_id':iid,'matched':bool(candidate),'message':match,'incident':incident_dict(c,c.execute('SELECT * FROM incidents WHERE id=?',(iid,)).fetchone())}
@app.post('/api/reports/{complaint_id}/evidence')
def citizen_evidence(complaint_id:str,file:UploadFile=File(...),x_actor:str=Header(default='')):
 with db() as c:
  row=c.execute('SELECT c.incident_id,u.id,u.name FROM complaints c JOIN users u ON u.id=c.user_id WHERE c.id=? AND u.email=?',(complaint_id,x_actor.lower())).fetchone()
  if not row: raise HTTPException(404,'That complaint was not found for this account.')
  if file.content_type not in ['image/jpeg','image/png','image/webp']: raise HTTPException(415,'Choose a JPG, PNG, or WebP image.')
  content=file.file.read(8_388_609)
  if len(content)>8_388_608: raise HTTPException(413,'Images must be 8 MB or smaller.')
  ext={'image/jpeg':'.jpg','image/png':'.png','image/webp':'.webp'}[file.content_type]; name=uuid.uuid4().hex+ext; (UP/name).write_bytes(content)
  c.execute('INSERT INTO evidence(incident_id,filename,created) VALUES(?,?,?)',(row['incident_id'],name,now()))
  c.execute('INSERT INTO events(incident_id,actor,action,note,created) VALUES(?,?,?,?,?)',(row['incident_id'],row['name'],'Citizen photo attached','Citizen supplied evidence; not independently verified.',now()))
  return {'ok':True,'filename':name}
@app.post('/api/incidents/{iid}/support')
def support(iid:str,x:Support):
 with db() as c:
  if not c.execute('SELECT 1 FROM incidents WHERE id=?',(iid,)).fetchone(): raise HTTPException(404,'Incident not found.')
  u=get_user(c,x.email)
  try: c.execute('INSERT INTO supports(incident_id,user_id,created) VALUES(?,?,?)',(iid,u['id'],now()))
  except sqlite3.IntegrityError: raise HTTPException(409,'You have already supported this incident.')
  c.execute('INSERT INTO events(incident_id,actor,action,note,created) VALUES(?,?,?,?,?)',(iid,u['name'],'Community confirmation','A resident confirmed this issue.',now())); return {'ok':True}
@app.get('/api/me/{email}')
def mine(email:str):
 with db() as c:
  u=c.execute('SELECT * FROM users WHERE email=?',(email.lower(),)).fetchone()
  if not u: return []
  return [dict(incident_dict(c,c.execute('SELECT * FROM incidents WHERE id=?',(r['incident_id'],)).fetchone()),complaint_id=r['id']) for r in c.execute('SELECT id,incident_id FROM complaints WHERE user_id=? ORDER BY created DESC',(u['id'],)).fetchall()]
@app.patch('/api/incidents/{iid}')
def update(iid:str,x:Update,x_actor:str=Header(default='')):
 with db() as c:
  u=c.execute('SELECT * FROM users WHERE email=?',(x_actor.lower(),)).fetchone(); depts=department_map(); assigned=depts.get(u['email']) if u else None
  if not u or (u['role']!='admin' and not (u['role']=='department' and assigned)): raise HTTPException(403,'Sign in through the administrator or department portal using an authorized email.')
  if x.status not in ['Reported','Under Review','In Progress','Resolved','Rejected']: raise HTTPException(422,'Invalid status.')
  incident=c.execute('SELECT * FROM incidents WHERE id=?',(iid,)).fetchone()
  if not incident: raise HTTPException(404,'Incident not found.')
  if u['role']=='department' and incident['department']!=assigned: raise HTTPException(403,'This incident is assigned to another department.')
  department=assigned if u['role']=='department' else x.department
  c.execute('UPDATE incidents SET status=?,department=COALESCE(?,department),updated=? WHERE id=?',(x.status,department,now(),iid))
  c.execute('INSERT INTO events(incident_id,actor,action,note,created) VALUES(?,?,?,?,?)',(iid,u['name'],f'Status changed to {x.status}',x.note,now()))
  return {'ok':True}
@app.post('/api/incidents/{iid}/evidence')
def upload(iid:str,file:UploadFile=File(...),x_actor:str=Header(default='')):
 with db() as c:
  u=c.execute('SELECT * FROM users WHERE email=?',(x_actor.lower(),)).fetchone()
  depts=department_map(); assigned=depts.get(u['email']) if u else None
  if not u or (u['role']!='admin' and not (u['role']=='department' and assigned)): raise HTTPException(403,'Staff access required.')
  incident=c.execute('SELECT * FROM incidents WHERE id=?',(iid,)).fetchone()
  if not incident: raise HTTPException(404,'Incident not found.')
  if u['role']=='department' and incident['department']!=assigned: raise HTTPException(403,'This incident is assigned to another department.')
  if file.content_type not in ['image/jpeg','image/png','image/webp'] : raise HTTPException(415,'Upload a JPG, PNG or WebP image.')
  name=uuid.uuid4().hex+Path(file.filename or 'evidence.jpg').suffix.lower(); (UP/name).write_bytes(file.file.read()); c.execute('INSERT INTO evidence(incident_id,filename,created) VALUES(?,?,?)',(iid,name,now())); c.execute('INSERT INTO events(incident_id,actor,action,note,created) VALUES(?,?,?,?,?)',(iid,u['name'],'Resolution evidence uploaded','Evidence is administrator supplied and not independently verified.',now())); return {'ok':True}
@app.get('/api/evidence/{filename}')
def evidence(filename:str):
 p=UP/Path(filename).name
 if not p.exists(): raise HTTPException(404,'Evidence not found.')
 return FileResponse(p)
@app.get('/api/analytics')
def analytics():
 with db() as c:
  rows=[incident_dict(c,r) for r in c.execute('SELECT * FROM incidents').fetchall()]; return {'total':len(rows),'active':sum(i['status'] not in ['Resolved','Rejected'] for i in rows),'critical':sum(i['priority']=='Critical' for i in rows),'resolved':sum(i['status']=='Resolved' for i in rows),'categories':{k:sum(i['category']==k for i in rows) for k in sorted(set(i['category'] for i in rows))}}
@app.get('/api/config')
def config():
 depts=department_map()
 return {'admin_configured':bool(os.getenv('ADMIN_EMAILS')),'department_configured':bool(depts),'department_user_count':len(depts),'departments':sorted(set(depts.values())),'env_file_present':(ROOT.parent/'.env').is_file(),'ai_configured':bool(os.getenv('OPENAI_API_KEY')),'city':os.getenv('CITY_NAME','Bengaluru')}
app.mount('/',StaticFiles(directory=ROOT/'static',html=True),name='static')



