from pathlib import Path
import re
ROOT=Path(__file__).resolve().parent
js=(ROOT/'rotinas_painel.js').read_text(encoding='utf-8')

for p in (ROOT/'entregas/dashboard_bafini_tec.html',ROOT/'dashboard_template.html'):
    h=p.read_text(encoding='utf-8');h=re.sub(r'<dialog id="pedido-coleta"[\s\S]*?</dialog>','',h)
    h=re.sub(r'<script>\s*\(\(\)=>\{\s*const byId=[\s\S]*?</script>','',h,count=1)
    h=re.sub(r'<script id="botoes-automaticos">[\s\S]*?</script>','',h)
    h=re.sub(r'<section id="agenda-painel">[\s\S]*?</section>','',h)
    h=re.sub(r'<dialog id="configuracoes-painel"[\s\S]*?</dialog>','',h)
    h=re.sub(r'<style id="estilo-configuracoes">[\s\S]*?</style>','',h)
    h=re.sub(r'<button[^>]*id="abrir-configuracoes"[^>]*>[\s\S]*?</button>','',h)
    h=re.sub(r'(<button\b[^>]*id="refazer-analise"[^>]*>[\s\S]*?</button>)',lambda m:m[1]+'<button id="abrir-configuracoes" type="button" style="padding:12px 18px;background:white;color:#173b51;border:1px solid #a9bdc9;border-radius:6px;font-size:16px">Configurações</button>',h,count=1)
    controls=(ROOT/'configuracoes_painel.html').read_text(encoding='utf-8')
    if 'id="confirmar-atualizacao"' not in h:
        controls+='<dialog id="confirmar-atualizacao"><p id="atualizacao-em-andamento"></p><button id="continuar-atualizacao">Continuar Atualização em Andamento</button><button id="nova-atualizacao">Iniciar nova Atualização</button></dialog>'
    h=h.replace('<!--FLUXOS-MANUAIS-FIM-->',controls+'<!--FLUXOS-MANUAIS-FIM-->')
    h=h.replace('Dados de ponto e cadastro têm coletas separadas. No arquivo local, os botões preparam o pedido para enviar nesta conversa.','Os botões iniciam a coleta nas telas do RHiD, sem API de integração. O serviço local precisa estar aberto; acompanhe o progresso abaixo.')
    h=re.sub(r'<noscript>[\s\S]*?</noscript>','<noscript>Ative JavaScript para executar as rotinas e consultar os filtros.</noscript>',h)
    h=re.sub(r'<p><strong>Atualizar Dados:</strong>[\s\S]*?</p>','<p><strong>Atualizar Dados:</strong> funcionários e marcações até a coleta, inclusive celular/web. Em uma instalação nova, o período inicial é escolhido no configurador. Depois: D−3 até hoje, ampliando para cobrir interrupções. Reconciliação de 60 dias a cada 7 dias ou no retorno de comunicação de um REP. O histórico fica no PostgreSQL; os downloads são temporários.</p>',h,count=1)
    h=h.replace('<!--FLUXOS-MANUAIS-FIM-->','<script id="botoes-automaticos">'+js+'</script><!--FLUXOS-MANUAIS-FIM-->')
    p.write_text(h,encoding='utf-8')
print('Botões ligados ao serviço de navegação automática local.')
