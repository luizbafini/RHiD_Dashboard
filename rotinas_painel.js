(()=>{
 const qtd=(n,s,p)=>n+' '+(n===1?s:p);
 const byId=id=>document.getElementById(id),cfg=()=>window.BAFINI_TEC_LOCAL||{url:'http://127.0.0.1:8770',key:''};
 const box=byId('rotinas-manuais');let status=byId('execucao-status');
 if(!status){status=document.createElement('p');status.id='execucao-status';status.className='sub';status.setAttribute('role','status');status.setAttribute('aria-live','polite');box.append(status)}
 let tempo=byId('tempo-execucao');if(!tempo){tempo=document.createElement('p');tempo.id='tempo-execucao';tempo.className='sub';box.append(tempo)}
 let timer=null,baseline=null,initialized=false,observed=null,current=null;
 let initialButton=document.createElement('button');initialButton.id='retomar-carga-inicial';initialButton.type='button';initialButton.textContent='Retomar carga inicial';initialButton.hidden=true;box.append(initialButton);
 let initialInfo=document.createElement('p');initialInfo.id='carga-inicial-status';initialInfo.className='sub';box.append(initialInfo);
 initialButton.addEventListener('click',()=>run('inicial'));
 function network(s){const e=byId('grafico-rede-status');if(!e||!s)return;e.textContent=s.ativo?'Gráfico em rede ativo: '+(s.urls||[]).join(' · '):(s.erro||'Gráfico em rede desativado. Marque a opção e salve para abrir a porta 8771.');}
 const clock=s=>s?new Intl.DateTimeFormat('pt-BR',{timeZone:'America/Sao_Paulo',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).format(new Date(s)):'horário não informado';
 const duracao=v=>{v=Math.floor(Number(v)||0);return (v>=3600?Math.floor(v/3600)+' h ':'')+(v>=60?Math.floor(v%3600/60)+' min ':'')+(v%60)+' s'};
 async function api(path,body){const c=cfg();const r=await fetch(c.url+path,{method:body?'POST':'GET',headers:{'Content-Type':'application/json','X-Job-Key':c.key},...(body?{body:JSON.stringify(body)}:{})});return {r,s:await r.json()};}
 function conflict(s,mode){current={...s,requestedMode:mode};byId('atualizacao-em-andamento').textContent='Atualização em andamento iniciada às '+clock(s.started)+(s.origem==='agendada'?' (agendada).':'.')+' Deseja aguardar o término da atualização, ou cancelar a atualização em andamento e iniciar uma nova atualização?';const d=byId('confirmar-atualizacao');if(!d.open)d.showModal();}
 async function poll(){clearTimeout(timer);try{const {r,s}=await api('/api/status');if(!r.ok)throw Error();
   network(s.grafico_rede_estado);
   const initial=s.carga_inicial;initialButton.hidden=!initial||initial.concluida;initialButton.disabled=s.running;initialInfo.textContent=initial&&!initial.concluida?'Carga inicial pendente: '+qtd((initial.pendentes||[]).length,'empresa pendente','empresas pendentes')+'. Clientes já confirmados serão preservados.':'';
   const last=s.ultima_execucao;tempo.textContent=(last?'Última execução de dados: '+duracao(last.duracao_segundos)+' · '+last.done+'/'+last.total+' empresas · '+last.resultado:'Última duração: ainda não disponível; será medida na próxima execução.')+(s.running?' · Em andamento há '+duracao(s.decorrido_segundos)+'. O tempo pode variar.':'');
   byId('atualizar-dados').disabled=false;byId('refazer-analise').disabled=s.running;
   if(!initialized){baseline=s.run_id;initialized=true}if(s.running)observed=s.run_id;
   status.textContent=(s.running?'Em execução desde '+clock(s.started)+' · ':'')+(s.mode||'')+' · '+s.done+'/'+s.total+' · '+s.message;
   if(s.errors?.length)status.textContent+=' · '+s.errors.map(e=>e.dominio+': '+e.motivo).join(' | ');
   if(s.backup_erro)status.textContent+=' · '+s.backup_erro;
   if(s.agenda_erro)status.textContent+=' · '+s.agenda_erro;
   byId('credencial-status').textContent=s.acesso_protegido?'Acesso RHiD salvo e protegido. Para trocar, feche o serviço e execute o configurador de acesso (04).':'Para não digitar o acesso a cada abertura: feche o serviço e execute 04 - Configurar Acesso RHiD.cmd uma vez.';
   if(!s.running&&s.finished&&((observed&&observed===s.run_id)||s.run_id!==baseline)){location.reload();return}
   timer=setTimeout(poll,s.running?2000:10000);
 }catch{byId('atualizar-dados').disabled=false;byId('refazer-analise').disabled=false;status.textContent='Serviço local indisponível. Abra 03 - Iniciar Dashboard.cmd e reabra o painel.';timer=setTimeout(poll,10000)}}
 async function run(mode){if(!cfg().key){status.textContent='Abra 03 - Iniciar Dashboard.cmd para executar a coleta.';return}
   try{const {r,s}=await api('/api/run',{mode});if(r.status===409){conflict(s.current,mode);return}if(!r.ok)throw Error();observed=s.current.run_id;poll()}catch{status.textContent='Não foi possível iniciar a atualização; confira o serviço local.'}}
 byId('atualizar-dados').addEventListener('click',()=>run('dados'));
 byId('refazer-analise').addEventListener('click',()=>run('cadastro'));
 byId('continuar-atualizacao').addEventListener('click',()=>{byId('confirmar-atualizacao').close();poll()});
 byId('nova-atualizacao').addEventListener('click',async()=>{if(!current)return;const requested=current;
   try{const {r,s}=await api('/api/restart',{run_id:requested.run_id,mode:requested.requestedMode});if(r.status===409){conflict(s.current,requested.requestedMode);return}if(!r.ok)throw Error();byId('confirmar-atualizacao').close();status.textContent=s.message;poll()}catch{status.textContent='Não foi possível solicitar o reinício; a execução atual foi mantida.'}});
 let draft=[];
 const escape=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 function renderAgenda(){byId('agenda-lista').innerHTML=draft.map((p,i)=>`<div class="regra-agenda" data-id="${escape(p.id)}"><div class="campos-agenda">
 <label>Nome<input data-campo="nome" value="${escape(p.nome)}" maxlength="80"></label>
 <label class="checkbox-agenda"><input data-campo="ativo" type="checkbox" ${p.ativo?'checked':''}> Ativo</label>
 <label>Frequência<select data-campo="tipo">${[['diario','Diariamente'],['semanal','Dias da semana'],['unico','Uma vez']].map(([v,t])=>`<option value="${v}" ${p.tipo===v?'selected':''}>${t}</option>`).join('')}</select></label>
 <label>Data<input data-campo="data" type="date" value="${escape(p.data||'')}" ${p.tipo!=='unico'?'disabled':''}></label>
 <label>Horário (Brasília)<input data-campo="hora" type="time" value="${escape(p.hora)}"></label>
 <button data-excluir="${escape(p.id)}" type="button">Excluir</button></div>
 ${p.tipo==='semanal'?'<div class="dias-agenda">'+['Seg','Ter','Qua','Qui','Sex','Sáb','Dom'].map((d,n)=>`<label class="checkbox-agenda"><input data-dia="${n}" type="checkbox" ${(p.dias||[]).includes(n)?'checked':''}>${d}</label>`).join('')+'</div>':''}</div>`).join('')||'<p class="sub">Nenhum agendamento cadastrado. Clique em Adicionar agendamento.</p>';}
 byId('agenda-lista').addEventListener('input',e=>{const row=e.target.closest('.regra-agenda');if(!row)return;const p=draft.find(x=>x.id===row.dataset.id);const key=e.target.dataset.campo;if(key)p[key]=key==='ativo'?e.target.checked:e.target.value;byId('agenda-status').textContent='Alterações ainda não salvas.'});
 byId('agenda-lista').addEventListener('change',e=>{const row=e.target.closest('.regra-agenda');if(!row)return;const p=draft.find(x=>x.id===row.dataset.id);const key=e.target.dataset.campo;if(key)p[key]=key==='ativo'?e.target.checked:e.target.value;if(e.target.dataset.dia!==undefined){const n=Number(e.target.dataset.dia);p.dias=e.target.checked?[...new Set([...(p.dias||[]),n])]:(p.dias||[]).filter(x=>x!==n)}if(key==='tipo')renderAgenda();byId('agenda-status').textContent='Alterações ainda não salvas.'});
 byId('agenda-lista').addEventListener('click',e=>{const id=e.target.dataset.excluir;if(id){draft=draft.filter(p=>p.id!==id);renderAgenda();byId('agenda-status').textContent='Alterações ainda não salvas.'}});
 byId('agenda-adicionar').addEventListener('click',()=>{draft.push({id:'agenda-'+Date.now()+'-'+Math.random().toString(16).slice(2),nome:'Atualização '+(draft.length+1),ativo:true,tipo:'diario',data:'',hora:'07:00',dias:[0,1,2,3,4]});renderAgenda();byId('agenda-status').textContent='Alterações ainda não salvas.'});
 async function loadAgenda(){byId('agenda-status').textContent='Carregando configurações…';try{const {r,s}=await api('/api/agenda');if(!r.ok)throw Error();draft=s.agendamentos||[];byId('navegador-sem-janela').checked=s.navegador_sem_janela!==false;byId('grafico-rede').checked=s.grafico_rede===true;renderAgenda();byId('agenda-status').textContent=qtd(draft.length,'agendamento','agendamentos')+', '+qtd(draft.filter(p=>p.ativo).length,'ativo','ativos')+'.'}catch{byId('agenda-status').textContent='Abra o painel pelo serviço local para configurar.'}}
 byId('abrir-configuracoes').addEventListener('click',()=>{byId('configuracoes-painel').showModal();loadAgenda()});
 byId('config-fechar').addEventListener('click',()=>byId('configuracoes-painel').close());
 byId('agenda-salvar').addEventListener('click',async()=>{try{const {r,s}=await api('/api/agenda',{agendamentos:draft,navegador_sem_janela:byId('navegador-sem-janela').checked,grafico_rede:byId('grafico-rede').checked});if(!r.ok)throw Error(s.message||'Revise os dados e os dias da semana.');draft=s.agendamentos;network(s.grafico_rede_estado);renderAgenda();byId('agenda-status').textContent=qtd(draft.length,'agendamento salvo','agendamentos salvos')+', '+qtd(draft.filter(p=>p.ativo).length,'ativo','ativos')+'.'}catch(e){byId('agenda-status').textContent=e.message||'Não foi possível salvar.'}});
 if(cfg().key){poll()}else status.textContent='Abra o painel pelo serviço local para executar e agendar as coletas.';
})();
