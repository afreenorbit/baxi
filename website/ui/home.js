// The first page moves: Baxi's little show, the language buttons, and what happens as you scroll. Uses GSAP, in /ui/gsap.
// Without GSAP, or for people who asked for less motion, everything stays readable and Baxi is drawn mid-page, writing.
const TASKS=[
  {title:'DBMS assignment',you:['DBMS assignment?',"I'll do it later."],doing:['reading chapter 3...','writing page one...'],when:'Friday at 5 PM'},
  {title:'Passport',you:['Renew my passport?','Maybe next month.'],doing:['looking up the steps...','making a checklist...'],when:'Sunday at 11 AM'},
  {title:'Dentist',you:['Call the dentist?','Tomorrow. Promise.'],doing:['finding a free time...','writing what to say...'],when:'Tuesday at 6 PM'}];
const LINES=[[-98,-34,24],[-98,-8,14],[-98,18,22],[-98,44,92],[-98,70,60]];       // where each written line starts and ends on the paper, as in home.html

/* ---------- the arms: a hand is moved, and the arm bends after it ---------- */
const HANDS={left:{x:294,y:592,bend:-.75},right:{x:466,y:544,bend:-.55}},SHOULDER={left:[219,524],right:[620,524]};
function drawArms(){
  const arms=document.querySelectorAll('#arms .arm');
  ['left','right'].forEach((side,i)=>{
    const h=HANDS[side],[x,y]=SHOULDER[side],dx=h.x-x,dy=h.y-y,far=Math.hypot(dx,dy)||1,slack=Math.sqrt(Math.max(0,250*250-far*far))*h.bend*(side==='left'?-1:1);
    const d=`M${x} ${y}Q${(x+h.x)/2-dy/far*slack} ${(y+h.y)/2+dx/far*slack} ${h.x} ${h.y}`;
    arms[i*2].setAttribute('d',d);arms[i*2+1].setAttribute('d',d);
    $(side).setAttribute('transform',`translate(${h.x} ${h.y})`)})}
drawArms();

/* ---------- the languages ---------- */
let picked='',shown='';                                    // picked: what they really chose. shown: on Baxi's screen now
const picture=lang=>'/preview.png?name=friend&lang='+lang;
function press(lang){for(const b of $('chips').children)b.setAttribute('aria-pressed',b.dataset.lang===lang)}
let greet=lang=>{$('hello').setAttribute('href',picture(lang));$('hello').setAttribute('visibility','visible')};
for(const [code,name] of Object.entries(LANGUAGES)){
  const b=make('button',name);b.dataset.lang=code;b.lang=code;b.title=IN_ENGLISH[code]||'English';b.setAttribute('aria-pressed',false);
  b.onclick=()=>{picked=shown=code;press(code);$('pick').textContent='Baxi will speak '+(IN_ENGLISH[code]||'English')+' with you';
    const i=new Image();i.onload=()=>{if(shown===code)greet(code)};i.src=picture(code)};
  $('chips').append(b)}

