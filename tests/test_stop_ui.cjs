const fs=require('fs'),vm=require('vm'),assert=require('assert');
const html=fs.readFileSync('web/index.html','utf8');
const stopCode=html.slice(html.indexOf('async function stop(){'),html.indexOf('function move(dir)'));
const keyCode=html.slice(html.indexOf('window.onkeydown='),html.indexOf('window.onkeyup='));
const elements={},calls=[];let silent=0;
const ctx=vm.createContext({window:{},connected:true,holding:'forward',keys:{w:'forward'},move(){},stopMusic(){silent++},$(s){return elements[s]??={textContent:''}},api:async(op)=>{calls.push(op)},error(e){throw e}});
vm.runInContext(stopCode+keyCode,ctx);
(async()=>{for(const [code,tagName] of [['Space','INPUT'],['Escape','SELECT']]){let prevented=false;ctx.window.onkeydown({code,target:{tagName},preventDefault(){prevented=true}});await Promise.resolve();assert(prevented)}assert.equal(silent,2);assert.deepEqual(calls,['stop','stop']);console.log('Parada UI: espacio y Escape funcionan con foco en controles');})().catch(e=>{console.error(e);process.exitCode=1});
