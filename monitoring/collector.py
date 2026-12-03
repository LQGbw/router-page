import json,time,os,urllib.request,urllib.error,datetime,collections
from pathlib import Path
BASE=Path('/home/ubuntu/project-doctor');OUT=Path('/home/ubuntu/project-hub/data/monitoring.json')
NAMES={'hub':'项目港','folio':'拾页健康检查','folio-page':'拾页页面','grocery':'菜菜参谋','xinci':'心词','drill':'隔离演练探针'}
PROJECT={'folio-page':'reader','folio':'reader','grocery':'grocery','xinci':'xinci'}
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def age(s):
 try:return (datetime.datetime.now(datetime.timezone.utc)-datetime.datetime.fromisoformat(s.replace('Z','+00:00')).replace(tzinfo=datetime.timezone.utc)).total_seconds()
 except:return 1e9
def request(url,data=None,token=None):
 r=urllib.request.Request(url,data=json.dumps(data).encode() if data is not None else None,headers={'Content-Type':'application/json',**({'Authorization':token} if token else {})})
 try:
  with urllib.request.urlopen(r,timeout=8) as res:return json.load(res)
 except urllib.error.HTTPError as e:
  if e.code==503:return json.load(e)
  raise
TOKEN=None;TOKEN_TIME=0
def beszel():
 global TOKEN,TOKEN_TIME
 c=json.loads((BASE/'private/beszel.json').read_text());url='http://127.0.0.1:8090'
 if TOKEN is None or time.time()-TOKEN_TIME>3600:
  TOKEN=request(url+'/api/collections/users/auth-with-password',{'identity':c['identity'],'password':c['password']})['token'];TOKEN_TIME=time.time()
 system=request(url+'/api/collections/systems/records/'+c['system'],token=TOKEN)
 rows=request(url+'/api/collections/system_stats/records?perPage=1&sort=-created&filter=system%3D%22'+c['system']+'%22',token=TOKEN)['items']
 if not rows:return {'status':'pending','source':'Beszel'}
 row=rows[0];s=row['stats'];metrics={k:s.get(v) for k,v in [('cpu','cpu'),('memory','mp'),('disk','dp'),('memoryGB','mu'),('memoryTotalGB','m'),('diskGB','du'),('diskTotalGB','d')]}
 containers=request(url+'/api/collections/containers/records?perPage=50',token=TOKEN)['items']
 return {'status':'up' if system['status']=='up' and age(row['created'])<180 else 'unknown','source':'Beszel','checkedAt':row['created'],**metrics,'containers':[{k:r.get(k) for k in ['name','cpu','memory','status']} for r in containers]}
def kuma():
 mapping=json.loads((BASE/'kuma-data/harbor-monitors.json').read_text());d=request('http://127.0.0.1:3001/api/status-page/heartbeat/harbor');out=[]
 for slug,ident in mapping.items():
  beats=d.get('heartbeatList',{}).get(str(ident),[]);b=beats[-1] if beats else {};fresh=age(b.get('time',''))<240
  out.append({'id':slug,'projectId':PROJECT.get(slug),'name':NAMES.get(slug,slug),'status':{1:'up',0:'down',2:'pending',3:'maintenance'}.get(b.get('status'),'unknown') if fresh else 'unknown','checkedAt':b.get('time'),'latencyMs':b.get('ping'),'uptime24h':d.get('uptimeList',{}).get(str(ident)+'_24'),'source':'Uptime Kuma','history':[x.get('status') for x in beats[-30:]],'scope':'演练' if slug=='drill' else '服务器内部 HTTP'} )
 return out
def errors():
 events=[]
 for p in [Path('/home/ubuntu/folio-reader/data/observability/events.jsonl'+suffix) for suffix in ['.3','.2','.1','']]:
  if p.exists():
   for line in p.read_text().splitlines():
    try:
     r=json.loads(line)
     if age(r.get('time',''))<86400:events.append(r)
    except ValueError:pass
 failed=[r for r in events if r.get('event')=='request' and (r.get('status',0)>=400 or r.get('aborted'))]
 return {'requestCount24h':sum(r.get('event')=='request' for r in events),'errorCount24h':len(failed),'recentErrors':failed[-12:][::-1],'coverage':'仅拾页后端接口；按保留的日志统计最近 24 小时，日志总量最多约 8 MB；未接入前端异常和浏览器操作测试'}
