(()=>{const get=id=>document.getElementById(id);if(!get('comunicacao-donut'))return;
function draw(p){const total=Math.max(0,Math.trunc(Number(p.total)||0)),yes=Math.min(total,Math.max(0,Math.trunc(Number(p.com_comunicacao)||0))),no=total-yes;
 get('comunicacao-total').textContent=total;get('comunicacao-total').nextElementSibling.textContent=total===1?'empresa ativa':'empresas ativas';get('comunicacao-verde').textContent=yes;get('comunicacao-vermelho').textContent=no;
 get('comunicacao-donut').style.background=total?`conic-gradient(#16844b 0 ${yes/total*100}%,#c83838 ${yes/total*100}% 100%)`:'#e2e8f0';
 get('comunicacao-donut').setAttribute('aria-label',`${yes} de ${total} empresas ativas com comunicação no dia; ${no} sem comunicação observada.`);
 const stamp=p.ultima_atualizacao?new Date(p.ultima_atualizacao):null;
 get('comunicacao-atualizacao').textContent='Última atualização: '+(stamp&&!Number.isNaN(stamp.getTime())?new Intl.DateTimeFormat('pt-BR',{timeZone:'America/Sao_Paulo',dateStyle:'short',timeStyle:'short'}).format(stamp).replace(',',' -')+' (Brasília)':'ainda não realizada');
}
if(window.COMUNICACAO_INICIAL)draw(window.COMUNICACAO_INICIAL);
if(window.COMUNICACAO_DEMO)return;
const base=window.BAFINI_TEC_LOCAL?.url||(location.protocol.startsWith('http')?location.origin:null);
async function update(){try{if(base){const r=await fetch(base+'/api/comunicacao',{cache:'no-store'});if(r.ok)draw(await r.json())}}catch{}setTimeout(update,15000)}update();
})();
