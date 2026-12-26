const src = process.argv[2]!, port = 9379;
const chrome = Bun.spawn(["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome","--headless=new",`--remote-debugging-port=${port}`,"--user-data-dir=/tmp/chr-touch","--use-angle=metal","about:blank"],{stderr:"ignore",stdout:"ignore"});
try {
 let tabs:any; for(let i=0;i<50&&!tabs;i++){await Bun.sleep(200);tabs=await fetch(`http://127.0.0.1:${port}/json`).then(r=>r.json()).catch(()=>null);}
 const ws=new WebSocket(tabs.find((t:any)=>t.type==="page").webSocketDebuggerUrl);await new Promise(r=>ws.onopen=r as any);
 let id=0,n=0;const wait=new Map<number,any>();
 ws.onmessage=e=>{const m=JSON.parse(String(e.data));if(m.id)wait.get(m.id)?.(m.result??m.error);else if(/exceptionThrown|consoleAPICalled/.test(m.method))console.log("page:",JSON.stringify(m.params).slice(0,400));};
 const cdp=(method:string,params={})=>new Promise<any>(r=>{wait.set(++id,r);ws.send(JSON.stringify({id,method,params}));});
 const js=async(e:string)=>{const r=await cdp("Runtime.evaluate",{expression:e,returnByValue:true});if(r.exceptionDetails)console.log("ERR",JSON.stringify(r.exceptionDetails).slice(0,300));return r.result?.value;};
 await cdp("Emulation.setDeviceMetricsOverride",{width:1180,height:820,deviceScaleFactor:2,mobile:true});await cdp("Emulation.setTouchEmulationEnabled",{enabled:true,maxTouchPoints:5});
 await cdp("Runtime.enable");await cdp("Page.enable");await cdp("Page.navigate",{url:src});
 const mid=async(s:string)=>js(`(()=>{const r=document.querySelector("${s}").getBoundingClientRect();return{x:r.x+r.width/2,y:r.y+r.height/2}})()`);
 const T=(type:string,pts:any[])=>cdp("Input.dispatchTouchEvent",{type,touchPoints:pts});
 const tap=async(s:string)=>{const p=await mid(s);await T("touchStart",[{...p,id:9}]);await Bun.sleep(80);await T("touchEnd",[]);};
 const st=async(l:string)=>{console.log(l,await js(`JSON.stringify({mode:game.mode,p:game.pos.toArray().map(x=>+x.toFixed(1)),yaw:+game.yaw.toFixed(2),cam:+game.camYaw.toFixed(2),sp:+game.speed.toFixed(1),man:game.man.toArray().map(x=>+x.toFixed(1)),walk:+game.walk.toFixed(1),btn:[...document.querySelectorAll("#pad button")].filter(b=>!b.hidden).map(b=>b.textContent)})`));const s=await cdp("Page.captureScreenshot",{format:"jpeg",quality:70});await Bun.write(`/tmp/touch-${n++}.jpg`,Buffer.from(s.data,"base64"));};
 for(let i=0;i<160&&!(await js(`document.getElementById("go")?.matches(":enabled")`));i++)await Bun.sleep(250);
 await Bun.sleep(400);await st("0 menu");await tap("#go");await Bun.sleep(400);await st("1 start");
 await tap("#b-main");await Bun.sleep(1200);await st("2 took off");
 const c=await mid("#stick"),b=await mid("#b-main");
 await T("touchStart",[{...c,id:1}]);await T("touchMove",[{x:c.x-60,y:c.y,id:1}]);await Bun.sleep(700);await T("touchStart",[{x:c.x-60,y:c.y,id:1},{...b,id:2}]);await Bun.sleep(900);await st("3 left + faster");
 await T("touchEnd",[{x:c.x-60,y:c.y,id:1}]);await T("touchEnd",[]);await Bun.sleep(300);console.log("released",await js("game.turn.toFixed(2)"));
 await T("touchStart",[{x:600,y:300,id:3}]);for(let i=1;i<8;i++){await T("touchMove",[{x:600+i*20,y:300,id:3}]);await Bun.sleep(30);}await st("4 look");await T("touchEnd",[]);
 await js(`game.mode="fly";game.pos.set(-20,4,12);game.yaw=game.camYaw=1.6;game.speed=10;game.pitch=0;game.turn=0;1`);await Bun.sleep(200);
 const l=await mid("#b-slow");await T("touchStart",[{...l,id:4}]);await Bun.sleep(4000);await T("touchEnd",[]);await st("5 landed");
 await tap("#b-e");await Bun.sleep(1500);await st("6 off");
 const c2=await mid("#stick");await T("touchStart",[{...c2,id:1}]);await T("touchMove",[{x:c2.x,y:c2.y-70,id:1}]);await Bun.sleep(1200);await st("7 run");await T("touchMove",[{x:c2.x,y:c2.y-30,id:1}]);await Bun.sleep(900);await st("8 walk");await T("touchEnd",[]);
 await js(`game.man.copy(game.pos);game.man.x+=1.5;game.man.y=0;1`);await Bun.sleep(200);await tap("#b-e");await Bun.sleep(1500);await st("9 back on");await tap("#again");await Bun.sleep(300);await st("10 again");
 const a=await js("game.frames");await Bun.sleep(2000);console.log("fps",((await js("game.frames"))-a)/2);
} finally {chrome.kill();}