/* ---------- the show ---------- */
function show(){
  const PAPER={x:412,y:562},task=$('task'),lines=[...$('ink').children],sheets=[...$('started').children],arts=[...$('arts').children];
  const paper={x:PAPER.x,y:PAPER.y,scale:1,turn:0},movePaper=()=>task.setAttribute('transform',`translate(${paper.x} ${paper.y}) rotate(${paper.turn}) scale(${paper.scale})`);
  const see=(id,on)=>$(id).setAttribute('visibility',on?'inherit':'hidden');   // inherit: a part never shows through a layer that is off
  const LAYERS=['face','ask','told','hello'];
  /** Only these parts of Baxi's screen are lit. */
  const screen=(...on)=>{for(const l of LAYERS)if(l!=='hello'||!visiting)see(l,on.includes(l))};
  const eyes=happy=>{see('open',!happy);see('happy',happy)};
  const hand=(side,to)=>gsap.to(HANDS[side],{duration:.5,ease:'power2.inOut',...to,onUpdate:drawArms});
  const carry=to=>gsap.to(paper,{duration:.6,ease:'power2.inOut',...to,onUpdate:movePaper});
  const look=(x,y,duration=.3)=>gsap.to('#eyes',{x,y,duration,ease:'power2.out'});
  const REST={left:{x:252,y:644,bend:-.45},right:{x:596,y:644,bend:-.45}};
  let turn=0,now=null,stopped=false,away=false,visiting=false,waiting=false,hellos=0;
  const settle=()=>now?.paused(stopped||away||visiting);
  const play=t=>{now=t;settle()};

  gsap.set('#head',{svgOrigin:'277 400'});gsap.set('#hop',{svgOrigin:'412 654'});gsap.set('#cap',{svgOrigin:'246 46'});gsap.set('#you',{svgOrigin:'62 118'});gsap.set('#open',{transformOrigin:'50% 50%'});gsap.set('#tick',{transformOrigin:'50% 50%'});
  gsap.timeline({repeat:-1,repeatDelay:3.1}).to('#open',{scaleY:.08,duration:.07}).to('#open',{scaleY:1,duration:.11});

  const jump=(high=26)=>gsap.timeline().to('#hop',{scaleY:.955,scaleX:1.025,duration:.12}).to('#hop',{y:-high,scaleY:1.03,scaleX:.985,duration:.2,ease:'power2.out'}).to('#cap',{y:-12,duration:.16,ease:'power2.out'},'<.08')
    .to('#hop',{y:0,scaleY:.965,scaleX:1.02,duration:.2,ease:'power2.in'}).to('#cap',{y:0,duration:.3,ease:'bounce.out'}).to('#hop',{scaleY:1,scaleX:1,duration:.4,ease:'elastic.out(1,.5)'},'<');

  /** Someone puts a thing off. It lands in "Later", and Baxi takes it straight out again. */
  function arrive(){
    const t=TASKS[turn],l=gsap.timeline({onComplete:()=>write(0)});
    l.call(()=>{$('you1').textContent=t.you[0];$('you2').textContent=t.you[1];$('title').textContent=t.title;$('says').textContent='';arts.forEach((a,i)=>a.setAttribute('visibility',i===turn?'inherit':'hidden'));
        see('tick',false);see('task',false);see('you',true);eyes(false);screen('face');gsap.set(lines,{attr:{'stroke-dasharray':1,'stroke-dashoffset':1}})})
      .fromTo('#you',{scale:0,rotation:-12},{scale:1,rotation:0,duration:.45,ease:'back.out(1.8)'})
      .add(look(-26,-10),'<').to('#head',{rotation:-3,duration:.35,ease:'power2.out'},'<')
      .call(()=>{Object.assign(paper,{x:92,y:150,scale:.2,turn:-30});movePaper();see('task',true)},null,'+=1.35')
      .add(carry({y:584,scale:.5,turn:5,duration:.62,ease:'power2.in'})).add(look(-30,24,.55),'<').to('#you',{scale:0,duration:.25,ease:'back.in(1.6)'},'<')
      .add(hand('left',{x:104,y:556,bend:.5,duration:.42}),'+=.12').to('#head',{rotation:-6,duration:.4},'<')
      .add(carry({...PAPER,scale:1,turn:0,duration:.75,ease:'back.out(1.1)'}),'+=.08').add(hand('left',{x:294,y:592,bend:-.75,duration:.7}),'<').add(look(0,12,.6),'<').to('#head',{rotation:2,duration:.6,ease:'power2.out'},'<');
    play(l)}

  /** It writes the first page. from: the line it is at, because it had already started when you opened the page. */
  function write(from){
    const t=TASKS[turn],l=gsap.timeline({onComplete:ask}),at=(x,y)=>({x:PAPER.x+x+32,y:PAPER.y+y-36,bend:-.55});
    l.call(()=>{see('pencil',true);see('finger',false)});
    lines.slice(from).forEach((line,i)=>{
      const [x,y,to]=LINES[from+i],long=(to-x)/150;
      l.call(()=>{$('says').textContent=t.doing[from+i>1?1:0]}).add(hand('right',{...at(x,y),duration:.24}))
        .to(line,{attr:{'stroke-dashoffset':0},duration:long,ease:'none'}).add(hand('right',{...at(to,y),duration:long,ease:'none'}),'<')
        .fromTo('#eyes',{x:-12},{x:12,y:14,duration:long,ease:'none'},'<').to('#head',{rotation:i%2?1:3,duration:long,ease:'sine.inOut'},'<')});
    play(l)}

  /** Nothing goes into a calendar without a clear yes, here too. */
  function ask(){
    const l=gsap.timeline({onComplete:wait});
    l.call(()=>{$('when').textContent=TASKS[turn].when;see('pencil',false);screen('ask')},null,'+=.35').add(jump(12)).to('#head',{rotation:0,duration:.3},'<').set('#eyes',{x:0,y:0})
      .add(carry({y:576,turn:-3,duration:.4}),'<').add(hand('left',{x:294,y:604,duration:.4}),'<')
      .call(()=>see('finger',true)).add(hand('right',{x:648,y:300,bend:.35,duration:.5,ease:'back.out(1.3)'}),'<');
    play(l);waiting=true}
  function wait(){play(gsap.timeline({repeat:4,onComplete:()=>answer('')}).add(hand('right',{x:628,duration:.22,ease:'power1.in'}),'+=.9').add(hand('right',{x:648,duration:.35}))
    .to('#head',{rotation:-1.6,duration:.3,yoyo:true,repeat:1,ease:'sine.inOut'},'<'))}

  function answer(said){
    if(!waiting)return;waiting=false;now?.kill();
    const t=TASKS[turn],l=gsap.timeline({onComplete:hello}),press=said&&'#'+said;
    if(press)l.to(press,{scale:.9,transformOrigin:'50% 65%',duration:.08,yoyo:true,repeat:1});
    l.call(()=>{$('told1').textContent=said==='yes'?'Added':said==='no'?'Okay, not added':'No answer';$('told2').textContent=said==='yes'?t.when:said==='no'?'The first page is ready':'So I added nothing';
      $('says').textContent='';eyes(said==='yes');screen('face','told');see('finger',false);gsap.set('#eyes',{x:0,y:said==='yes'?0:8})});
    if(said==='yes'){
      const bits=[...$('bits').children];
      l.call(()=>{see('tick',true);see('bits',true)}).fromTo('#tick',{scale:2.4,rotation:-30},{scale:1,rotation:-8,duration:.3,ease:'back.out(2)'}).add(jump(40),'<')
        .add(hand('left',{x:150,y:330,bend:.4,duration:.35,ease:'back.out(1.6)'}),'<').add(hand('right',{x:716,y:310,bend:.4,duration:.35,ease:'back.out(1.6)'}),'<')
        .fromTo(bits,{x:i=>330+i*24,y:120,rotation:0,opacity:1},{x:i=>[-20,90,170,300,520,660,740,830][i],y:i=>[150,40,-30,-60,-64,-26,50,160][i],rotation:i=>i*95-300,duration:.7,ease:'power3.out',stagger:.012},'<')
        .to(bits,{y:'+=420',rotation:'+=160',opacity:0,duration:1.1,ease:'power1.in',stagger:.02}).call(()=>see('bits',false))
        .add(hand('left',{x:294,y:616,bend:-.75}),'<.1')}
    else l.to('#head',{rotation:said?-3:3,duration:.25,yoyo:true,repeat:3,ease:'sine.inOut'}).to({},{duration:.7});
    // started is started, whatever the answer was
    l.add(hand('right',{x:530,y:560,bend:-.4,duration:.4}),'-=.3').add(look(24,10),'<')
      .add(carry({x:738,y:500,scale:.5,turn:8,duration:.55})).add(hand('right',{x:730,y:470,bend:.2,duration:.55}),'<').add(hand('left',{...REST.left,duration:.5}),'<')
      .add(carry({y:592,duration:.28,ease:'power2.in'})).add(hand('right',{y:548,duration:.28,ease:'power2.in'}),'<')
      .call(()=>{see('task',false);sheets[turn].setAttribute('visibility','visible')}).from(sheets[turn],{y:-8,duration:.3,ease:'bounce.out'}).add(hand('right',REST.right),'<');
    play(l)}

  /** Between two tasks it says hello, each time in another language. */
  function hello(){
    const some=['hi-IN','ta-IN','bn-IN','ur-IN','kn-IN','ml-IN'],lang=picked||some[hellos++%some.length],l=gsap.timeline({onComplete:()=>{turn=(turn+1)%TASKS.length;arrive()}}),i=new Image();
    i.onload=()=>{$('hello').setAttribute('href',i.src)};i.src=picture(lang);
    l.call(()=>{if(i.complete&&i.naturalWidth){screen('hello');if(!picked)press(lang)}else{screen('face');eyes(true)}},null,'+=.3').add(look(0,0),'<')
      .add(hand('right',{x:706,y:330,bend:.35,duration:.4,ease:'back.out(1.5)'}),'<').to('#head',{rotation:3,duration:.3},'<');
    for(let k=0;k<3;k++)l.add(hand('right',{x:738,duration:.18,ease:'sine.inOut'})).add(hand('right',{x:700,duration:.18,ease:'sine.inOut'}));
    l.add(hand('right',{...REST.right,duration:.5}),'+=.35').to('#head',{rotation:0,duration:.4},'<');
    if(turn===TASKS.length-1)l.to(sheets,{y:74,duration:.35,stagger:.05,ease:'power2.in'},'<').call(()=>{sheets.forEach(s=>s.setAttribute('visibility','hidden'));gsap.set(sheets,{y:0})});
    play(l)}

  /** They picked a language. The show waits while Baxi says hello in it. */
  let back=null;
  greet=lang=>{visiting=true;settle();$('hello').setAttribute('href',picture(lang));see('hello',true);jump(20);back?.kill();
    back=gsap.delayedCall(3.6,()=>{visiting=false;see('hello',false);settle()})};

  for(const said of ['yes','no']){const b=$(said);b.onclick=()=>{if(stopped)$('pause').click();answer(said)};b.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();b.onclick()}};
    b.onfocus=()=>{if(waiting)now.pause()};b.onblur=()=>settle()}                      // someone on the keyboard gets all the time they need
  $('pause').onclick=()=>{stopped=!stopped;$('pause').textContent=stopped?'Play':'Pause';settle()};
  $('under-show').hidden=false;
  new IntersectionObserver(seen=>{away=!seen.at(-1).isIntersecting;settle()}).observe($('show'));
  gsap.from('.hero .marker',{backgroundSize:'0% 100%',duration:.8,delay:.35,ease:'power2.inOut'});
  write(3)}

