import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import {randomUUID} from 'node:crypto';
const root=process.env.FOLIO_DATA_DIR||'/data';
const logdir=path.join(root,'observability');
fs.mkdirSync(logdir,{recursive:true,mode:0o700});
const log=path.join(logdir,'events.jsonl');
function record(event){
 try{
  if(fs.existsSync(log)&&fs.statSync(log).size>2*1024*1024){
   for(let i=3;i>=1;i--){const src=i===1?log:log+'.'+(i-1);if(fs.existsSync(src))fs.renameSync(src,log+'.'+i);}
  }
  fs.appendFileSync(log,JSON.stringify({time:new Date().toISOString(),project:'folio',...event})+'\n',{mode:0o600});
 }catch{console.error(JSON.stringify({event:'observability_write_failed',project:'folio'}));}
}
export function health(){
 const checks={storage:'ok',notes:'ok',logging:'ok'};
 try{fs.accessSync(root,fs.constants.R_OK|fs.constants.W_OK);const f=path.join(root,'.health-'+randomUUID());fs.writeFileSync(f,'ok',{flag:'wx',mode:0o600});fs.unlinkSync(f);}catch{checks.storage='failed';}
 try{const f=path.join(root,'notes.json');if(!fs.existsSync(f))checks.notes='missing';else if(fs.statSync(f).size>32*1024*1024)checks.notes='too_large';else JSON.parse(fs.readFileSync(f,'utf8'));}catch{checks.notes='invalid';}
 try{fs.accessSync(logdir,fs.constants.W_OK);}catch{checks.logging='failed';}
 return {status:Object.values(checks).every(x=>x==='ok')?'up':'down',project:'folio',checks,time:new Date().toISOString(),uptimeSeconds:Math.floor(process.uptime())};
}
function category(status,body){
 if(status<400)return 'success';
 let msg='';try{msg=String(JSON.parse(body).error||'');}catch{}
 if(/401|403|鉴权|认证|授权|凭证/.test(msg))return 'upstream_auth_or_access';
 if(/429|限流|额度|余额/.test(msg))return 'upstream_rate_or_quota';
 if(/timeout|timed out|超时/i.test(msg))return 'upstream_timeout';
 if(/fetch failed|ECONN|ENOTFOUND|网络/i.test(msg))return 'upstream_network';
 return status>=500?'server_error':status===401||status===403?'access_denied':'request_rejected';
}
const emit=http.Server.prototype.emit;
http.Server.prototype.emit=function(event,...args){
 if(event!=='request')return emit.call(this,event,...args);
 const [req,res]=args;let pathname;
 try{pathname=new URL(req.url,'http://localhost').pathname;}catch{return emit.call(this,event,...args);}
 if(pathname==='/folio/api/health'||pathname==='/folio/api/health/live'){
  if(req.method!=='GET'&&req.method!=='HEAD'){res.writeHead(405);res.end();return true;}
  const h=pathname.endsWith('/live')?{status:'up',project:'folio',time:new Date().toISOString()}:health();
  res.writeHead(h.status==='up'?200:503,{'Content-Type':'application/json','Cache-Control':'no-store'});res.end(req.method==='HEAD'?undefined:JSON.stringify(h));return true;
 }
 if(!pathname.startsWith('/folio/api/'))return emit.call(this,event,...args);
 const routes=new Set(['read','ask','transcribe','notes','settings','sync','cloud','upload','export']);
 const part=pathname.slice('/folio/api/'.length).split('/')[0];const route='/folio/api/'+(routes.has(part)?part:':other');
 const id=randomUUID(),start=performance.now();res.setHeader('X-Request-ID',id);
 let parts=[],size=0;
 const capture=c=>{if(res.statusCode>=400&&c&&size<8192){const b=Buffer.isBuffer(c)?c:Buffer.from(String(c));parts.push(b.subarray(0,8192-size));size+=Math.min(b.length,8192-size);}};
 const write=res.write,end=res.end;res.write=function(c,...rest){capture(c);return write.call(this,c,...rest);};res.end=function(c,...rest){capture(c);return end.call(this,c,...rest);};
 let done=false;const finish=aborted=>{if(done)return;done=true;record({event:'request',requestId:id,method:['GET','POST','PUT','DELETE','PATCH','HEAD'].includes(req.method)?req.method:'OTHER',route,status:res.statusCode,durationMs:Math.round(performance.now()-start),category:aborted?'connection_aborted':category(res.statusCode,Buffer.concat(parts).toString()),aborted});parts=[];};
 res.once('finish',()=>finish(false));res.once('close',()=>finish(!res.writableFinished));
 return emit.call(this,event,...args);
};
process.on('uncaughtExceptionMonitor',()=>record({event:'uncaught_exception',category:'process_error'}));
record({event:'process_started',category:'lifecycle'});
