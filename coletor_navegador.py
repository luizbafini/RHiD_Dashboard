"""Coleta autorizada pelas telas RHiD. Não chama endpoints de integração."""
from pathlib import Path
from datetime import datetime,timedelta,timezone
import sys,re,json,csv,shutil,subprocess,unicodedata,os
from gestao_downloads import TEMP
from banco_bafini_tec import ATIVO
ROOT=Path(__file__).resolve().parent;sys.path.insert(0,str(ROOT/'.runtime_python'))
from playwright.sync_api import sync_playwright,expect,Error as ErroNavegador,TimeoutError as TimeoutNavegador
from diagnostico_coleta import classificar_navegacao
TZ=timezone(timedelta(hours=-3));MAN=ROOT/'dados/manual';ORIG=ROOT/'dados/originais'

class FalhaColeta(Exception):pass
class FalhaAutenticacao(FalhaColeta):pass
class ColetaCancelada(FalhaColeta):pass
class TelaIndisponivel(TimeoutNavegador):pass

class FalhaNavegacaoLogin(FalhaColeta):
    def __init__(self,codigo):
        self.codigo=codigo
        super().__init__(f'Não foi possível carregar a tela de login do RHiD ({codigo}).')

def credenciais_recusadas(text):
    # Uma mensagem deve conter a rejeição explícita na mesma linha.
    # Rótulos e validações de campos não são respostas de autenticação.
    for line in text.splitlines():
        line=' '.join(unicodedata.normalize('NFKD',line).encode('ascii','ignore').decode().lower().split())
        if re.search(r'\b(?:usuario|e-?mail)\s*(?:(?:e(?:/ou)?|ou|/)\s*senha)\s*[:,-]?\s*(?:sao\s+)?(?:invalid[oa]s?|incorret[oa]s?|nao conferem)\b|\bcredenciais\s+(?:invalidas|incorretas)\b|\binvalid (?:username or password|credentials)\b|\b(?:muitas tentativas|excesso de tentativas|limite de tentativas)\b',line):return True
    return False

def estado_login(page):
    # O seletor de sistema é evidência positiva e prevalece sobre avisos antigos.
    if page.get_by_role('button',name='Sistema ▾',exact=True).is_visible():return 'aceito'
    if credenciais_recusadas(page.locator('body').inner_text()):return 'recusado'
    return 'aguardando'
def ler_csv(p):
    b=p.read_bytes()
    if b.startswith(b'%PDF'):raise FalhaColeta('A exportação gerou um PDF real, não CSV')
    try:t=b.decode('utf-8-sig')
    except UnicodeDecodeError:t=b.decode('cp1252')
    if ';' not in t.splitlines()[0]:raise FalhaColeta('Formato de exportação não reconhecido')
    return list(csv.DictReader(t.splitlines(),delimiter=';'))
def salvar_json(p,d):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
def carteira():return MAN/'carteira_atual.csv' if (MAN/'carteira_atual.csv').exists() else ORIG/'clientes_rhid_20261116.csv'