/* ---------- further down ---------- */
function scrolling(wide){
  const steps=document.querySelector('.steps'),shots=[...steps.querySelectorAll('.shot')],on={filter:'brightness(0)'},lit={filter:'brightness(1)',duration:.25,ease:'steps(3)'};
  if(wide){
    // the thing you put off, on its way: crumpled, started, agreed. Then it tries to slide off the end
    const l=gsap.timeline({defaults:{ease:'power1.inOut'},scrollTrigger:{trigger:'.track',start:'top 82%',end:'top 22%',scrub:.6}}),q=s=>'.slip '+s,go=(n,t)=>l.to('.slip',{left:n*25+12.5+'%',duration:1},t);
    l.set(q('.ball'),{visibility:'visible'},0).set(q('.flat'),{visibility:'hidden'},0).fromTo('.slip',{left:'-6%',rotation:-260},{left:'12.5%',rotation:0,duration:.8,immediateRender:true},0).fromTo('.track .line',{scaleX:0},{scaleX:1,duration:4.6,ease:'none'},0)
      .fromTo(shots[0],on,lit,.7);
    go(1,1.1);l.set(q('.ball'),{visibility:'hidden'},1.6).set(q('.flat'),{visibility:'visible'},1.6).fromTo(shots[1],on,lit,1.9).fromTo(q('.wrote'),{attr:{'stroke-dashoffset':1}},{attr:{'stroke-dashoffset':0},duration:.5},1.9);
    go(2,2.5);l.fromTo(shots[2],on,lit,3.3).fromTo(q('.ok'),{scale:0,transformOrigin:'66px 54px'},{scale:1,duration:.3,ease:'back.out(2.5)'},3.5);
    l.to('.slip',{left:'98%',rotation:16,transformOrigin:'50% 100%',duration:1,ease:'power1.in'},3.9).fromTo(shots[3],on,lit,4.7).to('.slip',{left:'87.5%',rotation:0,duration:.6,ease:'back.out(1.6)'},4.9)}
  else shots.forEach(s=>gsap.fromTo(s,on,{...lit,scrollTrigger:{trigger:s,start:'top 80%'}}));

  gsap.timeline({scrollTrigger:{trigger:'.pad',start:'top 68%',end:'top 12%',scrub:.6}})
    .fromTo('.page li span',{backgroundSize:'0% 5px'},{backgroundSize:'100% 5px',duration:.6,stagger:.8,ease:'none'}).to('.page.now',{rotation:3,y:-6,transformOrigin:'0% 0%',duration:.4},'+=.3')
    .to('.page.now',{rotation:26,x:70,y:330,opacity:0,duration:1.4,ease:'power1.in'}).to({},{duration:.5});

  gsap.from('.peek .robot',{yPercent:62,duration:.9,ease:'back.out(1.5)',scrollTrigger:{trigger:'.peek',start:'top 88%',toggleActions:'play none none reverse'}});
  const eye=document.querySelector('.peek .eyes'),x=gsap.quickTo(eye,'x',{duration:.4}),y=gsap.quickTo(eye,'y',{duration:.4});
  const follow=e=>{const r=eye.parentElement.getBoundingClientRect();if(r.top>innerHeight)return;x(Math.max(-1,Math.min(1,(e.clientX-r.left-r.width/2)/400))*26);y(Math.max(-1,Math.min(1,(e.clientY-r.top-r.height/2)/300))*18)};
  addEventListener('pointermove',follow,{passive:true});
  return()=>removeEventListener('pointermove',follow)}

if(window.gsap&&window.ScrollTrigger){
  gsap.registerPlugin(ScrollTrigger);
  if(!matchMedia('(prefers-reduced-motion:reduce)').matches)show();
  gsap.matchMedia().add({wide:'(min-width:921px)',moving:'(prefers-reduced-motion:no-preference)'},c=>c.conditions.moving?scrolling(c.conditions.wide):undefined)}
