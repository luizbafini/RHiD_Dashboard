"""Renderiza saídas de consulta a partir do PostgreSQL; arquivos não são a fonte mestre."""
from pathlib import Path
from datetime import datetime,date,timedelta,timezone
import csv,json,re
from apresentacao import normalizar,data_br
from pathlib import Path
import stat

def remover_relatorio_gerado(folder):
    folder=Path(folder).resolve();p=folder/'relatorio_todos_clientes.csv'
    if p.is_symlink() or p.resolve().parent!=folder:raise RuntimeError('Relatorio fora da pasta de entregas')
    if p.is_file():
        if getattr(p.stat(),'st_file_attributes',0)&stat.FILE_ATTRIBUTE_READONLY:p.chmod(stat.S_IWRITE)
        p.unlink()

ROOT=Path(__file__).resolve().parent;OUT=ROOT/'entregas'
def inventario(data):
    from html import escape as h
    clients=data['clientes'];verified=[c for c in clients if c['inventario']=='Conferido no site']
    kind=lambda c:'rep' if any(any(t in e['modelo'] for t in ('REP-C','REP-A','iDClass')) for e in c['equipamentos']) else 'coletor' if any('Coletor' in e['modelo'] for e in c['equipamentos']) else 'outros' if c['equipamentos'] else 'sem'
    cards=[('Empresas conferidas',len(verified)),('Com REP-C confirmado',sum(kind(c)=='rep' for c in verified)),('Com coletor REP-P',sum(kind(c)=='coletor' for c in verified)),('Somente modelo Outros',sum(kind(c)=='outros' for c in verified)),('Sem equipamento cadastrado',sum(kind(c)=='sem' for c in verified))]
    cards=[(({'Empresas conferidas':'Empresas conferidas','Com REP-C confirmado':'Com equipamentos REP-C confirmados','Com coletor REP-P':'Com coletores REP-P','Somente modelo Outros':'Somente modelos Outros','Sem equipamento cadastrado':'Sem equipamentos cadastrados'}.get(k,k)) if n!=1 else ('Empresa conferida' if k=='Empresas conferidas' else k),n) for k,n in cards]
    section='<section id="inventario-manual"><h2>Inventário de equipamentos físicos e canais de marcação</h2><p class="sub">Cadastros e histórico no PostgreSQL. A análise inicial não consulta AFD. Os indicadores de ponto têm atualização independente.</p><div class="metrics">'+''.join('<div class="metric"><span>'+h(k)+'</span><b>'+str(v)+'</b></div>' for k,v in cards)+'</div><div class="note">REP cadastrado e canal usado são informações diferentes. Clientes sem equipamento também podem registrar ponto por celular/web. iDCloud desativado não comprova equipamento fisicamente inoperante.</div>'
    section+='<details><summary>Ver classificação dos clientes</summary><div class="wrap"><table><thead><tr><th>Empresa</th><th>Inventário</th><th>REP físico</th><th>Modalidade</th><th>Conferência cadastral</th></tr></thead><tbody>'
    for c in clients:section+='<tr>'+''.join('<td>'+h(data_br(v) if v else 'Não verificado')+'</td>' for v in [c['dominio'],c['inventario'],c.get('rep_fisico'),c.get('modalidade'),c.get('conferido_em',c.get('data_conferencia_cadastro'))])+'</tr>'
    section+='</tbody></table></div></details><details><summary>Ver equipamentos, modelos e comunicação</summary><div class="wrap"><table><thead><tr><th>Empresa / unidade</th><th>Equipamento</th><th>Modelo</th><th>Serial</th><th>iDCloud</th><th>Última conexão</th><th>Última comunicação no cadastro</th></tr></thead><tbody>'
    for c in clients:
        for e in c['equipamentos']:section+='<tr>'+''.join('<td>'+h(data_br(v) if v else 'Não informado')+'</td>' for v in [c['dominio']+' / '+e.get('empresa','Sem vínculo informado'),e['nome'],e['modelo'],e.get('serial'),e.get('status'),e.get('ultima_conexao'),e.get('ultima_comunicacao_cadastro')])+'</tr>'
    return section+'</tbody></table></div></details></section>'

