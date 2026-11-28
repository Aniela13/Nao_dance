const fs=require('fs'),vm=require('vm'),assert=require('assert');
const html=fs.readFileSync('web/index.html','utf8');
const code='//'+html.split('// Local Web Audio playback:')[1].split('// Restore the actual server state')[0];
const values={'music-mode':'groove',bpm:'100',speed:'1',beats:'64','music-offset':'0',routine:'stadium',intensity:'80',volume:'45'};
const nodes={};const events=[];let tick=null,oscillators=0,disconnected=0;
function $(key){const id=key.slice(1);return nodes[id]??=( {value:values[id]??'',addEventListener(){},files:[]} )}
const gain=()=>({gain:{value:0,setValueAtTime(){},exponentialRampToValueAtTime(){},setTargetAtTime(){}},connect(){},disconnect(){disconnected++}});
class AudioContext{constructor(){this.currentTime=0;this.destination={}}async resume(){}createGain(){return gain()}createOscillator(){oscillators++;return {frequency:{setValueAtTime(){}},connect(){},start(){},stop(){}}}}
const ctx=vm.createContext({$,youtubeReady:false,loadYouTube(){},AudioContext,connected:true,ready:true,busy:false,holding:null,render(){},error(e){events.push(e.message)},api:async(op)=>{events.push(op);return {active:true,dance_duration:42.4}},run:async(op)=>{events.push(op)},stop(){ctx.stopMusic();events.push('stop')},setInterval(fn){tick=fn;return 1},clearInterval(){tick=null},setTimeout(){return 2},clearTimeout(){}});
vm.runInContext(code,ctx);
(async()=>{
 await ctx.startDance();assert(events.includes('dance'));assert(tick);
 vm.runInContext('audioContext.currentTime=1.95',ctx);tick();assert(oscillators>0);
 ctx.stopMusic();assert(disconnected>0);assert.equal(tick,null);
 $('#music-mode').value='file';events.length=0;await ctx.startDance();assert(!events.includes('dance'));assert(events.some(x=>x.includes('Carga una')));
 $('#music-mode').value='silent';events.length=0;await ctx.startDance();assert(events.includes('dance'));ctx.stopMusic();
 console.log('Audio: instrumental, parada, archivo requerido y modo silencioso OK');
})().catch(e=>{console.error(e);process.exitCode=1});
