"""Valida o HTML versionado, filtros, navegação e CSVs no Chromium."""
import csv
import os
import re
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from gerar import gerar


def baixar(pagina, seletor):
    with pagina.expect_download() as download:
        pagina.locator(seletor).click()
    with download.value.path().open(encoding='utf-8-sig', newline='') as arquivo:
        return list(csv.DictReader(arquivo, delimiter=';'))


def testar(pagina, url):
    erros = []
    rede = []
    pagina.on('pageerror', lambda erro: erros.append(str(erro)))
    pagina.on('request', lambda req: rede.append(req.url) if req.url.startswith('http') else None)
    pagina.goto(url)
    expect(pagina).to_have_title('Bafini.Tec | Monitoramento RHiD')
    expect(pagina.locator('header .tag')).to_have_text('Bafini.Tec · RHID')
    expect(pagina.locator('body')).not_to_contain_text(re.compile(r'\blogme\b', re.IGNORECASE))
    expect(pagina.locator('#metrics b')).to_have_text(['40', '23', '17', '57,5%', '100%', '1 / 3'])
    expect(pagina.locator('#comunicacao-total')).to_have_text('7')
    expect(pagina.locator('#comunicacao-verde')).to_have_text('3')
    expect(pagina.locator('#comunicacao-vermelho')).to_have_text('4')
    expect(pagina.locator('#atualizar-dados, #abrir-configuracoes')).to_have_count(0)

    pagina.get_by_role('button', name='Ver empresas sem comunicação observada hoje').click()
    expect(pagina.locator('#comunicacao-empresas tr')).to_have_count(4)
    pagina.locator('#comunicacao-pesquisa').fill('Farol')
    expect(pagina.locator('#comunicacao-empresas tr')).to_have_count(1)
    pagina.get_by_role('button', name='Analisar').click()
    expect(pagina.locator('#client-domain')).to_have_value('demo-farol')
    expect(pagina.locator('#devices')).to_contain_text('Offline')
    expect(pagina.locator('#daytable')).to_contain_text('26/11/2026')
    expect(pagina.locator('#monthly')).to_contain_text('11/2026')

    dominio = pagina.locator('#client-domain')
    dominio.select_option('demo-nuvem')
    expect(pagina.locator('#devices')).to_contain_text('celular/web')
    dominio.select_option('demo-ponte')
    expect(pagina.locator('#consulta-contexto')).to_contain_text('Coleta antiga')
    dominio.select_option('demo-rota')
    expect(pagina.locator('#metrics b').first).to_have_text('Pendente')
    dominio.select_option('demo-vale')
    expect(pagina.locator('#metrics b').nth(3)).to_have_text('Não aplicável')
    dominio.select_option('demo-trilha')
    pagina.locator('#company').select_option('T2')
    expect(pagina.locator('#metrics b').first).to_have_text('6')
    ausentes = baixar(pagina, '#exportar-sem-marcacao')
    assert len(ausentes) == 3
    assert all(linha['Empresa'] == 'Filial' and linha['CPF mascarado'] == '***000' for linha in ausentes)
    assert baixar(pagina, '#exportar-equipamentos') == []
    pagina.locator('#company').select_option('T1')
    equipamentos = baixar(pagina, '#exportar-equipamentos')
    assert len(equipamentos) == 1 and equipamentos[0]['Empresa'] == 'Matriz'
    geral = baixar(pagina, '#relatorio-geral')
    assert len(geral) == 8 and {linha['Situação da coleta'] for linha in geral} == {
        'Coleta do dia', 'Coleta antiga', 'Indisponível',
    }
    assert not erros, erros
    assert rede == ([url] if url.startswith('http') else []), rede


if __name__ == '__main__':
    html = Path(__file__).with_name('index.html')
    assert html.read_text(encoding='utf-8') == gerar(), 'Regenere demo/index.html.'
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.environ.get('DEMO_CHROMIUM'))
        testar(browser.new_page(accept_downloads=True), os.environ.get('DEMO_URL') or html.as_uri())
        browser.close()
    print('Demonstração: filtros, gráfico, estados de coleta e três CSVs verificados.')
