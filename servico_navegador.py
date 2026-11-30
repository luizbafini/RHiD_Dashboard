"""Serviço local dos botões. Credenciais e sessão apenas em memória."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from datetime import datetime,timezone,timedelta
import json,threading,queue,secrets,getpass,sys,re,subprocess,webbrowser,time
from coletor_navegador import ColetorSite,FalhaColeta,FalhaAutenticacao,FalhaNavegacaoLogin,ColetaCancelada,ler_csv,carteira
from gestao_downloads import TEMP,preparar,limpar_pasta,limpar_afd_antigos
from banco_bafini_tec import ATIVO
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'entregas';MAN=ROOT/'dados/manual';PORT=8770;KEY=secrets.token_urlsafe(32);TZ=timezone(timedelta(hours=-3))
SECRET={};LOCK=threading.RLock();JOBS=queue.Queue();STATE={'running':False,'done':0,'total':0,'message':'Serviço pronto','errors':[],'mode':None,'finished':None}
CANCELAR=threading.Event();REINICIAR=None
ULTIMA_EXECUCAO=None
from agendamento import Agenda

def verificar_cancelamento():
    if CANCELAR.is_set():raise ColetaCancelada('Cancelamento solicitado; reiniciando a atualização desde o primeiro cliente.')

def estado_atual():
    with LOCK:
        p=dict(STATE);p['ultima_execucao']=ULTIMA_EXECUCAO
        from grafico_externo import estado as estado_grafico
        p['grafico_rede_estado']=estado_grafico()
        if ATIVO.exists():
            from carga_inicial import estado as estado_carga
            p['carga_inicial']=estado_carga()
        if p.get('running') and p.get('started'):p['decorrido_segundos']=max(0,(datetime.now(TZ)-datetime.fromisoformat(p['started'])).total_seconds())
        return p
def install_runtime():
    for p in [OUT/'dashboard_bafini_tec.html']:
        h=p.read_text(encoding='utf-8');h=re.sub(r'<!--RUNTIME-LOCAL-->[\s\S]*?<!--FIM-RUNTIME-LOCAL-->','',h)
        config='<!--RUNTIME-LOCAL--><script>window.BAFINI_TEC_LOCAL='+json.dumps({'url':f'http://127.0.0.1:{PORT}','key':KEY})+';</script><!--FIM-RUNTIME-LOCAL-->'
        p.write_text(h.replace('<head>','<head>'+config,1),encoding='utf-8')
def update(message):
    with LOCK:STATE['message']=message
def rebuild(daily=False):
    scripts=[['construir_consulta_clientes.py'],['instalar_botoes_auto.py']] if ATIVO.exists() else [['inventario_manual.py'],['base_cadastral_manual.py'],['construir_consulta_clientes.py']+(['--reprocessar-exportacoes-existentes'] if daily else []),['instalar_botoes_auto.py']]
    for args in scripts:
        r=subprocess.run([sys.executable,*args],cwd=ROOT,capture_output=True)
        if r.returncode:raise FalhaColeta('Consolidação não concluída em '+args[0]+'; exportações preservadas para revisão')
    install_runtime()

def preparar_abertura():
    # Reaplica apresentação e controles antes de servir a primeira página; sem coleta.
    if ATIVO.exists():
        from banco_bafini_tec import aplicar_escopo_rhid
        aplicar_escopo_rhid()
    rebuild(False)
def worker():
    while True:
        mode,selected=JOBS.get();bot=None;consolidated=False;inicio=time.monotonic()
        try:
            verificar_cancelamento()
            preparar()
            bot=ColetorSite(SECRET,update,verificar_cancelamento)
            bot.diagnostico_revenda()
            if mode=='diagnostico':domains=[]
            else:
                available=bot.login()
                if ATIVO.exists():
                    from banco_bafini_tec import carteira_banco
                    rows=carteira_banco()
                else:rows=ler_csv(carteira())
                if mode=='inicial':
                    from carga_inicial import estado as estado_carga
                    pending=set(estado_carga()['pendentes'])
                    rows=[c for c in rows if c['Domínio'] in pending]
                    for c in rows:
                        if c['Domínio'] not in available:STATE['errors'].append({'dominio':c['Domínio'],'motivo':'Empresa indisponível neste acesso'})
                domains=[c['Domínio'] for c in rows if c['Domínio'] in available]
                if selected is not None:domains=[d for d in domains if d in selected]
                if mode=='dados_pendentes':
                    today=datetime.now(TZ).date().isoformat()
                    if ATIVO.exists():
                        from banco_bafini_tec import ultima_referencia
                        domains=[d for d in domains if ultima_referencia(d)!=today]
                    else:domains=[d for d in domains if not (MAN/d/'coleta.json').exists() or json.loads((MAN/d/'coleta.json').read_text(encoding='utf-8')).get('fim')!=today]
            with LOCK:STATE['total']=len(domains)
            root=TEMP/'coleta';root.mkdir(parents=True,exist_ok=True)
            for domain in domains:
                verificar_cancelamento()
                stage=root/domain;stage.mkdir()
                try:
                    if mode=='cadastro':bot.cadastro(domain,stage)
                    else:
                        from carga_inicial import executar_cliente
                        executar_cliente(bot,domain,stage,inicial=mode=='inicial')
                except (ColetaCancelada,FalhaNavegacaoLogin):raise
                except Exception as ex:
                    from diagnostico_coleta import registrar
                    registrar(domain,ex,getattr(bot,'etapa_coleta',None),getattr(bot,'diagnostico_tela',None))
                    message=str(ex) if isinstance(ex,FalhaColeta) else 'Falha de navegação ('+type(ex).__name__+'); confira a tela do navegador'
                    with LOCK:STATE['errors'].append({'dominio':domain,'motivo':message})
                    if isinstance(ex,FalhaAutenticacao):
                        with LOCK:STATE['done']+=1;STATE['interrompida_por_login']=True
                        break
                with LOCK:STATE['done']+=1
                (root/'progresso.json').write_text(json.dumps(dict(STATE),ensure_ascii=False,indent=2),encoding='utf-8')
            verificar_cancelamento()
            if mode=='inicial':
                from carga_inicial import concluir
                result=concluir(STATE['errors'])
                if not result['concluida'] and not STATE['errors']:STATE['errors'].append({'dominio':'carga inicial','motivo':'Ainda existem clientes sem cobertura do período; retome a carga.'})
            update('Consolidando resultados');rebuild(mode in ('dados','dados_pendentes'))
            if mode in ('dados','dados_pendentes'):
                checks=json.loads((OUT/'consulta_clientes.json').read_text(encoding='utf-8'))
                for c in checks['clientes']:
                    if c['dominio'] in domains and c.get('erro_validacao'):STATE['errors'].append({'dominio':c['dominio'],'motivo':c['erro_validacao']})
            consolidated=not STATE['errors']
            update('Coleta interrompida por rejeição de acesso no RHiD; corrija o login antes de tentar novamente.' if STATE.get('interrompida_por_login') else 'Concluído; '+str(len(STATE['errors']))+(' empresa com falha.' if len(STATE['errors'])==1 else ' empresas com falha.')+' Dados anteriores preservados quando necessário.')
        except ColetaCancelada as ex:
            with LOCK:STATE['cancelada']=True;STATE['message']=str(ex)
        except Exception as ex:
            from diagnostico_coleta import registrar
            registrar('execucao_servico',ex,getattr(bot,'etapa_coleta','iniciar a rotina'),getattr(bot,'diagnostico_tela',None))
            message=str(ex) if isinstance(ex,FalhaColeta) else 'Falha de execução ('+type(ex).__name__+'); confira o navegador'
            with LOCK:STATE['errors'].append({'dominio':'execução','motivo':message});STATE['message']=message
        finally:
            if bot:
                try:bot.close()
                except Exception:pass
            try:
                if consolidated:
                    count=limpar_pasta(TEMP)+(0 if ATIVO.exists() else limpar_afd_antigos())
                    STATE['limpeza']={'concluida':True,'arquivos_excluidos':count}
                else:STATE['limpeza']={'concluida':False,'motivo':'Temporários preservados até a próxima tentativa; última fonte válida mantida.'}
            except Exception:
                STATE['limpeza']={'concluida':False,'motivo':'Limpeza pendente; arquivos mantidos no projeto.'}
            if ATIVO.exists() and consolidated and mode in ('dados','dados_pendentes','cadastro','inicial'):
                from postgres_local import backup
                try:STATE['backup']=str(backup())
                except Exception:STATE['backup_erro']='Backup não concluído; dados gravados no banco. Verificar armazenamento.'
            if STATE.get('origem')=='agendada':
                try:AGENDA.concluir('cancelada' if STATE.get('cancelada') else 'concluida' if consolidated else 'falha')
                except Exception:STATE['agenda_erro']='Resultado do agendamento pendente de gravação.'
            with LOCK:
                global ULTIMA_EXECUCAO
                STATE['finished']=datetime.now(TZ).isoformat();STATE['duracao_segundos']=round(time.monotonic()-inicio,1)
                if mode in ('dados','dados_pendentes'):
                    from historico_execucoes import resumir
                    ULTIMA_EXECUCAO=resumir(STATE)
            if ATIVO.exists():
                from postgres_local import conectar,backup
                from psycopg.types.json import Jsonb
                try:
                    with conectar() as db:db.execute('INSERT INTO execucoes(iniciado_em,tipo,encerrado_em,dados) VALUES(%s,%s,now(),%s)',(STATE.get('started',STATE['finished']),mode,Jsonb({**STATE,'running':False})))
                except Exception:STATE['message']+=' · Histórico da execução pendente de gravação.'
            with LOCK:
                global REINICIAR
                STATE['running']=False
                (OUT/'ultima_execucao_navegador.json').write_text(json.dumps(dict(STATE),ensure_ascii=False,indent=2),encoding='utf-8');JOBS.task_done()
                pending=REINICIAR;REINICIAR=None
                if pending:begin(pending[0],pending[1],origem='manual')
def begin(mode,selected=None,origem='manual'):
    if mode not in ('dados','dados_pendentes','cadastro','diagnostico','inicial'):return False,'Rotina inválida'
    if mode=='inicial':
        from carga_inicial import estado as estado_carga
        config=estado_carga() if ATIVO.exists() else None
        if not config or config.get('concluida'):return False,'Não há carga inicial pendente.'
    if selected is not None and (not isinstance(selected,list) or len(selected)>100 or not all(isinstance(d,str) and re.fullmatch(r'[A-Za-z0-9_-]+',d) for d in selected)):return False,'Empresas inválidas'
    with LOCK:
        if STATE['running']:return False,'Já existe uma rotina em execução'
        CANCELAR.clear()
        STATE.clear();STATE.update(running=True,done=0,total=0,message='Abrindo navegador separado',errors=[],mode=mode,finished=None,limpeza=None,started=datetime.now(TZ).isoformat(),origem=origem,run_id=secrets.token_hex(12))
    JOBS.put((mode,selected));return True,'Rotina iniciada'

def solicitar_reinicio(expected,mode='dados'):
    global REINICIAR
    if mode not in ('dados','cadastro','inicial'):return False,'Rotina inválida'
    with LOCK:
        if not STATE['running']:return begin(mode,origem='manual')
        if not expected or expected!=STATE.get('run_id'):return False,'A execução mudou; confira a atualização atual antes de decidir.'
        if REINICIAR:return True,'Reinício já solicitado; aguardando a etapa atual.'
        REINICIAR=(mode,None);CANCELAR.set();STATE['cancelamento_solicitado']=True;STATE['message']='Cancelamento solicitado. Aguardando a etapa atual terminar com segurança para iniciar nova atualização.'
        return True,STATE['message']

AGENDA=Agenda(ROOT/'config/agendamento.json',lambda:begin('dados',origem='agendada'))
def acompanhar_agenda():
    while True:
        try:AGENDA.verificar()
        except Exception:
            with LOCK:STATE['agenda_erro']='Não foi possível executar o agendamento; confira a configuração e o serviço.'
        threading.Event().wait(15)
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def permitted(self):return self.headers.get('Host') in (f'127.0.0.1:{PORT}',f'localhost:{PORT}')
    def send(self,value,typ='application/json',status=200):
        b=value.encode();self.send_response(status);self.send_header('Content-Type',typ+'; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff')
        origin=self.headers.get('Origin')
        if origin in ('null',f'http://127.0.0.1:{PORT}',f'http://localhost:{PORT}'):
            self.send_header('Access-Control-Allow-Origin',origin);self.send_header('Vary','Origin')
        self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
    def do_OPTIONS(self):
        if not self.permitted():return self.send('{}',status=403)
        self.send_response(204);self.send_header('Access-Control-Allow-Origin','null' if self.headers.get('Origin')=='null' else f'http://127.0.0.1:{PORT}');self.send_header('Access-Control-Allow-Headers','Content-Type,X-Job-Key');self.send_header('Access-Control-Allow-Methods','GET,POST,OPTIONS');self.end_headers()
    def do_GET(self):
        if not self.permitted():return self.send('{}',status=403)
        if self.path=='/api/status':
            if self.headers.get('X-Job-Key')!=KEY:return self.send('{}',status=403)
            snapshot=estado_atual();snapshot['acesso_protegido']=any((ROOT/'.segredos'/f).exists() for f in ('rhid.dpapi','rhid.enc'))
            return self.send(json.dumps(snapshot,ensure_ascii=False))
        if self.path=='/api/agenda':
            if self.headers.get('X-Job-Key')!=KEY:return self.send('{}',status=403)
            try:return self.send(json.dumps(AGENDA.ler(),ensure_ascii=False))
            except Exception:return self.send(json.dumps({'message':'Configuração de agenda inválida'}),status=400)
        if self.path=='/api/comunicacao':
            from comunicacao_clientes import resumo_comunicacao
            try:return self.send(json.dumps(resumo_comunicacao(),ensure_ascii=False))
            except Exception:return self.send(json.dumps({'message':'Resumo de comunicação indisponível'}),status=503)
        if self.path=='/api/comunicacao/empresas':
            if self.headers.get('X-Job-Key')!=KEY:return self.send('{}',status=403)
            from comunicacao_clientes import empresas_comunicacao
            try:return self.send(json.dumps(empresas_comunicacao(),ensure_ascii=False))
            except Exception:return self.send(json.dumps({'message':'Relação de empresas indisponível'}),status=503)
        if self.path in ('/comunicacao','/comunicacao.html'):
            from comunicacao_clientes import pagina_grafico
            try:return self.send(pagina_grafico(),'text/html')
            except Exception:return self.send('Resumo de comunicação indisponível','text/plain',503)
        if self.path in ('/','/dashboard_bafini_tec.html','/dashboard_logme.html'):return self.send((OUT/'dashboard_bafini_tec.html').read_text(encoding='utf-8'),'text/html')
        return self.send('{}',status=404)
    def do_POST(self):
        if not self.permitted() or self.headers.get('X-Job-Key')!=KEY:return self.send('{}',status=403)
        if self.headers.get('Origin') not in (None,'null',f'http://127.0.0.1:{PORT}',f'http://localhost:{PORT}'):return self.send('{}',status=403)
        if self.path not in ('/api/run','/api/restart','/api/agenda'):return self.send('{}',status=404)
        size=int(self.headers.get('Content-Length','0'))
        if size>65536:return self.send('{}',status=400)
        try:body=json.loads(self.rfile.read(size));mode=body.get('mode');selected=body.get('domains')
        except Exception:return self.send('{}',status=400)
        if self.path=='/api/agenda':
            try:
                config=AGENDA.salvar(body)
                from grafico_externo import configurar as configurar_rede
                config['grafico_rede_estado']=configurar_rede(config.get('grafico_rede',False))
                return self.send(json.dumps(config,ensure_ascii=False))
            except ValueError as ex:return self.send(json.dumps({'message':str(ex)},ensure_ascii=False),status=400)
            except TypeError:return self.send(json.dumps({'message':'Informe tipo, data e horário válidos.'}),status=400)
        ok,msg=solicitar_reinicio(body.get('run_id'),mode or 'dados') if self.path=='/api/restart' else begin(mode,selected)
        self.send(json.dumps({'started':ok,'message':msg,'current':estado_atual()},ensure_ascii=False),status=202 if ok else 409)
if __name__=='__main__':
    if '--abrir' in sys.argv:
        import urllib.request
        try:
            with urllib.request.urlopen(f'http://127.0.0.1:{PORT}/',timeout=2) as response:
                active=b'BAFINI_TEC_LOCAL' in response.read()
            if active:webbrowser.open(f'http://127.0.0.1:{PORT}/');sys.exit(0)
        except (OSError,ValueError):pass
    if ATIVO.exists():
        from postgres_local import iniciar
        iniciar()
        from historico_execucoes import ultima_do_banco
        ULTIMA_EXECUCAO=ultima_do_banco()
    if '--credencial-json' in sys.argv:SECRET.update(json.loads(getpass.getpass('Credenciais em memória (entrada oculta): ')))
    else:
        from acesso_rhid import obter_acesso
        SECRET.update(obter_acesso())
    preparar_abertura()
    AGENDA.recuperar_pendente();threading.Thread(target=worker,daemon=True).start();threading.Thread(target=acompanhar_agenda,daemon=True).start()
    server=ThreadingHTTPServer(('127.0.0.1',PORT),Handler)
    from grafico_externo import configurar as configurar_grafico_rede
    network=configurar_grafico_rede(AGENDA.ler().get('grafico_rede',False))
    print('Gráfico em rede: '+(' | '.join(network['urls']) if network['ativo'] else network['erro'] or 'desativado nas Configurações'),flush=True)
    print(f'Painel automático local: http://127.0.0.1:{PORT}/ — manter esta janela aberta',flush=True)
    if '--abrir' in sys.argv:webbrowser.open(f'http://127.0.0.1:{PORT}/')
    try:server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()
        configurar_grafico_rede(False)
