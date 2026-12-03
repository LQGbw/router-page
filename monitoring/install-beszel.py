from pathlib import Path
import os,shutil,secrets,subprocess,json,urllib.request,time
base=Path('/home/ubuntu/project-doctor');private=base/'private';private.mkdir(mode=0o700,exist_ok=True)
creds=private/'beszel.json'
if not creds.exists():creds.write_text(json.dumps({'identity':'monitor@project-harbor.local','password':secrets.token_urlsafe(32)}));creds.chmod(0o600)
c=json.loads(creds.read_text())
for name in ['beszel','beszel-agent']:
 src=base/'downloads'/f'{name}_linux_amd64'/name
 assert src.exists(),str(src)
 shutil.copy(src,base/name);(base/name).chmod(0o755)
(base/'beszel-data').mkdir(exist_ok=True)
env=private/'beszel.env';env.write_text('CONTAINER_DETAILS=false\nCHECK_UPDATES=false\nDISABLE_PASSWORD_AUTH=false\n');env.chmod(0o600)
def unit(name,exe,extra=''):
 return f'''[Unit]
Description=Project Harbor {name}
After=network-online.target
[Service]
User=ubuntu
WorkingDirectory={base}
EnvironmentFile={private}/{name}.env
ExecStart={exe}
Restart=on-failure
RestartSec=5
MemoryMax=256M
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ReadWritePaths={base}
{extra}
[Install]
WantedBy=multi-user.target
'''
def run(*args):subprocess.run(args,check=True,stdout=subprocess.DEVNULL)
service=base/'beszel.service';service.write_text(unit('beszel',f'{base}/beszel serve --http=127.0.0.1:8090 --dir={base}/beszel-data'))
run('sudo','cp',str(service),'/etc/systemd/system/project-beszel.service');run('sudo','systemctl','daemon-reload');run('sudo','systemctl','enable','--now','project-beszel')
def api(p,data=None,token=None):
 req=urllib.request.Request('http://127.0.0.1:8090'+p,data=json.dumps(data).encode() if data else None,headers={'Content-Type':'application/json',**({'Authorization':token} if token else {})})
 with urllib.request.urlopen(req,timeout=10) as r:return json.load(r)
for i in range(30):
 try: first=api('/api/beszel/first-run');break
 except Exception:time.sleep(1)
if first['firstRun']:api('/api/beszel/create-user',{'email':c['identity'],'password':c['password']})
auth=api('/api/collections/users/auth-with-password',c);token=auth['token'];key=api('/api/beszel/info',token=token)['key']
systems=api('/api/collections/systems/records',token=token)['items']
if not systems:
 s=api('/api/collections/systems/records',{'name':'腾讯云 · 项目服务器','host':'127.0.0.1','port':'45876','users':[auth['record']['id']],'status':'pending','info':{}},token)
else:s=systems[0]
c['system']=s['id'];creds.write_text(json.dumps(c));creds.chmod(0o600)
(base/'agent-data').mkdir(exist_ok=True)
agentenv=private/'beszel-agent.env';agentenv.write_text(f'KEY="{key}"\nLISTEN=127.0.0.1:45876\nDATA_DIR=/home/ubuntu/project-doctor/agent-data\nCONTAINER_DETAILS=false\n');agentenv.chmod(0o600)
service=base/'beszel-agent.service';service.write_text(unit('beszel-agent',f'{base}/beszel-agent', 'SupplementaryGroups=docker'))
run('sudo','cp',str(service),'/etc/systemd/system/project-beszel-agent.service');run('sudo','systemctl','daemon-reload');run('sudo','systemctl','enable','--now','project-beszel-agent')
print('Beszel hub and agent installed on loopback; first admin initialized; credentials stored privately.')
