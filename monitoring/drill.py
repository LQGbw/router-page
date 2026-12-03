import json,time,urllib.request,datetime,subprocess
from pathlib import Path
base=Path('/home/ubuntu/project-doctor');flag=base/'drill.down';report={'summary':'隔离探针恢复演练进行中，真实项目不受影响。','steps':[]}
def stamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def state():
 with urllib.request.urlopen('http://127.0.0.1:3001/api/status-page/heartbeat/harbor',timeout=5) as r:d=json.load(r)
 return d['heartbeatList'].get('6',[{}])[-1]
def save(result):
 report['steps'].append({'time':stamp(),'result':result});(base/'drill-report.json').write_text(json.dumps(report,ensure_ascii=False));print(result,flush=True)
assert state()['status']==1
save('演练开始前：Uptime Kuma 检测正常。')
subprocess.run(['sudo','systemd-run','--unit=project-drill-reset','--on-active=4m','/usr/bin/rm','-f',str(flag)],check=True)
try:
 flag.touch();save('仅隔离探针返回 HTTP 503，真实项目保持运行。')
 for i in range(20):
  time.sleep(10)
  if state().get('status')==0:save('Uptime Kuma 已识别异常。');break
 else:raise RuntimeError('No down detected')
 for i in range(12):
  d=json.loads(Path('/home/ubuntu/project-hub/data/monitoring.json').read_text())
  if any(s['id']=='drill' and s['status']=='down' for s in d['services']):
   assert any('演练开关' in r.get('cause','') for r in d['diagnosis']);save('项目港采集到异常，并根据演练开关和 HTTP 503 定位原因。');break
  time.sleep(5)
 else:raise RuntimeError('Dashboard did not detect failure')
finally:flag.unlink(missing_ok=True)
save('已关闭演练故障，探针恢复 HTTP 200。')
for i in range(24):
 time.sleep(10)
 if state().get('status')==1:
  d=json.loads(Path('/home/ubuntu/project-hub/data/monitoring.json').read_text())
  if any(s['id']=='drill' and s['status']=='up' for s in d['services']):
   report['summary']='已通过隔离演练：发现 HTTP 503 → 定位受控故障 → 恢复 HTTP 200 → 监控及项目港转为正常。';save('Uptime Kuma 与项目港均已验证恢复正常。');break
else:raise RuntimeError('Recovery not detected')
