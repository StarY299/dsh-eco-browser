import http from 'node:http';
import {spawnSync} from 'node:child_process';
const base='http://127.0.0.1:'+process.argv[2];
async function list(){return (await fetch(base+'/json/list')).json()}
async function cdp(target,method,params={}){
 const ws=new WebSocket(target.webSocketDebuggerUrl);
 return new Promise((resolve,reject)=>{
  const timeout=setTimeout(()=>{ws.close();reject(Error('timeout '+method))},9000);
  ws.onopen=()=>ws.send(JSON.stringify({id:1,method,params}));
  ws.onmessage=e=>{const data=JSON.parse(e.data);if(data.id!==1)return;clearTimeout(timeout);ws.close();if(data.error)reject(Error(data.error.message));else resolve(data.result)};
 })
}
async function js(t,expression){
 const r=await cdp(t,'Runtime.evaluate',{expression,awaitPromise:true,returnByValue:true});
 if(r.exceptionDetails) throw Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
 return r.result.value;
}
const server=http.createServer((req,res)=>{res.setHeader('Content-Type','text/html; charset=utf-8');res.end('<title>Eco Fixture</title><input id="name"><input type="password" id="pw" style="display:none"><button id="go" onclick="document.title=document.querySelector(\'input\').value">Save</button>')});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
try{
 const entries=await list();
 const worker=entries.find(t=>t.url.endsWith('/worker.js') && t.url.startsWith('chrome-extension:'));
 if(!worker) throw Error('Launch the isolated browser and run this test before its extension worker sleeps.');
 const extensionId=new URL(worker.url).hostname;
 const page=entries.find(t=>t.type==='page' && t.url==='about:blank')||entries.find(t=>t.url.startsWith('http://127.0.0.1:'));
 const fixture='http://127.0.0.1:'+server.address().port+'/';
 await cdp(page,'Page.bringToFront');
 await cdp(page,'Page.navigate',{url:fixture});
 await new Promise(r=>setTimeout(r,650));
 console.log('worker',!!worker, 'title',await js(page,'document.title'));
 const browser=await (await fetch(base+'/json/version')).json();
 const choices=(await cdp(browser,'Target.getTargets',{filter:[{type:'tab'}]})).targetInfos;

 const selected=choices.find(x=>x.url.startsWith(fixture));
 console.log('popup',await cdp(await (await fetch(base+'/json/version')).json(),'Extensions.triggerAction',{id:extensionId,targetId:selected.targetId}));
 await new Promise(r=>setTimeout(r,700));
 const popup=(await list()).find(t=>t.url==='chrome-extension://'+extensionId+'/popup.html');
 if(!popup)throw Error('Popup unavailable');
 console.log('grant',await js(popup,"action('share').then(()=>document.getElementById('status').textContent)"));
 const call=(name,args={})=>({jsonrpc:'2.0',id:1,method:'tools/call',params:{name:'browser_'+name,arguments:args}});
 const run=(...messages)=>spawnSync('python',['-B','bridge.py'],{input:messages.map(m=>JSON.stringify(m)+'\n').join(''),encoding:'utf8',timeout:20000}).stdout.trim().split('\n').map(s=>JSON.parse(s).result);
 const val=r=>JSON.parse(r.content[0].text);
 const [status]=run(call('status'));console.log('status',status.content[0].text);
 if(!val(status).connected)throw Error('Not connected');
 const target=val(run(call('targets'))[0])[0].targetId;
 if(!run(call('read',{target:'unshared'}))[0].isError) throw Error('Unshared target was accepted');
 // An exception in the isolated document can reach Chromium as a null result.
 const blocked = run(call('fill', {target, selector: '#pw', text: 'rejected'}))[0];
 if (!blocked.isError || await js(page, "document.querySelector('#pw').value.length") !== 0) {
   throw Error('Expected a rejected password fill and an empty field');
 }
 const results=run(call('fill',{target,selector:'#name',text:'Eco Working'}),call('click',{target,selector:'#go'}),call('eval',{target,expression:'document.title'}),call('screenshot',{target}));
 console.log(results.map(r=>r.content[0].type==='image'?r.content[0].data.length:r.content[0].text));
 if(val(results[2])!=='Eco Working'||results[3].content[0].type!=='image')throw Error('E2E failed');
 await js(worker,'disconnect(current)');
 if(val(run(call('status'))[0]).connected) throw Error('Disconnect failed');
 console.log('Browser smoke test passed');
}finally{server.close();server.closeAllConnections();}