def diagnose(d):
 reports=[];services=d['services'];resources=d['resources'];health=d['folioHealth'];errors=d['folio']['recentErrors']
 for s in services:
  if s['status'] in ['down','unknown']:
   drill=s['id']=='drill'
   reports.append({'title':s['name']+('检测异常' if s['status']=='down' else '数据暂不可用'),'severity':'warning' if drill else 'error','evidence':[f"Uptime Kuma 最近结果：{s['status']}",f"检测时间：{s['checkedAt'] or '尚无数据'}"],'cause':'独立演练开关触发 HTTP 503；与真实项目隔离。' if drill and (BASE/'drill.down').exists() else '仅凭探测结果不能确认根因，需要结合服务日志与资源状态。','confidence':'已验证' if drill and (BASE/'drill.down').exists() else '待调查','action':'恢复演练开关并等待监控连续转为正常。' if drill else '检查目标服务进程、最近部署和依赖连接，再验证恢复。'})
 if resources.get('status')!='up' and d['components'].get('beszel')=='up':reports.append({'title':'资源指标待更新','severity':'warning','evidence':['Beszel 尚未返回新鲜的系统指标。'],'cause':'资源采样不足，当前无法确认服务器负载。','confidence':'待采集','action':'检查 Beszel Agent 与 Hub 的连接。'})
 if health.get('status')=='down':reports.append({'title':'拾页存储检查未通过','severity':'error','evidence':[k+': '+v for k,v in health.get('checks',{}).items()],'cause':'健康接口确认存储或日志检查异常。','confidence':'检查结果已验证','action':'检查磁盘空间、文件权限和文章存储完整性；恢复后重测健康接口。'})
 if resources.get('status')=='up':
  for k,label in [('cpu','CPU'),('memory','内存'),('disk','磁盘')]:
   if (resources.get(k) or 0)>=85:reports.append({'title':label+'使用率偏高','severity':'warning','evidence':[f"Beszel：{resources[k]:.1f}%"],'cause':'资源使用率超过 85%，单次采样尚不能证明它导致了应用异常。','confidence':'资源指标已验证','action':'观察是否持续偏高，并查看各容器占用。'})
 if errors:
  categories=collections.Counter(x.get('category') for x in errors)
  hints={'upstream_auth_or_access':'上游拒绝访问或授权失败；核对上游账号和凭证，不代表一定是密钥过期。','upstream_rate_or_quota':'可能涉及限流或额度；核对模型服务额度与失败时间。','upstream_timeout':'上游请求超时；检查外部服务和网络。','upstream_network':'上游网络连接失败；检查出口和目标服务。','request_rejected':'请求被拒绝；先检查输入和参数，不能据此判定服务器宕机。','server_error':'服务内部返回错误；需要结合源码和对应请求继续排查。'}
  reports.append({'title':'拾页最近存在失败请求','severity':'warning','evidence':[f"最近记录 {v} 次 {k}" for k,v in categories.items()],'cause':hints.get(errors[0].get('category'),'需要结合请求状态继续检查。'),'confidence':'分类线索，尚未确认根因','action':'使用下面的请求编号关联排查；日志不包含文章、密码或模型密钥。'})
 for name,status in d['components'].items():
  if status!='up':reports.append({'title':name+'数据源暂不可用','severity':'warning','evidence':['采集器未取得有效数据。'],'cause':'无法据此判断项目是否正常。','confidence':'需要检查监控本身','action':'检查监控服务和采集日志。'})
 if not reports:reports.append({'title':'当前已接入的检查未发现异常','severity':'ok','evidence':['参见本页各检测项的最近结果与更新时间。'],'cause':'这不代表所有业务流程已验证，模型调用和浏览器交互仍需实际操作确认。','confidence':'仅限已接入检查','action':'继续使用项目；出现问题后根据请求编号查看错误记录。'})
 return reports

def collect():
 d={'updatedAt':now(),'services':[],'resources':{'status':'unknown','source':'Beszel'},'folioHealth':{'status':'unknown'},'folio':{'recentErrors':[]},'components':{},'diagnosisMode':'本机规则诊断 · 不调用大模型','externalProbe':False}
 for name,fn,target in [('kuma',kuma,'services'),('beszel',beszel,'resources'),('folio',errors,'folio'),('health',lambda:request('http://127.0.0.1:3122/folio/api/health'),'folioHealth')]:
  try:d[target]=fn();d['components'][name]='up'
  except Exception as e:d['components'][name]='unavailable';print(json.dumps({'time':now(),'component':name,'errorType':type(e).__name__}),flush=True)
 d['diagnosis']=diagnose(d)
 if (BASE/'drill-report.json').exists():d['drill']=json.loads((BASE/'drill-report.json').read_text())
 OUT.parent.mkdir(exist_ok=True);temp=OUT.with_suffix('.tmp');temp.write_text(json.dumps(d,ensure_ascii=False));os.replace(temp,OUT)
if __name__=='__main__':
 while True:
  try:collect()
  except Exception as e:print(json.dumps({'errorType':type(e).__name__}),flush=True)
  time.sleep(30)
