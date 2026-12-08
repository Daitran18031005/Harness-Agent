const test = require('node:test');
const assert = require('node:assert/strict');
const {VoiceCapture, SerialVoiceQueue} = require('../ui/channels/hotline/voice_capture.js');
const options = {startMs:80,bargeMs:180,preRollMs:300,minSpeechMs:200,specMs:200,endSilenceMs:700};
const frame = value => new Float32Array(320).fill(value); // 20 ms at 16 kHz
function feed(capture, count, value, playing=false) {
  let last;
  for(let i=0;i<count;i++) last=capture.accept(frame(value),16000,playing,false);
  return last;
}
const tick = () => new Promise(resolve => setImmediate(resolve));

test('full brief renders historical blocker and locality without inventing a shipping address', () => {
  const fs=require('node:fs'), vm=require('node:vm');
  const source=fs.readFileSync(require.resolve('../ui/channels/hotline/app.js'),'utf8');
  function node(tag,attrs,...children) {
    return {children:children.flat(Infinity).filter(c=>c!=null),
      append(...items){this.children.push(...items.flat(Infinity).filter(c=>c!=null));},
      replaceChildren(...items){this.children=items;}};
  }
  const box=node();
  const context={buildEl:node,$:()=>box,currentPrefs:{lang:'vi'}};
  vm.createContext(context);
  vm.runInContext(source.slice(source.indexOf('const formatMoney ='),source.indexOf('let briefLoadVersion =')),context);
  context.renderCallBrief({has_history:true,call_brief:{customer_name:'Loan',known_location:'Cần Thơ',
    blocker:'chờ con gái quyết',history_context:{blocker_is_historical:true},
    profile_facts:{customer_name:'Loan',honorific:'cô',budget_vnd:5000000},fact_labels:{budget_vnd:'Ngân sách dự kiến'}}});
  const text=n=>typeof n==='object' ? n.children.map(text).join(' ') : String(n);
  const rendered=text(box);
  assert.match(rendered,/Khu vực khách đã cung cấp Cần Thơ/);
  assert.match(rendered,/Địa chỉ giao hàng Chưa có địa chỉ giao hàng đầy đủ/);
  assert.match(rendered,/chờ con gái quyết \(ghi nhận lần trước, cần xác nhận lại\)/);
  assert.match(rendered,/Ngân sách dự kiến 5\.000\.000đ/);
  assert.doesNotMatch(rendered,/customer_name|budget_vnd|honorific/);
});

test('resolved caller refreshes the full brief and stale calls cannot replace it', async () => {
  const fs=require('node:fs'), vm=require('node:vm');
  const source=fs.readFileSync(require.resolve('../ui/channels/hotline/app.js'),'utf8');
  const elements=new Map(), requests=[], renders=[];
  const $=id=>{
    if(!elements.has(id)) elements.set(id,{hidden:true,textContent:'',value:'0958421083',replaceChildren(){}});
    return elements.get(id);
  };
  const context={$,convId:'loan-call',currentPhone:'0958421083',URLSearchParams,
    buildEl:()=>({}),renderCallBrief:data=>renders.push(data),
    api:url=>new Promise(resolve=>requests.push({url,resolve}))};
  vm.createContext(context);
  vm.runInContext(source.slice(source.indexOf('let briefLoadVersion ='),source.indexOf('function showHandoffCard(')),context);
  const first=context.loadCallBrief({conversationId:'loan-call',background:true});
  assert.match(requests[0].url,/conversation_id=loan-call/);
  requests[0].resolve({call_brief:{customer_id:'C034',customer_name:'Loan',previous_calls_count:1}});
  await first;
  assert.equal($('brief').hidden,false);
  assert.match($('brief').textContent,/Loan/);
  assert.equal(renders.length,1);
  const stale=context.loadCallBrief({conversationId:'loan-call',background:true});
  context.convId='dung-call';
  const current=context.loadCallBrief({conversationId:'dung-call',background:true});
  requests[2].resolve({call_brief:{customer_id:'C035',customer_name:'Dung'}});await current;
  requests[1].resolve({call_brief:{customer_id:'C034',customer_name:'Loan'}});await stale;
  assert.match($('brief').textContent,/Dung/);
  assert.equal(renders.length,2);
  assert.match(source,/loadCallBrief\(\{ conversationId: requestCall, background: true \}\)/);
});

