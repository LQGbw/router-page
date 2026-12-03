import json,os,tempfile,threading,re
from pathlib import Path
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
DB=Path('/home/ubuntu/project-hub/data/projects.json')
lock=threading.Lock()
class Handler(BaseHTTPRequestHandler):
 def send(self,code,obj):
  b=json.dumps(obj,ensure_ascii=False).encode();self.send_response(code);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
 def do_GET(self):
  if self.path=='/hub/api/monitoring':
   try:return self.send(200,json.loads(DB.with_name('monitoring.json').read_text()))
   except (FileNotFoundError,ValueError):return self.send(503,{'error':'Monitoring is starting'})
  if self.path!='/hub/api/projects':return self.send(404,{'error':'Not found'})
  with lock:self.send(200,json.loads(DB.read_text()))
 def do_PUT(self):
  if self.path!='/hub/api/projects':return self.send(404,{'error':'Not found'})
  if self.headers.get('Origin')!='https://192.0.2.10':return self.send(403,{'error':'Origin rejected'})
  try:
   size=int(self.headers.get('Content-Length',0))
   if not 0<size<=2097152:raise ValueError('Invalid size')
   if self.headers.get('Content-Type')!='application/json':raise ValueError('Invalid content type')
   data=json.loads(self.rfile.read(size));items=data['projects'];seen=set();ids=set()
   if not isinstance(items,list) or len(items)>500:raise ValueError('Invalid list')
   from urllib.parse import urlsplit
   for p in items:
    if not isinstance(p,dict) or not isinstance(p.get('name'),str) or not 0<len(p['name'].strip())<=60:raise ValueError('Invalid name')
    slug=p.get('slug','');ident=p.get('id','')
    if not isinstance(slug,str) or len(slug)>50 or not re.fullmatch('[a-z0-9]+(-[a-z0-9]+)*',slug) or slug in seen:raise ValueError('Invalid slug')
    if not isinstance(ident,str) or not ident or ident in ids:raise ValueError('Invalid ID')
    seen.add(slug);ids.add(ident)
    u=p.get('url','');parsed=urlsplit(u)
    if u and (parsed.scheme not in ('http','https') or not parsed.netloc or parsed.username or parsed.password):raise ValueError('Invalid URL')
   with lock:
    old=json.loads(DB.read_text())
    if data.get('revision')!=old['revision']:return self.send(409,{'error':'Conflict'})
    new={'revision':old['revision']+1,'projects':items}
    tmp=DB.with_suffix('.tmp');tmp.write_text(json.dumps(new,ensure_ascii=False,indent=2));os.replace(tmp,DB)
    self.send(200,new)
  except (ValueError,KeyError,TypeError):self.send(400,{'error':'Invalid project data'})
ThreadingHTTPServer(('172.21.0.1',3118),Handler).serve_forever()
