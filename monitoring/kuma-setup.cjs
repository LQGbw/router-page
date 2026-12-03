const fs=require('fs');const {io}=require('/app/node_modules/socket.io-client');
const p='/app/data/harbor-credentials.json';
const creds=fs.existsSync(p)?JSON.parse(fs.readFileSync(p)): {username:'harbor-monitor',password:require('crypto').randomBytes(32).toString('base64url')};
if(!fs.existsSync(p))fs.writeFileSync(p,JSON.stringify(creds),{mode:0o600});
const s=io('http://127.0.0.1:3001',{transports:['websocket']});
const call=(name,...args)=>new Promise((resolve,reject)=>s.timeout(20000).emit(name,...args,(err,result)=>err?reject(err):result?.ok===false?reject(Error(result.msg)):resolve(result)));
let monitors={};s.on('monitorList',d=>monitors=d);
s.once('connect',async()=>{try{
 await new Promise(r=>setTimeout(r,1000));
 try{await call('setup',creds.username,creds.password);}catch(e){if(!e.message.includes('initialized'))throw e;}
 await call('login',creds);
 const specs=[['hub','项目港 · 页面','http://172.21.0.1:3118/hub/api/projects'],['folio','拾页 · 健康检查','http://folio-reader-v1:3000/folio/api/health'],['folio-page','拾页 · 页面','http://folio-reader-v1:3000/folio'],['grocery','菜菜参谋 · 页面','http://grocery-agent:3000/'],['xinci','心词 · 页面','http://caddy/'],['drill','演练 · 隔离探针','http://172.21.0.1:3119/health']];
 const map={};for(const [slug,name,url] of specs){
 let old=Object.values(monitors).find(m=>m.name===name);
 if(old){map[slug]=old.id;continue;}
 const result=await call('add',{name,type:'http',url,method:'GET',interval:60,retryInterval:20,maxretries:1,timeout:10,maxredirects:5,accepted_statuscodes:['200-299'],active:true,notificationIDList:{},conditions:[],kafkaProducerBrokers:[],kafkaProducerSaslOptions:{},rabbitmqNodes:[],ignoreTls:false,upsideDown:false,headers:slug==='xinci'?JSON.stringify({Host:'192.0.2.10'}):null});map[slug]=result.monitorID;
 }
 try{await call('getStatusPage','harbor');}catch{await call('addStatusPage','项目港内部监控','harbor');}
 const page=await call('getStatusPage','harbor');
 await call('saveStatusPage','harbor',{...page.config,slug:'harbor',title:'项目港内部监控',domainNameList:[],autoRefreshInterval:60},'', [{name:'本机监控',monitorList:Object.values(map).map(id=>({id,sendUrl:false}))}]);
 await call('setSettings',{keepDataPeriodDays:30,checkUpdate:false,checkBeta:false,serverTimezone:'Asia/Shanghai',entryPage:'dashboard'},null);
 fs.writeFileSync('/app/data/harbor-monitors.json',JSON.stringify(map));console.log(JSON.stringify({configured:map}));s.disconnect();process.exit(0);
}catch(e){console.error(e.message);s.disconnect();process.exit(1);}});
setTimeout(()=>{console.error('setup timed out');process.exit(1)},90000);