class ColetorSite:
    def __init__(self,secret,update,cancelar=None,headless=None):
        self.secret=secret;self.update=update;self.pw=sync_playwright().start()
        self.cancelar=cancelar or (lambda:None)
        (TEMP/'navegador').mkdir(parents=True,exist_ok=True)
        if headless is None:
            config=ROOT/'config/agendamento.json'
            try:headless=json.loads(config.read_text(encoding='utf-8')).get('navegador_sem_janela',True) if config.exists() else True
            except (OSError,ValueError):headless=True
        channel=os.environ.get('BAFINI_TEC_BROWSER_CHANNEL','chrome')
        self.opcoes_navegador=dict(**({'channel':channel} if channel else {}),headless=bool(headless),downloads_path=str(TEMP/'navegador'))
        self.browser=self.pw.chromium.launch(**self.opcoes_navegador)
        self.context=None;self.page=None
    def close(self):
        if self.context:self.context.close()
        self.browser.close();self.pw.stop()
    def checkpoint(self):
        callback=getattr(self,'cancelar',None)
        if callback:callback()

    def reiniciar_navegador(self):
        self.checkpoint()
        if self.context:
            try:self.context.close()
            except Exception:pass
        try:self.browser.close()
        except Exception:pass
        self.context=None;self.page=None
        self.browser=self.pw.chromium.launch(**self.opcoes_navegador)

    def aguardar_visivel(self,locator,etapa,timeout=60000):
        return self.aguardar_condicao(lambda:expect(locator).to_be_visible(timeout=timeout),etapa)

    def aguardar_condicao(self,verificar,etapa):
        self.etapa_coleta=etapa
        try:verificar()
        except AssertionError as ex:
            self.diagnostico_tela=self.estado_estrutural()
            raise TelaIndisponivel('A tela esperada não ficou disponível no prazo; nova tentativa permitida.') from ex
        self.checkpoint()

    def estado_estrutural(self):
        try:
            result=self.page.evaluate('''()=>{let injector=false;try{injector=!!window.angular?.element(document.body).injector()}catch{}return {rota:['/login','/report/afd','/list/company','/device_monitor'].find(x=>location.hash==='#'+x)||'outra',formulario_email:!!document.querySelector('#email'),formulario_senha:!!document.querySelector('#password'),pagina_pronta:document.readyState,quantidade_radios:document.querySelectorAll('input[type=radio]').length,angular_presente:!!window.angular,angular_inicializado:injector}}''')
            result.update(getattr(self,'saude_pagina',{}));return result
        except Exception:return {'pagina':'indisponivel'}
    def diagnosticar_login(self):
        out=ROOT/'entregas';out.mkdir(exist_ok=True)
        self.page.screenshot(path=str(out/'erro_login.png'),mask=[self.page.locator('#email'),self.page.locator('#password')])
        lines=[line for line in self.page.locator('body').inner_text().splitlines() if credenciais_recusadas(line)]
        for value in (self.secret['email'],self.secret['email'].strip(),self.secret['password']):
            if value:lines=[line.replace(value,'[oculto]') for line in lines]
        salvar_json(out/'erro_login.json',{'estado':'login_nao_confirmado','avisos':lines[:5]})
    def nova_pagina_login(self):
        if not self.browser.is_connected():
            self.reiniciar_navegador()
        if self.context:self.context.close()
        self.context=self.browser.new_context(accept_downloads=True,locale='pt-BR',timezone_id='America/Sao_Paulo')
        self.page=p=self.context.new_page();p.set_default_timeout(45000)
        saude=self.saude_pagina
        p.on('requestfailed',lambda _:saude.__setitem__('falhas_recursos',saude['falhas_recursos']+1))
        p.on('pageerror',lambda _:saude.__setitem__('erros_javascript',saude['erros_javascript']+1))
        return p

    def abrir_login(self):
        self.diagnostico_tela=None
        self.etapa_coleta='login: carregar o formulário de e-mail'
        for tentativa in (1,2):
            self.checkpoint()
            self.saude_pagina=dict(status_documento=0,falhas_recursos=0,erros_javascript=0,tentativas_navegacao=tentativa)
            causa=None
            try:
                p=self.nova_pagina_login()
                response=p.goto('https://rhid.com.br/v2/#/login',wait_until='domcontentloaded',timeout=60000)
                status=response.status if response is not None else 0
                self.saude_pagina['status_documento']=status
                if status<400:
                    return p
                codigo,repetir=f'HTTP_LOGIN_{status}',status==408 or 500<=status<600
            except TimeoutNavegador as ex:
                codigo,repetir,causa='TEMPO_LIMITE_NAVEGACAO',True,ex
            except ErroNavegador as ex:
                causa=ex
                codigo,repetir=classificar_navegacao(ex)
            self.diagnostico_tela={**self.saude_pagina,'navegador_conectado':self.browser.is_connected()}
            if tentativa==2 or not repetir:
                raise FalhaNavegacaoLogin(codigo) from causa
            self.update(f'Falha ao abrir o login ({codigo}). Tentando novamente em uma nova sessão.')
            self.diagnostico_tela=None

    def login(self,domain=None,revenda=False):
        p=self.abrir_login()
        self.aguardar_visivel(p.locator('#email'),'login: aguardar o campo de e-mail')
        self.etapa_coleta='login: aguardar a inicialização do formulário'
        p.wait_for_function('''()=>{const a=window.angular;if(!a)return false;const e=document.querySelector('#email'),s=document.querySelector('#password');if(!e||!s)return false;const i=a.element(e).injector();return !!i&&!!a.element(e).controller('ngModel')&&!!a.element(s).controller('ngModel')&&i.get('$http').pendingRequests.length===0}''',timeout=25000)
        system=p.get_by_role('button',name='Sistema ▾',exact=True)
        logged=False
        for attempt in range(2):
            self.etapa_coleta='login: preencher e enviar as credenciais'
            p.locator('#email').fill(self.secret['email'].strip());p.locator('#password').fill(self.secret['password'])
            p.locator('#password').press('Tab')
            email_ok=p.locator('#email').input_value()==self.secret['email'].strip()
            password_ok=p.locator('#password').input_value()==self.secret['password']
            bound=p.locator('#password').evaluate("el=>window.angular.element(el).controller('ngModel').$viewValue===el.value")
            if not (email_ok and password_ok and bound):
                if attempt==0:continue
                raise FalhaColeta('O formulário não manteve os campos preenchidos; login não enviado.')
            p.get_by_role('button',name='Entrar',exact=True).click()
            self.etapa_coleta='login: aguardar a confirmação do acesso'
            try:
                # Espera orientada ao DOM, sem consultar endpoints do fornecedor.
                import time
                limit=time.monotonic()+25
                state=estado_login(p)
                while state=='aguardando' and time.monotonic()<limit:
                    self.checkpoint()
                    p.wait_for_timeout(200);state=estado_login(p)
                if state=='aceito':logged=True;break
                if state=='recusado':
                    self.diagnosticar_login()
                    raise FalhaAutenticacao('O RHiD recusou o acesso. A rotina foi interrompida para evitar novas tentativas. Confira o login manual e execute 04 - Configurar Acesso RHiD.cmd.')
                raise FalhaColeta('O site não confirmou o login no prazo esperado.')
            except FalhaAutenticacao:raise
            except ColetaCancelada:raise
            except Exception:
                if estado_login(p)=='aceito':logged=True;break
                if estado_login(p)=='recusado':
                    self.diagnosticar_login()
                    raise FalhaAutenticacao('O RHiD não autorizou o acesso. A rotina foi interrompida; confirme o login manual e configure novamente o acesso protegido.') from None
                # A aplicação pode inicializar tarde e limpar o formulário.
                # Repete apenas esse caso; erros de autenticação não são repetidos.
                if p.locator('#email').input_value() and p.locator('#password').input_value():break
        if not logged:
            p.screenshot(path=str(ROOT/'entregas/erro_login.png'),mask=[p.locator('#email'),p.locator('#password')])
            notices=p.locator('body').inner_text()
            for v in self.secret.values():notices=notices.replace(v,'[oculto]')
            salvar_json(ROOT/'entregas/erro_login.json',{'texto_visivel':notices[:3500]})
            raise FalhaColeta('Login não concluído; conferir aviso em erro_login.png') from None
        self.etapa_coleta='login: selecionar o sistema'
        system.click();p.locator('#systemCombobox li').filter(has_text=re.compile('^'+('Painel da Revenda' if revenda else 'RHiD')+'$')).click()
        if revenda:
            p.get_by_role('button',name='Entrar',exact=True).click()
            self.aguardar_visivel(p.get_by_role('link',name=re.compile('Clientes')),'revenda: confirmar entrada no painel')
            return []
        self.etapa_coleta='login: listar as empresas disponíveis'
        combo=p.locator('#domainCombobox');combo.get_by_role('button').click();expect(p.locator('#domainSearchInput')).to_be_visible()
        domains=[x.strip() for x in combo.locator('li').all_inner_texts() if re.fullmatch(r'[A-Za-z0-9_-]+',x.strip()) and x.strip()!='—']
        access={'fonte':'Seletor de domínio do site RHiD','conferido_em':datetime.now(TZ).isoformat(),'dominios_disponiveis':domains}
        if ATIVO.exists():
            from banco_bafini_tec import configurar
            configurar('acesso',access)
        else:salvar_json(MAN/'acesso_site.json',access)
        if domain is None:return domains
        if domain not in domains:raise FalhaColeta('Empresa não listada no seletor RHiD deste usuário')
        p.locator('#domainSearchInput').fill(domain);combo.locator('li').filter(has_text=re.compile('^'+re.escape(domain)+'$')).click()
        p.get_by_role('button',name='Entrar',exact=True).click()
        self.aguardar_visivel(p.get_by_text(re.compile('Cliente: '+re.escape(domain)+r'\s')),'login: confirmar entrada no domínio')
        return domains
    def exportar(self,entity,title,target,todos=False):
        self.checkpoint()
        self.etapa_coleta='cadastro: abrir a tela '+title
        p=self.page;p.goto('https://rhid.com.br/v2/#/list/'+entity,timeout=60000)
        self.aguardar_visivel(p.get_by_role('heading',name=title,exact=True),'cadastro: aguardar a tela '+title)
        if todos:p.get_by_role('radio',name='Todos',exact=True).check()
        self.etapa_coleta='cadastro: exportar CSV de '+title
        p.get_by_role('link',name='',exact=True).click()
        with p.expect_download(timeout=180000) as w:p.get_by_role('link',name=re.compile('Exportar CSV')).click()
        self.checkpoint();w.value.save_as(target);return ler_csv(target)
    def modelos(self):
        p=self.page;links=p.get_by_role('link',name=re.compile('^Equipamento:')).evaluate_all('(es)=>es.map(e=>({url:e.href,descricao:e.innerText}))');out=[]
        for item in links:
            self.checkpoint()
            p.goto(item['url']);sel=p.locator('select[ng-options="item.id as item.name for item in options"]').first
            self.aguardar_condicao(lambda:expect(sel).to_be_attached(timeout=60000),'cadastro: aguardar os dados do equipamento')
            self.aguardar_condicao(lambda:expect(sel).not_to_have_value(re.compile(r'^$|^\?'),timeout=60000),'cadastro: aguardar o modelo do equipamento')
            model=sel.locator('option:checked').inner_text()
            body=p.locator('body').inner_text();match=re.search(r'Última comunicação:\s*([^\n]+)',body)
            serial=p.get_by_text('Número de série',exact=True).evaluate('(el)=>el.parentElement.querySelector("input").value')
            out.append({'id':item['url'].split('/')[-1],'descricao':item['descricao'],'serial':serial,'modelo':model,'ultima_comunicacao_cadastro':match[1].strip() if match else None})
            p.get_by_role('button',name='Cancelar',exact=True).click()
        return out
    def monitor(self):
        self.checkpoint()
        self.etapa_coleta='monitoramento: abrir a tela iDCloud'
        p=self.page;p.goto('https://rhid.com.br/v2/#/device_monitor',timeout=60000)
        self.aguardar_visivel(p.get_by_role('heading',name='Monitoramento iDCloud',exact=True),'monitoramento: aguardar a tela iDCloud')
        self.aguardar_visivel(p.get_by_role('table'),'monitoramento: aguardar a tabela iDCloud')
        return p.get_by_role('table').evaluate('''el=>Array.from(el.querySelectorAll('tr')).slice(1).map(r=>{const c=Array.from(r.querySelectorAll('td'));return {campos:c.map(x=>x.innerText.trim()),indicadores:Array.from(r.querySelectorAll('img')).map(i=>i.src),indicadores_status:Array.from(c[7]?.querySelectorAll('img')||[]).map(i=>i.src)}})''')
    def diagnostico_revenda(self):
        self.update('Conferindo produtos e status na revenda');self.login(revenda=True);p=self.page
        self.etapa_coleta='revenda: abrir a relação de clientes'
        p.goto('https://rhid.com.br/v2/#/superappcustomer',timeout=60000)
        self.aguardar_visivel(p.get_by_role('heading',name='Clientes',exact=True),'revenda: aguardar a tela de clientes')
        # Neutraliza filtros de outros produtos; só o Status RHiD define o escopo.
        self.etapa_coleta='revenda: aplicar os filtros de clientes'
        for radio in p.get_by_role('radio',name='Todos',exact=True).all():radio.check()
        self.aguardar_visivel(p.locator('#mydatatable tbody tr').first,'revenda: aguardar a relação de clientes')
        self.etapa_coleta='revenda: carregar todas as linhas da relação'
        p.locator('#mydatatable_wrapper select').first.select_option('100')
        p.wait_for_function(r'''()=>{const t=document.querySelector('#mydatatable_info')?.innerText||'';const m=t.match(/1 a (\d+) de (\d+)/);return m&&+m[1]===+m[2]&&document.querySelectorAll('#mydatatable tbody tr').length===+m[2]}''')
        rows=p.locator('#mydatatable tbody tr').evaluate_all('''es=>es.map(r=>Array.from(r.querySelectorAll('td')).map(c=>({texto:c.innerText.trim(),acoes:Array.from(c.querySelectorAll('[title]')).map(a=>a.title)})))''')
        diagnosis=[]
        for cells in rows:
            if len(cells)<5:continue
            d=cells[1]['texto'];rh=cells[4]
            status='Inativo' if 'Inativo' in rh['texto'] else 'Ativo' if 'Ativo' in rh['texto'] else 'Sem status RHiD informado'
            if status=='Sem status RHiD informado' and any('Adicionar' in x for x in rh['acoes']):status='Sem cadastro RHiD indicado na revenda'
            diagnosis.append(dict(dominio=d,nome=cells[0]['texto'],status_rhid=status,acoes_rhid=rh['acoes']))
        self.etapa_coleta='revenda: exportar o CSV de clientes RHiD'
        p.get_by_role('link',name='',exact=True).click()
        from carteira_revenda import obter_carteira
        def baixar():
            self.update('Aguardando o CSV de clientes da revenda; a geração pode levar até 3 minutos.')
            with p.expect_download(timeout=180000) as w:p.get_by_role('link',name=re.compile('Exportar CSV de Clientes RHiD')).click()
            history=TEMP/'revenda';history.mkdir(parents=True,exist_ok=True);f=history/'clientes.csv'
            w.value.save_as(f);return ler_csv(f)
        def aviso(ex):
            from diagnostico_coleta import registrar
            report=registrar('revenda_exportacao',ex,'revenda: download ausente; relação completa obtida na tela',self.estado_estrutural())
            self.update('CSV da revenda não recebido. Usando a relação completa conferida na tela. Aviso: '+report)
        clientes,fonte=obter_carteira(diagnosis,len(rows),baixar,aviso)
        if ATIVO.exists():
            self.etapa_coleta='revenda: validar e gravar a carteira no banco'
            from banco_bafini_tec import atualizar_carteira
            atualizar_carteira(clientes,diagnosis,fonte=fonte)
        else:
            MAN.mkdir(parents=True,exist_ok=True)
            with (MAN/'carteira_atual.csv').open('w',encoding='utf-8-sig',newline='') as out:
                writer=csv.DictWriter(out,fieldnames=['Domínio','Nome'],delimiter=';');writer.writeheader();writer.writerows({k:r[k] for k in ('Domínio','Nome')} for r in clientes)
            salvar_json(MAN/'diagnostico_acesso.json',{'conferido_em':datetime.now(TZ).isoformat(),'fonte':fonte,'clientes':diagnosis})
        return diagnosis
    def cadastro(self,domain,stage):
        self.checkpoint()
        stage=stage.resolve()
        self.update(domain+': empresas e equipamentos');self.login(domain)
        files={'empresas':str(stage/'empresas.csv'),'equipamentos':str(stage/'equipamentos.csv')}
        self.exportar('company','Empresas',Path(files['empresas']));self.exportar('device','Equipamentos',Path(files['equipamentos']))
        models=self.modelos();monitor=self.monitor()
        self.checkpoint()
        item={'dominio':domain,'arquivos':files,'modelos':models,'monitoramento':monitor,'coletado_em':datetime.now(TZ).isoformat()}
        spec=stage/'lote.json';salvar_json(spec,[item]);r=subprocess.run([sys.executable,str(ROOT/'registrar_lote_manual.py'),str(spec)],capture_output=True,cwd=ROOT)
        if r.returncode:raise FalhaColeta('Não foi possível conciliar equipamentos, modelos e monitoramento')
    def dados(self,domain,stage):
        if ATIVO.exists():return self.dados_banco(domain,stage)
        self.update(domain+': funcionários e marcações');self.login(domain);p=self.page;folder=MAN/domain
        source=folder/'empresas.csv' if (folder/'empresas.csv').exists() else None
        if source is None:raise FalhaColeta('Cadastro ainda não conferido; execute Refazer Análise Inicial')
        companies=ler_csv(source);self.exportar('person','Funcionários',stage/'funcionarios.csv',True)
        start=datetime.now(TZ).date()-timedelta(days=59);end=datetime.now(TZ).date();queries=[]
        for i,c in enumerate(companies):
            self.checkpoint()
            self.update(domain+': AFD '+str(i+1)+'/'+str(len(companies)))
            p.goto('https://rhid.com.br/v2/#/report/afd');expect(p.get_by_role('radio',name='Todos',exact=True)).to_be_visible();p.get_by_role('radio',name='Todos',exact=True).check()
            p.get_by_placeholder('Início',exact=True).fill(start.isoformat());p.get_by_placeholder('Fim',exact=True).fill(end.isoformat())
            p.get_by_role('combobox').nth(1).click();doc=re.sub(r'\D','',c['CNPJ'])
            choices=p.locator('.ui-select-choices-row');expect(choices.first).to_be_visible()
            matches=[x for x in choices.all() if doc in re.sub(r'\D','',x.inner_text())]
            if len(matches)!=1:raise FalhaColeta('CNPJ do cadastro não encontrado ou ambíguo no seletor; revisar análise inicial')
            matches[0].click();p.get_by_role('button',name='Buscar',exact=True).click()
            p.wait_for_function('''()=>{let t=document.querySelector('#mydatatable tbody');let s=document.querySelector('#mydatatable_processing');return !!t&&t.querySelectorAll('tr').length>0&&(!s||getComputedStyle(s).display==='none')}''',timeout=45000)
            text=p.locator('#mydatatable tbody').inner_text()
            if 'Nenhum dado encontrado' in text:queries.append({'cnpj':doc,'empresa':c['Razão Social'],'registros':0,'resultado':'Nenhum dado encontrado no relatório do site'});continue
            with p.expect_download(timeout=180000) as w:p.get_by_role('button',name=re.compile('Exportar para CSV')).click()
            name='afd_'+doc+'_'+end.strftime('%Y%m%d')+'.csv';f=stage/name
            raw=stage/('exportacao_afd_'+doc+'.recebido');w.value.save_as(raw);rows=ler_csv(raw)
            if rows and not {'Id','Data*','CPF','PIS','Dispositivo*'}.issubset(rows[0]):raise FalhaColeta('Colunas do relatório AFD não reconhecidas')
            raw.replace(f)
            queries.append({'cnpj':doc,'empresa':c['Razão Social'],'arquivo':name,'registros':len(rows)})
        monitor=self.monitor();old=json.loads((folder/'coleta.json').read_text(encoding='utf-8')) if (folder/'coleta.json').exists() else {}
        byname={m['campos'][0]:m for m in monitor}
        for device in old.get('equipamentos',[]):
            m=byname.get(device['nome'])
            if not m:
                device.update(status='Não listado no monitoramento atual',monitorado_em=datetime.now(TZ).isoformat());continue
            v=m['campos'];icons=m['indicadores_status'];color=icons[0] if icons else ''
            device.update(ultima_conexao=v[4],ultima_sincronizacao=v[5],status='iDCloud desativado' if v[8]=='Desativado' else 'Online' if 'green' in color else 'Offline' if 'red' in color else 'Não informado',pendentes=int(v[6]),autenticacao=v[8],papel=v[9],monitorado_em=datetime.now(TZ).isoformat())
        folder.mkdir(exist_ok=True)
        for f in stage.glob('*.csv'):shutil.copy2(f,folder/f.name)
        if not (folder/'empresas.csv').exists():shutil.copy2(source,folder/'empresas.csv')
        old.update(dominio=domain,origem='Exportações e telas RHiD via navegador automatizado; sem API de integração',coletado_em=datetime.now(TZ).isoformat(),inicio=start.isoformat(),fim=end.isoformat(),filtro_funcionarios='Todos',consultas=queries,rotina='atualizacao_diaria',monitoramento_verificado=True)
        salvar_json(folder/'coleta.json',old)

    def dados_banco(self,domain,stage):
        from banco_bafini_tec import empresas,planejar,retomou_comunicacao,importar_diario,norm,confirmar_documento
        self.update(domain+': funcionários e planejamento incremental');self.login(domain);p=self.page
        companies=empresas(domain)
        if not companies:raise FalhaColeta('Cadastro pendente; execute Refazer Análise Inicial')
        self.exportar('person','Funcionários',stage/'funcionarios.csv',True)
        monitor=self.monitor();plans=planejar(domain,reconnected=retomou_comunicacao(domain,monitor));queries=[]
        from carga_inicial import intervalos
        requests=[(c,{**plans[c['id']],'inicio':a,'fim':b}) for c in companies for a,b in intervalos(plans[c['id']]['inicio'],plans[c['id']]['fim'])]
        for i,(c,plan) in enumerate(requests):
            self.checkpoint()
            start=plan['inicio'];end=plan['fim']
            self.update(domain+': AFD '+start+' a '+end+' ('+str(i+1)+'/'+str(len(requests))+')')
            self.etapa_coleta='AFD '+start+' a '+end+': reiniciar filtros'
            self.abrir_afd_limpo()
            self.etapa_coleta='AFD '+start+' a '+end+': preencher datas'
            p.get_by_placeholder('Início',exact=True).fill(start);p.get_by_placeholder('Fim',exact=True).fill(end)
            self.etapa_coleta='AFD '+start+' a '+end+': selecionar empresa'
            p.get_by_role('combobox').nth(1).click();choices=p.locator('.ui-select-choices-row');expect(choices.first).to_be_visible()
            doc=c['documento'];digits=re.sub(r'\D','',doc)
            matches=[x for x in choices.all() if digits in re.sub(r'\D','',x.inner_text())] if digits and not doc.startswith('***') else [x for x in choices.all() if norm(c['nome']) in norm(x.inner_text())]
            if len(matches)!=1:raise FalhaColeta('Empresa do banco não encontrada ou ambígua no seletor; revisar análise inicial')
            if doc.startswith('***'):confirmar_documento(domain,c['id'],matches[0].inner_text())
            self.etapa_coleta='AFD '+start+' a '+end+': consultar registros'
            matches[0].click();p.get_by_role('button',name='Buscar',exact=True).click()
            p.wait_for_function('''()=>{const t=document.querySelector('#mydatatable tbody'),s=document.querySelector('#mydatatable_processing');return !!t&&t.querySelectorAll('tr').length>0&&(!s||getComputedStyle(s).display==='none')}''',timeout=45000)
            q={**plan,'empresa_id':c['id'],'empresa':c['nome'],'caminho':None}
            if 'Nenhum dado encontrado' not in p.locator('#mydatatable tbody').inner_text():
                self.etapa_coleta='AFD '+start+' a '+end+': baixar e validar CSV'
                with p.expect_download(timeout=180000) as w:p.get_by_role('button',name=re.compile('Exportar para CSV')).click()
                raw=stage/('afd_'+c['id']+'_'+start+'_'+end+'.recebido');w.value.save_as(raw);rows=ler_csv(raw)
                if rows and not {'Id','Data*','CPF','PIS','Dispositivo*'}.issubset(rows[0]):raise FalhaColeta('Colunas do relatório AFD não reconhecidas')
                f=raw.with_suffix('.csv');raw.replace(f);q['caminho']=str(f)
            queries.append(q)
        meta=dict(coletado_em=datetime.now(TZ).isoformat(),inicio=min(q['inicio'] for q in queries),fim=max(q['fim'] for q in queries))
        self.checkpoint()
        self.etapa_coleta='validar e gravar a transação no banco'
        try:result=importar_diario(domain,stage/'funcionarios.csv',queries,meta,monitor)
        except Exception as ex:
            from banco_bafini_tec import DadosInvalidos
            if isinstance(ex,DadosInvalidos):raise FalhaColeta(str(ex)) from None
            raise
        self.update(domain+': '+str(result['novas'])+' marcações novas; '+str(result['repetidas'])+' já conhecidas')
        return result

    def abrir_afd_limpo(self):
        # O router Angular não recria a tela quando o hash é o mesmo.
        # Sair e aguardar outra rota evita reaproveitar seleção/resultados antigos.
        p=self.page
        p.goto('https://rhid.com.br/v2/#/list/company',timeout=60000)
        self.aguardar_visivel(p.get_by_role('heading',name='Empresas',exact=True),'AFD: aguardar empresas para reiniciar filtros')
        p.goto('https://rhid.com.br/v2/#/report/afd',timeout=60000)
        self.aguardar_visivel(p.get_by_role('radio',name='Todos',exact=True),'AFD: aguardar formulário de exportação')
        p.get_by_role('radio',name='Todos',exact=True).check()
