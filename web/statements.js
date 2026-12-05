function model(rows,periods) {
 const families=[
 {type:"PL",required:["revenue","profit"],optional:["component","subtotal","detail"]},
 {type:"BS",required:["assets","liabilities","equity"],optional:["mezzanine","detail"]},
 {type:"CF",required:["opening","operating","investing","financing","closing"],optional:["other","detail"]}
 ];
 const f=families.find(f=>f.required.some(r=>rows.some(x=>x.role===r)));
 if(!f)throw Error("財務諸表の役割が不明です");
 if(rows.some(r=>![...f.required,...f.optional].includes(r.role)))throw Error("役割が不明、または財務諸表の役割が混在しています");
 for(const role of f.required)if(rows.filter(r=>r.role===role).length!==1)throw Error("必須項目の欠損・重複: "+role);
 if(periods.length!==2||!periods.every(p=>/^\d{4}-\d{2}-\d{2}(?:[〜～~](?:\d{4}-)?\d{2}-\d{2})?$/.test(p)))throw Error("比較期間が不明です");
 const bs=f.type==="BS";
 if(periods.some(p=>bs?p.length!==10:p.length===10))throw Error("比較期間の形式が一致しません");
 const parsed=rows.filter(r=>!["detail","subtotal"].includes(r.role)).map(r=>{
  const values=r.values.map(v=>{
   if(!/^[+-]?(?:\d+|\d{1,3}(?:,\d{3})+)$/.test(v))return null;
   const n=Number(v.replaceAll(",",""));return Number.isSafeInteger(n)?n:null;
  });
  if(values[0]===null||(bs&&values[1]===null))throw Error("必須数値の欠損: "+r.label);
  return {...r,values};
 });
 const one=role=>parsed.find(r=>r.role===role);
 const select=roles=>parsed.filter(r=>roles.includes(r.role));
 const sum=xs=>xs.reduce((a,b)=>a+b,0);
 if(bs){
  const assets=one("assets"),parts=[one("liabilities"),...select(["mezzanine"]),one("equity")];
  const difference=[0,1].map(i=>assets.values[i]-sum(parts.map(r=>r.values[i])));
  if(difference.some(n=>n!==0))parts.push({label:"Difference",role:"difference",values:difference});
  return {type:"BS",title:"Exhibit 2: Balance sheet",periods,assets,parts,difference};
 }
 const start=one(f.type==="PL"?"revenue":"opening"),end=one(f.type==="PL"?"profit":"closing");
 const parts=f.type==="PL"?select(["component"]):[one("operating"),one("investing"),one("financing"),...select(["other"])];
 const difference=end.values[0]-start.values[0]-sum(parts.map(r=>r.values[0]));
 if(difference!==0)parts.push({role:"difference",label:"Difference",values:[difference]});
 return {type:f.type,title:f.type==="PL"?"Exhibit 1: "+end.label:"Exhibit 3: Cash flow",periods,start,end,parts,difference};
}

function figure(table,element) {
 const rows=table.rows.map((cells,i)=>{
  const raw=cells[0].text, match=raw.match(/<!--\s*fin:role=([a-z]+)\s*-->\s*$/);
  return {role:match?.[1],label:element.tBodies[0].rows[i].cells[0].textContent.trim(),values:cells.slice(1).map(c=>c.text.trim())};
 });
 if(!rows.some(r=>r.role))return null;
 if(table.header.length!==3||rows.some(r=>r.values.length!==2))throw Error("当期・比較期の2列が必要です");
 return model(rows,table.header.slice(1).map(c=>c.text.trim()));
}