def gerar(data):
    data=normalizar(data)
    clients=data['clientes'];diagnosis=data.get('diagnostico_acesso')
    (OUT/'consulta_clientes.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    from banco_bafini_tec import resumo
    counts=resumo();(OUT/'validacao_indicadores.json').write_text(json.dumps({**counts,'referencia_do_dia':data['data_atual'],'dominios_com_coleta_do_dia':sum(c['referencia']==data['data_atual'] for c in clients),'integridade':'Transações e chaves estrangeiras PostgreSQL','fonte':'PostgreSQL','dominios_com_exportacao_nao_conciliada':[]},ensure_ascii=False,indent=2),encoding='utf-8')
    html_path=OUT/'dashboard_bafini_tec.html';template=ROOT/'dashboard_template.html'
    html=(template if template.exists() else html_path).read_text(encoding='utf-8')
    html=re.sub(r'<section id="inventario-manual">[\s\S]*?</section>','',html)
    html=html.replace('<!--FLUXOS-MANUAIS-FIM-->','<!--FLUXOS-MANUAIS-FIM-->'+inventario(data),1)
    from comunicacao_clientes import fragmento,resumo_comunicacao
    graph=resumo_comunicacao()
    widget=fragmento().replace('</h2>','</h2><p style="text-align:center"><a href="/comunicacao" target="_blank" rel="noopener">Abrir somente o gráfico em outra janela</a></p>',1)
    widget+='<p class="sub">Base: clientes com Status RHiD ativo. Verde: ao menos uma marcação de hoje disponível na coleta, inclusive celular/web. Vermelho: nenhuma comunicação observada por esse critério; não comprova sistema ou equipamento offline.</p>'
    widget+='<script>window.COMUNICACAO_INICIAL='+json.dumps(graph,ensure_ascii=False).replace('</','<\\/')+';</script><script>'+(ROOT/'grafico_comunicacao.js').read_text(encoding='utf-8')+'</script>'
    widget+=(ROOT/'lista_comunicacao.html').read_text(encoding='utf-8')+'<script>'+(ROOT/'lista_comunicacao.js').read_text(encoding='utf-8')+'</script>'
    html=html.replace('<!--FLUXOS-MANUAIS-FIM-->','<!--FLUXOS-MANUAIS-FIM-->'+widget,1)
    if 'id="consulta-contexto"' not in html:
        html=html.replace('<label for="company">','<h2 id="consulta-ponto">Consulta de ponto por cliente e empresa</h2><p id="consulta-contexto" class="sub"></p><label for="company">',1)
    from html import escape
    collected=[c['coleta_ponto'] for c in clients if c.get('coleta_ponto') and any(x['ponto'] for x in c['empresas'])]
    last=max(collected) if collected else None
    reference=max((c['referencia'] for c in clients if c.get('referencia')),default=None)
    accessible=sum(c['inventario']=='Conferido no site' for c in clients)
    current=sum(c.get('referencia')==reference and any(x['ponto'] for x in c['empresas']) for c in clients) if reference else 0
    stamp=data_br(last) if last else 'Ainda não realizada'
    ref=date.fromisoformat(reference).strftime('%d/%m/%Y') if reference else 'Não informada'
    badge='<div id="ultima-atualizacao-dados" role="status" style="color:#b42318;font-size:16px;line-height:1.6;align-self:center;margin-left:12px"><strong>Última atualização dos dados: '+escape(stamp)+(' (Brasília)' if last else '')+'</strong><br><span style="font-size:13px">Referência: '+ref+' · '+str(current)+' de '+str(accessible)+(' empresa acessível' if accessible==1 else ' empresas acessíveis')+' com dados dessa data</span></div>'
    if 'id="ultima-atualizacao-dados"' in html:html=re.sub(r'<div id="ultima-atualizacao-dados"[\s\S]*?</div>',lambda m:badge,html,count=1)
    else:html=re.sub(r'(<button\b[^>]*id="refazer-analise"[^>]*>[\s\S]*?</button>)',lambda m:m[1]+badge,html,count=1)
    html=re.sub(r'<h2 id="piloto-[a-zA-Z0-9_-]+">[\s\S]*?</p>','<h2 id="consulta-ponto">Consulta de ponto por cliente e empresa</h2><p id="consulta-contexto" class="sub">Selecione um cliente para consultar suas empresas.</p>',html)
    if 'id="client-domain"' not in html:
        pattern=r'<label for="company">[\s\S]*?</select>'
        html=re.sub(pattern,'<div style="display:flex;gap:18px;flex-wrap:wrap"><div><label for="client-domain">Empresa</label><select id="client-domain"><option value="">Selecione uma empresa</option></select></div><div><label for="company">Empresa / CNPJ</label><select id="company"><option value="">Todas as empresas / CNPJs</option></select></div></div>',html,count=1)
    html=re.sub(r'<div class="note"><strong>Sem marcação não significa falta\.</strong>[\s\S]*?</div>','<div class="note" id="ponto-nota">Sem marcação não significa falta. Os dados refletem a data da coleta de cada cliente.</div>',html,count=1)
    html=html.replace('<h2>Ativos sem marcação em 16/11/2026</h2>','<h2 id="sem-marcacao-titulo">Ativos sem marcação</h2>')
    html=re.sub(r'<p class="sub">18/09 a 16/11/2026[\s\S]*?</p>','<p id="consulta-periodo" class="sub">Período da coleta selecionada.</p>',html,count=1)
    html=re.sub(r'<div class="axis"><span>18/09/2026</span><span>16/11/2026</span></div>','',html)
    script=(ROOT/'consulta_clientes.js').read_text(encoding='utf-8').replace('__CONSULTA__',json.dumps(data,ensure_ascii=False).replace('</','<\\/'))
    if 'id="relatorio-geral"' not in html:
        html=html.replace('<p id="consulta-contexto"','<button id="relatorio-geral" type="button">Gerar relatório de todos os clientes (CSV)</button><p id="consulta-contexto"',1)
    html=html.replace('id="relatorio-geral" type="button"','id="relatorio-geral" type="button" style="padding:12px 18px;background:#087f7a;color:white;border:0;border-radius:6px;font-size:16px;cursor:pointer"')
    html=re.sub(r'<section id="diagnostico-acesso"[^>]*>[\s\S]*?</section>','',html)
    html=html.replace('<footer>','<section id="diagnostico-acesso"></section><footer>',1) if '<footer>' in html else html.replace('</main>','<section id="diagnostico-acesso"></section></main>',1)
    html=html.replace('<th>Equipamento / modelo</th>','<th>Equipamento</th><th>Modelo</th>')
    if 'id="exportar-equipamentos"' not in html:html=html.replace('<h2>Equipamentos e iDCloud</h2>','<h2>Equipamentos e iDCloud</h2><button id="exportar-equipamentos" type="button">Exportar equipamentos e iDCloud (CSV)</button>',1)
    if 'id="exportar-sem-marcacao"' not in html:html=re.sub(r'(<h2 id="sem-marcacao-titulo">[\s\S]*?</h2>)',lambda m:m[1]+'<button id="exportar-sem-marcacao" type="button">Exportar ativos sem marcação (CSV)</button>',html,count=1)
    html=re.sub(r'<style id="ajustes-layout">[\s\S]*?</style>','',html)
    html=html.replace('</head>','<style id="ajustes-layout">.metric span{display:block;min-height:3em;line-height:1.5}th,td{vertical-align:top}#diagnostico-acesso{width:100%;overflow:auto}#exportar-equipamentos,#exportar-sem-marcacao{padding:10px 16px;margin-bottom:14px;background:#087f7a;color:white;border:0;border-radius:6px;cursor:pointer}</style></head>',1)
    html=html.replace('O dashboard funciona offline e não atualiza automaticamente.','As atualizações são executadas pelo serviço local, manualmente ou por agendamento.')
    html=html.replace('CPF/PIS completos, credenciais e coordenadas não estão incluídos neste dashboard.','CPF/PIS de funcionários permanecem mascarados. O documento da empresa pode ser exibido completo. Credenciais e coordenadas não são incluídas no painel.')
    new='<script id="consulta-por-cliente">\n'+script+'\n</script>'
    if 'id="consulta-por-cliente"' in html:html=re.sub(r'<script id="consulta-por-cliente">[\s\S]*?</script>',lambda m:new,html,count=1)
    else:html=re.sub(r'<script>\s*const D=[\s\S]*?</script>',lambda m:new,html,count=1)
    html_path.write_text(html,encoding='utf-8')
    remover_relatorio_gerado(OUT)

    print(json.dumps({'clientes':len(clients),'empresas':sum(len(c['empresas']) for c in clients),'dominios_com_dados_de_ponto':[c['dominio'] for c in clients if any(x['ponto'] for x in c['empresas'])]},ensure_ascii=True))
