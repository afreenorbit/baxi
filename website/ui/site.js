// What every page of the website shares.
const $=id=>document.getElementById(id), H={'X-Baxi-Page':'1','Content-Type':'application/json'};
const make=(tag,text='',cls='')=>{const n=document.createElement(tag);n.textContent=text;if(cls)n.className=cls;return n};
/** Asks our own server. Gives {ok, data} or {ok:false, why}, and goes home when the sign-in is over. */
async function ask(path,how={}){
  try{const r=await fetch(path,{...how,headers:H,body:how.body&&JSON.stringify(how.body)});
    if(r.status===401){location.href='/';return{ok:false,why:''}}
    const json=(r.headers.get('Content-Type')||'').includes('json'),data=json?await r.json():await r.text();
    return r.ok?{ok:true,data}:{ok:false,why:!json&&data.length<200?data:'Something went wrong. Try again in a moment.'}}
  catch{return{ok:false,why:"I can't reach the internet. Check your connection."}}}
/** An email draft in a chat (letter() in pi/baxi/phone_app.py) as {to, subject, body, address, sources}, or null. */
function letterOf(text){const m=/^✉ (.*)\n(.*)\n\n([\s\S]+)$/.exec(text);if(!m)return null;
  const lines=m[3].split('\n'),sources=[];let address='';
  for(let last;(last=/^(📮|🔗) (\S+) ?(.*)$/u.exec(lines.at(-1)||''));lines.pop())last[1]==='📮'?address=last[2]:/^https?:\/\//.test(last[2])&&sources.unshift({url:last[2],title:last[3]||last[2]});
  return{to:m[1],subject:m[2],body:lines.join('\n').trim(),address,sources}}
const mailto=(address,subject,body)=>'mailto:'+encodeURIComponent(address||'').replace('%40','@')+'?subject='+encodeURIComponent(subject)+'&body='+encodeURIComponent(body.replace(/\r?\n/g,'\r\n'));
/* The words in the language you picked. Anything marked data-words is translated; what has no translation stays in English. */
let WORDS={},LANG='en-IN';const FIXED=[];
const T=s=>WORDS[LANG]?.[s]||s;
async function wear(lang){
  if(!Object.keys(WORDS).length){try{WORDS=await fetch('/words.json').then(r=>r.json())}catch{}
    for(const box of document.querySelectorAll('[data-words]')){const w=document.createTreeWalker(box,NodeFilter.SHOW_TEXT,n=>n.data.trim()&&!n.parentElement.closest('script,style,svg,[data-same]')?1:2);while(w.nextNode())FIXED.push([w.currentNode,'data',w.currentNode.data]);
      for(const [q,a] of [['[placeholder]','placeholder'],['.colour','title'],['.colour','ariaLabel']])for(const n of box.querySelectorAll(q))FIXED.push([n,a,n[a]])}}
  LANG=lang||'en-IN';document.documentElement.lang=LANG;
  for(const [n,a,en] of FIXED)n[a]=en.replace(en.trim(),()=>T(en.trim()))}