function draw(m,unit,target){
 const css=getComputedStyle(document.documentElement),c=n=>css.getPropertyValue("--k-color-"+n).trim();
 const esc=s=>String(s).replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;");
 const format=n=>n.toLocaleString("en-US");
 const layout={paper_bgcolor:c("surface"),plot_bgcolor:c("surface"),font:{color:c("foreground"),family:css.getPropertyValue("--k-font-family-sans").trim()},margin:{l:30,r:15,t:25,b:90},height:340,showlegend:false,yaxis:{title:{text:esc(unit)},zeroline:true,zerolinecolor:c("muted-foreground"),gridcolor:c("border"),automargin:true},xaxis:{type:"category",automargin:true,tickangle:-25}};
 let data;
 if(m.type==="BS"){
  const xs=["0","1","2","3"];
  layout.barmode="relative";layout.showlegend=true;layout.legend={orientation:"h"};
  layout.xaxis={...layout.xaxis,categoryorder:"array",categoryarray:xs,tickmode:"array",tickvals:xs,ticktext:[esc(m.periods[1])+"<br>資産",esc(m.periods[1])+"<br>負債・資本",esc(m.periods[0])+"<br>資産",esc(m.periods[0])+"<br>負債・資本"],tickangle:0};
  const colors={assets:"primary",liabilities:"accent",equity:"success",mezzanine:"warning",difference:"muted-foreground"};
  const bar=(r,x)=>({type:"bar",name:esc(r.label),x,y:[r.values[1],r.values[0]],marker:{color:c(colors[r.role]),line:{color:c("foreground"),width:0.5}},text:[format(r.values[1]),format(r.values[0])],textposition:"auto",hovertemplate:"%{y:,.0f}<extra>%{fullData.name}</extra>"});
  data=[bar(m.assets,["0","2"]),...m.parts.map(r=>bar(r,["1","3"]))];
 }else{
  const rows=[m.start,...m.parts,m.end],x=rows.map((_,i)=>String(i));
  layout.xaxis={...layout.xaxis,tickmode:"array",tickvals:x,ticktext:rows.map(r=>esc(r.label))};
  data=[{type:"waterfall",x,y:rows.map((r,i)=>i===rows.length-1?0:r.values[0]),measure:rows.map((r,i)=>i===0?"absolute":i===rows.length-1?"total":"relative"),text:rows.map(r=>format(r.values[0])),customdata:rows.map(r=>esc(r.label)),textposition:"outside",cliponaxis:false,hovertemplate:"%{customdata}: %{text}<extra></extra>",increasing:{marker:{color:c("success")}},decreasing:{marker:{color:c("danger")}},totals:{marker:{color:c("primary")}},connector:{line:{color:c("muted-foreground")}}}];
 }
 return Plotly.newPlot(target,data,layout,{responsive:true,displaylogo:false,displayModeBar:false});
}

function mount(){
 const root=document.querySelector("#statement-output"),status=document.querySelector("#statement-status"),input=document.querySelector("#statement-input");
 let pending,observer;
 const plotly=()=>pending??=new Promise((resolve,reject)=>{const script=document.createElement("script");script.src="./vendor/plotly-finance.min.js";script.onload=resolve;script.onerror=()=>reject(Error("Plotly.jsを読み込めません"));document.head.append(script);});
 const safe={RETURN_DOM_FRAGMENT:true,ALLOWED_TAGS:["h1","h2","h3","h4","h5","h6","p","a","em","strong","del","blockquote","ul","ol","li","pre","code","hr","br","table","thead","tbody","tr","th","td"],ALLOWED_ATTR:["href","title","align","start"],ALLOW_DATA_ATTR:false};
 function render(markdown){
  observer?.disconnect();root.querySelectorAll(".js-plotly-plot").forEach(n=>globalThis.Plotly?.purge(n));root.replaceChildren();
  if(!globalThis.marked||!globalThis.DOMPurify){status.textContent="Markdownビューの依存ファイルを読み込めません";return}
  let count=0,errors=0,unit="";
  const jobs=new Map();
  const show=async el=>{observer?.unobserve(el);const job=jobs.get(el);jobs.delete(el);if(!job||!el.isConnected)return;try{await plotly();if(el.isConnected)await draw(job.m,job.unit,el);}catch(e){if(el.isConnected)el.textContent="描画できません: "+e.message;}};
  observer=typeof IntersectionObserver==="function"?new IntersectionObserver(entries=>entries.forEach(e=>{if(e.isIntersecting)void show(e.target)}),{rootMargin:"250px"}):null;
  const source=markdown.replace(/^---\r?\n[\s\S]*?\r?\n---\r?\n/,"");
  for(const token of marked.lexer(source,{gfm:true})){
   const fragment=DOMPurify.sanitize(marked.parser([token]),safe);
   const text=fragment.textContent?.trim()??"";
   if(token.type==="paragraph"&&text.split("｜").length>=5)unit=text.split("｜").at(-1);
   const table=token.type==="table"?fragment.querySelector("table"):null;
   const section=document.createElement("div");section.className="statement-block";section.append(fragment);root.append(section);
   if(!table)continue;
   try{
    const m=figure(token,table);
    if(!m)continue;
    if(!unit)throw Error("単位・会計範囲を含む対象情報がありません");
    const heading=document.createElement("h3");heading.textContent=m.title;
    const period=document.createElement("p");period.textContent=(m.type==="BS"?m.periods[1]+" / "+m.periods[0]:m.periods[0])+"｜"+unit;
    const chart=document.createElement("div");chart.className="statement-chart";chart.setAttribute("aria-label",m.title);
    section.append(heading,period,chart);jobs.set(chart,{m,unit});count++;
    if(observer)observer.observe(chart);else void show(chart);
   }catch(e){errors++;const msg=document.createElement("p");msg.textContent="図を生成できません: "+e.message;section.append(msg);}
  }
  status.textContent=count+"図"+(errors?"・"+errors+"件の入力不備":"");
 }
 document.querySelector("#statement-show").addEventListener("click",()=>{try{render(input.value)}catch(e){status.textContent=e.message}});
 document.querySelector("#statement-file").addEventListener("change",async e=>{try{const file=e.target.files[0];if(file){input.value=await file.text();render(input.value)}}catch(e){status.textContent=e.message}});
}

mount();
