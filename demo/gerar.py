"""Gera a demonstração a partir dos componentes do painel e de dados fictícios."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIA = '2026-11-26'
ANTERIOR = '2026-11-25'
COLETA = DIA + 'T10:30:00-03:00'


def fonte(nome):
    return (ROOT / nome).read_text(encoding='utf-8')


def js(dados):
    return json.dumps(dados, ensure_ascii=False).replace('</', '<\\/')


def empresa(nome, id_, ativos, com, data=DIA):
    ponto = dict(
        ativos=ativos, com_hoje=com, com_mes=ativos,
        diario=[dict(data=data, com=com, ativos=ativos)],
        mensal=[dict(mes=data[:7], com=ativos, ativos=ativos)],
        sem_marcacao=[
            dict(nome=f'Pessoa fictícia {id_}-{n}', departamento='Operações',
                 cpf='***000', pis='***000', ultima=ANTERIOR)
            for n in range(1, ativos - com + 1)
        ],
    )
    return dict(id=id_, nome=nome, documento=f'DEMO-{id_}', ponto=ponto)


def cliente(dominio, nome, empresas, data=DIA, status=None):
    equipamentos = []
    if status:
        equipamentos.append(dict(
            empresa_id=empresas[0]['id'], nome='REP da unidade', modelo='REP-C',
            serial=f'DEMO-{dominio}', ultima_conexao=COLETA if status == 'Online' else ANTERIOR,
            status=status, coletado_em=COLETA, pendentes=0,
        ))
    return dict(
        dominio=dominio, nome=nome, empresas=empresas, equipamentos=equipamentos,
        referencia=data, coleta_ponto=data + 'T10:30:00-03:00' if data else None,
        inventario='Conferido no site' if empresas else 'Acesso pendente',
    )


def gerar():
    clientes = [
        cliente('demo-aurora', 'Aurora Oficinas', [empresa('Matriz', 'A1', 10, 8)], status='Online'),
        cliente('demo-nuvem', 'Nuvem Serviços', [empresa('Operações', 'N1', 6, 5)]),
        cliente('demo-farol', 'Farol Produção', [empresa('Fábrica', 'F1', 8, 0)], status='Offline'),
        cliente('demo-trilha', 'Trilha Distribuição', [
            empresa('Matriz', 'T1', 10, 7), empresa('Filial', 'T2', 6, 3),
        ], status='Online'),
        cliente('demo-ponte', 'Ponte Projetos', [empresa('Matriz', 'P1', 5, 4, ANTERIOR)], ANTERIOR),
        cliente('demo-rota', 'Rota Laboratórios', [], None),
        cliente('demo-vale', 'Vale Arquivos', [empresa('Matriz', 'V1', 0, 0)]),
    ]
    consulta = dict(data_atual=DIA, clientes=clientes, demonstracao=True,
                    diagnostico_acesso=dict(clientes=[
                        dict(dominio=c['dominio'], status_rhid='Ativo') for c in clientes
                    ]))
    comunicacao = []
    for c in clientes:
        atual = c['referencia'] == DIA
        com_marcacao = any(x['ponto']['com_hoje'] for x in c['empresas'])
        comunicacao.append(dict(
            id=c['dominio'], nome=c['nome'], coleta_do_dia=atual,
            com_comunicacao=atual and com_marcacao, ultima_coleta=c['coleta_ponto'],
            ultima_marcacao=c['coleta_ponto'] if com_marcacao else None,
        ))
    total = len(comunicacao)
    com = sum(c['com_comunicacao'] for c in comunicacao)
    resumo = dict(total=total, com_comunicacao=com, ultima_atualizacao=COLETA)
    grafico = fonte('grafico_comunicacao.html')
    script_grafico = (
        f'<script>window.COMUNICACAO_INICIAL={js(resumo)};'
        f'window.COMUNICACAO_DEMO={js(dict(referencia=DIA, empresas=comunicacao))};</script>'
        f"<script>{fonte('grafico_comunicacao.js')}</script>"
    )
    template = fonte('dashboard_template.html')
    cabecalho, _, restante = template.partition('<!--FLUXOS-MANUAIS-INICIO-->')
    _, _, consulta_html = restante.partition('<!--FLUXOS-MANUAIS-FIM-->')
    assert consulta_html
    cabecalho = cabecalho.replace('dados até a coleta de cada cliente', 'Demonstração com dados fictícios')
    cabecalho = cabecalho.replace('</head>', """
