(()=>{
const section=document.getElementById('comunicacao-lista');if(!section)return;
const el=id=>document.getElementById(id),escape=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let payload={empresas:[]};
const date=s=>s?new Intl.DateTimeFormat('pt-BR',{timeZone:'America/Sao_Paulo',dateStyle:'short',timeStyle:'short'}).format(new Date(s)).replace(',',' -'):'Não disponível';
function render(){const filter=el('comunicacao-filtro').value,q=el('comunicacao-pesquisa').value.trim().toLocaleLowerCase('pt-BR');
const rows=payload.empresas.filter(c=>(filter==='todas'||c.com_comunicacao===(filter==='com'))&&(!q||(c.nome+' '+c.id).toLocaleLowerCase('pt-BR').includes(q)));
el('comunicacao-lista-status').textContent=rows.length+' '+(rows.length===1?'empresa exibida':'empresas exibidas')+' · referência '+(payload.referencia?.split('-').reverse().join('/')||'não disponível');
el('comunicacao-empresas').innerHTML=rows.map(c=>`<tr><td>${escape(c.nome)}<br><small>${escape(c.id)}</small></td><td>${c.com_comunicacao?'Com comunicação observada':'Sem comunicação observada'}</td><td>${escape(date(c.ultima_marcacao))}</td><td>${escape(date(c.ultima_coleta))}${c.coleta_do_dia?'':'<br><strong style="color:#b42318">Coleta pendente ou desatualizada</strong>'}</td><td><button type="button" data-empresa="${escape(c.id)}">Analisar</button></td></tr>`).join('')||'<tr><td colspan="5">Nenhuma empresa corresponde ao filtro.</td></tr>';
}
el('comunicacao-filtro').addEventListener('change',render);el('comunicacao-pesquisa').addEventListener('input',render);
section.addEventListener('click',e=>{const id=e.target.closest('[data-empresa]')?.dataset.empresa;if(!id)return;const selector=el('client-domain');if(!Array.from(selector.options).some(o=>o.value===id)){el('comunicacao-lista-status').textContent='Dados desta empresa ainda em consolidação; aguarde o término da atualização e reabra o painel.';return;}selector.value=id;selector.dispatchEvent(new Event('change'));el('consulta-ponto').scrollIntoView({behavior:'smooth',block:'start'});});
function missing(){el('comunicacao-filtro').value='sem';el('comunicacao-pesquisa').value='';render();section.scrollIntoView({behavior:'smooth',block:'start'});}
const red=el('comunicacao-vermelho')?.parentElement;
if(red){red.setAttribute('role','button');red.tabIndex=0;red.style.cursor='pointer';red.setAttribute('aria-label','Ver empresas sem comunicação observada hoje');red.addEventListener('click',missing);red.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();missing();}});}
const donut=el('comunicacao-donut');donut.style.cursor='pointer';
donut.addEventListener('click',e=>{const box=donut.getBoundingClientRect(),x=e.clientX-box.left-box.width/2,y=e.clientY-box.top-box.height/2,r=Math.hypot(x,y),angle=(Math.atan2(y,x)*180/Math.PI+450)%360;const total=Number(el('comunicacao-total').textContent)||0,yes=Number(el('comunicacao-verde').textContent)||0;if(total&&r>=box.width*.34&&r<=box.width/2&&angle>=yes/total*360)missing();});
async function refresh(){const cfg=window.BAFINI_TEC_LOCAL;if(!cfg){el('comunicacao-lista-status').textContent='Abra o painel pelo serviço local (03) para consultar as empresas.';return;}
try{const r=await fetch(cfg.url+'/api/comunicacao/empresas',{cache:'no-store',headers:{'X-Job-Key':cfg.key}});if(!r.ok)throw Error();payload=await r.json();render();}catch{el('comunicacao-lista-status').textContent='Não foi possível atualizar a lista; confira o serviço local.';}setTimeout(refresh,15000);}
if(window.COMUNICACAO_DEMO){payload=window.COMUNICACAO_DEMO;render();}else{refresh();}
})();
