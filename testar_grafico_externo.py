"""Valida gráfico e interface de leitura com dados sintéticos, sem RHiD."""
import sys,json,threading,urllib.request,urllib.error
from pathlib import Path
from http.server import ThreadingHTTPServer
from unittest.mock import patch
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'.runtime_python'))
import grafico_externo as g
from comunicacao_clientes import pagina_grafico
from playwright.sync_api import sync_playwright,expect
payload=dict(referencia='2026-11-19',ultima_atualizacao='2026-11-19T10:32:00-03:00',total=45,com_comunicacao=37,sem_comunicacao=8,criterio='marcacao_do_dia')
with patch.object(g,'resumo_comunicacao',lambda:payload),patch.object(g,'pagina_grafico',lambda:pagina_grafico(payload)):
    server=ThreadingHTTPServer(('127.0.0.1',0),g.Visualizacao)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    base='http://127.0.0.1:'+str(server.server_port)
    try:
        with urllib.request.urlopen(base+'/api/comunicacao') as r:
            assert json.load(r)==payload
            assert r.headers['Cache-Control']=='no-store'
        for path,method,code in [('/api/status','GET',404),('/api/run','GET',404),('/dashboard_bafini_tec.html','GET',404),('/api/comunicacao/empresas','GET',404),('/api/run','POST',405)]:
            try:urllib.request.urlopen(urllib.request.Request(base+path,method=method));raise AssertionError(path)
            except urllib.error.HTTPError as e:assert e.code==code
        with sync_playwright() as pw:
            browser=pw.chromium.launch(channel='chrome',headless=True)
            page=browser.new_page(viewport={'width':1000,'height':700});errors=[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(base)
            expect(page.locator('#comunicacao-total')).to_have_text('45')
            expect(page.locator('#comunicacao-verde')).to_have_text('37')
            expect(page.locator('#comunicacao-vermelho')).to_have_text('8')
            expect(page.locator('#comunicacao-atualizacao')).to_contain_text('19/11/2026 - 10:32')
            assert page.locator('button,input,select,table,a').count()==0
            assert 'conic-gradient' in page.locator('#comunicacao-donut').evaluate('e=>getComputedStyle(e).backgroundImage')
            page.screenshot(path=str(ROOT/'entregas/grafico_comunicacao_validado.png'))
            for total,yes in [(0,0),(45,0),(45,45)]:
                payload.update(total=total,com_comunicacao=yes,sem_comunicacao=total-yes)
                page.reload();expect(page.locator('#comunicacao-verde')).to_have_text(str(yes))
                expect(page.locator('#comunicacao-vermelho')).to_have_text(str(total-yes))
                assert 'NaN' not in page.locator('body').inner_text()
            assert not errors,errors
            browser.close()
    finally:server.shutdown();server.server_close()
    # Mesma função chamada ao salvar Configurações: ativa e desativa sem reinício.
    try:
        active=g.configurar(True);assert active['ativo'],active
        with urllib.request.urlopen('http://127.0.0.1:8771/api/comunicacao') as r:assert json.load(r)==payload
        for url in active['urls']:
            with urllib.request.urlopen(url+'api/comunicacao') as r:assert json.load(r)==payload
    finally:g.configurar(False)
    assert not g.estado()['ativo']
print('Gráfico: totais, cores, horário Brasília e casos zero/todos/nenhum; rede somente leitura, sem controles ou dados pessoais.')