<style>button{cursor:pointer;padding:9px 14px;border:1px solid #a9bdc9;border-radius:6px;
background:white;color:#183044;font:inherit}.filtros-demo{display:flex;gap:18px;flex-wrap:wrap}
.filtros-demo label{display:flex;flex-direction:column;gap:6px;margin:8px 0}
#diagnostico-acesso{margin-top:26px}</style></head>""")
    _, _, consulta_html = consulta_html.partition('<div class="metrics"')
    assert consulta_html
    consulta_html = """
<h2 id="consulta-ponto">Consulta de ponto por cliente e empresa</h2>
<button id="relatorio-geral" type="button">Exportar relatório geral (CSV)</button>
<p id="consulta-contexto" class="sub"></p>
<div class="filtros-demo">
<label>Cliente<select id="client-domain"></select></label>
<label>Empresa / CNPJ<select id="company"></select></label>
</div>
""" + '<div class="metrics"' + consulta_html
    ini = consulta_html.index('<div class="note">')
    fim = consulta_html.index('</div>', ini) + len('</div>')
    consulta_html = consulta_html[:ini] + '<div class="note" id="ponto-nota"></div>' + consulta_html[fim:]
    ini = consulta_html.index('<p class="sub">18/09')
    fim = consulta_html.index('</p>', ini) + len('</p>')
    consulta_html = consulta_html[:ini] + '<p class="sub" id="consulta-periodo"></p>' + consulta_html[fim:]
    consulta_html = consulta_html.replace('<div class="axis"><span>18/09/2026</span><span>16/11/2026</span></div>', '')
    consulta_html = consulta_html.replace('Cobertura diária em 60 dias', 'Cobertura diária demonstrativa')
    consulta_html = consulta_html.replace('Ativos atuais com pelo menos uma marcação no mês observado. Setembro e novembro têm recortes parciais.', 'Ativos com pelo menos uma marcação no mês observado.')
    consulta_html = consulta_html.replace('<th>Equipamento / modelo</th>', '<th>Equipamento</th><th>Modelo</th>')
    consulta_html = consulta_html.replace('<h2>Equipamentos e iDCloud</h2>', '<h2>Equipamentos e iDCloud</h2><button id="exportar-equipamentos" type="button">Exportar equipamentos (CSV)</button>')
    consulta_html = consulta_html.replace('<h2>Ativos sem marcação em 16/11/2026</h2>', '<h2 id="sem-marcacao-titulo">Ativos sem marcação</h2><button id="exportar-sem-marcacao" type="button">Exportar ativos sem marcação (CSV)</button>')
    consulta_html = consulta_html.split('<details><summary>Qualidade dos dados', 1)[0]
    script_consulta = fonte('consulta_clientes.js').replace('__CONSULTA__', js(consulta))
    return (
        cabecalho + '<noscript>Ative JavaScript para consultar os dados demonstrativos.</noscript>'
        + grafico + fonte('lista_comunicacao.html') + script_grafico
        + f"<script>{fonte('lista_comunicacao.js')}</script>"
        + consulta_html + '<section id="diagnostico-acesso"></section><p class="sub" id="quality"></p>'
        + f'</main><script>{script_consulta}</script></body></html>\n'
    )


if __name__ == '__main__':
    (ROOT / 'demo/index.html').write_text(gerar(), encoding='utf-8')
