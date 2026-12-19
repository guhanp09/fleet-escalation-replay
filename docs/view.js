'use strict';
const byId = id => document.getElementById(id);
const put = (id, text) => { byId(id).textContent = text; };
const nf = n => n.toLocaleString('en-US');
const policies = [['0','Immediate'],['10','10 min'],['15','15 min'],['20','20 min'],['20g','20 min + bursts'],['30g','30 min + bursts'],['60g','60 min + bursts']];
let selected = '20g', data;
const load = async url => {
  const response = await fetch(url);
  if (!response.ok) throw new Error(url);
  return response.json();
};
function render(){
  const report = data[byId('period').value];
  const s = report.policies[selected], n = report.policies['0'].reviews;
  const late = s.long - s.onTime, diff = (100*(1-s.reviews/n)).toFixed(1);
  for (const button of byId('rules').children) button.setAttribute('aria-pressed',String(button.value===selected));
  const flag = byId('attention');
  flag.className = late ? 'warn' : '';
  let label = late ? 'Misses target' : selected==='20g' ? 'Proposed pilot' : 'Meets timing target';
  const result = late ? nf(late)+' prolonged absences flagged late.' : 'All prolonged absences flagged by minute 20.';
  const change = selected==='0'?'One review per removal.':diff+'% fewer reviews than immediate escalation.';
  put('attention',label+' · '+change+' '+result);
  put('count',nf(s.reviews)+' of '+nf(n));
  put('coverage',nf(s.onTime)+' of '+nf(s.long));
  byId('stack').children[0].style.width=100*(s.reviews-s.groups)/n+'%';
  byId('stack').children[1].style.width=100*s.groups/n+'%';
  byId('deadline').children[0].style.width=100*s.onTime/s.long+'%';
  put('individual',nf(s.reviews-s.groups)+' individual');
  put('burst',nf(s.groups)+' shared reviews covering '+nf(s.overrides)+' removals');
  put('late',nf(s.fastLong)+' flagged within five minutes. '+nf(late)+' late.');
  const max = Math.max(...report.days.map(d=>d.policies['0'].reviews));
  const peak = report.days.find(d=>d.policies['0'].reviews===max);
  const chart=byId('plot'), grid=byId('days');
  chart.replaceChildren();grid.replaceChildren();
  for (const d of report.days){
    const base=d.policies['0'].reviews, item=d.policies[selected];
    const box=document.createElement('div');box.className='pair';
    for(const count of [base,item.reviews]){
      const bar=document.createElement('span');bar.style.height=(count/max*100)+'%';box.append(bar);
    }
    const day=document.createElement('small');day.textContent=d.day;box.append(day);
    box.title='Day '+d.day+' · '+base+' immediate, '+item.reviews+' selected';chart.append(box);
    const row=document.createElement('tr');
    for (const val of [d.day,base,item.reviews,item.onTime+' / '+item.long]){
      const cell=document.createElement('td');cell.textContent=val;row.append(cell);
    }
    grid.append(row);
  }
  put('peak','Peak removal volume on day '+peak.day+' · '+nf(max)+' removals led to '+nf(peak.policies[selected].reviews)+' modelled review openings.');
  const detail=selected.includes('g')?' A burst starts when 10 machines on the same platform leave within five minutes and remain absent. They share a review.':'';
  put('method','A prolonged absence lasts over six hours. The last six hours of this period exclude '+report.excluded+' removals from scoring.'+detail+' Each result counts opening a review, regardless of the time needed to resolve it.');
}
async function start(){
  data=await load('replay.json');
  for(const [value,label] of policies){
    const btn=document.createElement('button');btn.value=value;btn.textContent=label;
    btn.addEventListener('click',()=>{selected=value;render();});byId('rules').append(btn);
  }
  byId('period').addEventListener('change',render);render();
}
async function showAgent(){
  const {routes}=await load('agent.json'), select=byId('prompt');
  for (const [index,row] of routes.entries()) select.add(new Option(row.question,String(index)));
  function draw(){
    const row=routes[select.selectedIndex], verified=row.state==='verified';
    put('tool',verified?'Verified tool · '+row.calls[0].name.replaceAll('_',' '):'Manual review');
    put('answer',row.line);
    put('source',verified?'Scorecard field · '+row.source:'No action taken.');
  }
  select.addEventListener('change',draw);select.selectedIndex=1;draw();
}
start().catch(()=>put('attention','The replay did not load. Open the scorecard below or serve this page over HTTP.'));
showAgent().catch(()=>put('answer','Recorded responses are unavailable. Check the source scorecard.'));
