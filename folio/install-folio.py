from pathlib import Path
import hashlib,subprocess,time,shutil,urllib.request,json
root=Path('/home/ubuntu/folio-reader/releases/mobile-v1');server=root/'server.js';old=server.read_bytes()
assert hashlib.sha256(old).hexdigest()=='b8e6d68c6533cdd91b88a7de591639e1aba139c490e0484cc85b2cbc0fa7e1c3','Startup file changed; review first'
backup=Path('/home/ubuntu/project-doctor/backups')/time.strftime('%Y%m%d-%H%M%S');backup.mkdir(parents=True)
(backup/'folio-server.js').write_bytes(old)
shutil.copy('/home/ubuntu/project-doctor/observability.mjs',root/'observability.mjs')
new=old.replace(b'import { join }',b'import "./observability.mjs";\nimport { join }',1)
server.write_bytes(new)
try:
 subprocess.run(['sudo','docker','restart','folio-reader-v1'],check=True,stdout=subprocess.DEVNULL)
 for i in range(30):
  try:
   with urllib.request.urlopen('http://127.0.0.1:3122/folio/api/health',timeout=3) as r: h=json.load(r)
   assert h['status']=='up',h;break
  except Exception:
   if i==29:raise
   time.sleep(1)
 print(json.dumps({'deployed':True,'health':h,'backup':str(backup)}))
except:
 server.write_bytes(old);subprocess.run(['sudo','docker','restart','folio-reader-v1'],check=True);raise