test('queued chunks preload before playback and start timing uses actual playback', async () => {
  const fs=require('node:fs'), vm=require('node:vm');
  const source=fs.readFileSync(require.resolve('../ui/channels/hotline/app.js'),'utf8');
  const audio=[];
  class FakeAudio {
    constructor(){this.plays=0;audio.push(this);}
    load(){this.loaded=true;}
    play(){this.plays++;return Promise.resolve();}
    pause(){}
  }
  const context={Audio:FakeAudio,playQueue:[],playing:null,playToken:0,window:{},starts:[]};
  vm.createContext(context);
  vm.runInContext(source.slice(source.indexOf('function prepareAudio('),source.indexOf('function stopSpeaking(')),context);
  context.enqueue({audio_b64:'fake',audio_mime:'audio/wav',onStart:()=>context.starts.push(1)});
  context.enqueue({audio_b64:'fake',audio_mime:'audio/wav',onStart:()=>context.starts.push(2)});
  assert.equal(audio[1].loaded,true);
  assert.equal(audio[1].plays,0);
  assert.deepEqual(context.starts,[]);
  audio[0].onplaying();audio[0].onended();await tick();
  assert.equal(audio[1].plays,1);
  assert.deepEqual(context.starts,[1]);
  audio[1].onplaying();audio[1].onended();await tick();
  assert.deepEqual(context.starts,[1,2]);
});

test('a short acknowledgement is retained, silence is not sent', () => {
  const capture = new VoiceCapture(options);
  assert.equal(feed(capture,50,0).utterance,undefined);
  feed(capture,12,.1); // 240 ms: used to be discarded by the 400 ms threshold
  const event=feed(capture,35,0);
  assert.ok(event.utterance.length);
  assert.ok(event.utterance.some(f=>f[0]>.09));
});
test('capture continues while an agent request is busy and next turns stay serialized', async () => {
  const capture=new VoiceCapture(options), runs=[], releases=[];
  const queue=new SerialVoiceQueue(turn=>{runs.push(turn);return new Promise(r=>releases.push(r));},()=>capture.speaking);
  queue.enqueue({frames:[frame(.2)],rate:16000});
  assert.equal(queue.busy,true);
  feed(capture,15,.1);
  const correction=feed(capture,35,0);
  queue.enqueue({frames:correction.utterance,rate:16000});
  queue.enqueue({frames:[frame(.3)],rate:16000});
  assert.equal(runs.length,1);
  releases.shift()(); await tick();
  assert.equal(runs.length,2);
  assert.ok(runs[1].frames.some(f=>f[0]>.29));
  assert.ok(runs[1].frames.some(f=>f[0]>.09&&f[0]<.11));
  releases.shift()(); await tick();
  assert.equal(queue.busy,false);
});
test('new speech interrupts playback and an incomplete utterance delays queued dispatch', async () => {
  const capture=new VoiceCapture(options);
  const started=feed(capture,9,.1,true);
  assert.equal(started.started,true);
  let calls=0;
  const queue=new SerialVoiceQueue(async()=>{calls++;},()=>capture.speaking);
  queue.enqueue({frames:[frame(.3)],rate:16000});
  assert.equal(calls,0);
  feed(capture,4,.1,true); feed(capture,35,0,true);
  await queue.drain();
  assert.equal(calls,1);
});
test('hanging up clears queued audio and old completion cannot unlock a new request', async () => {
  const releases=[], queue=new SerialVoiceQueue(()=>new Promise(r=>releases.push(r)));
  queue.enqueue({frames:[frame(.1)]}); queue.enqueue({frames:[frame(.2)]});
  queue.reset(); queue.enqueue({frames:[frame(.3)]});
  releases.shift()(); await tick();
  assert.equal(queue.busy,true);
  assert.equal(queue.pending.length,0);
  releases.shift()(); await tick();
  assert.equal(queue.busy,false);
});
