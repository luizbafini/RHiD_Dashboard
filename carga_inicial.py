"""Escolha de período e execução retomável da primeira carga, sem API RHiD."""
from datetime import date,timedelta
from calendar import monthrange
ETAPA_CARGA='iniciar o passo 05'
BOT_CARGA=None
class CargaParcial(RuntimeError):pass

def tres_meses_antes(today):
    year,month=divmod(today.year*12+today.month-1-3,12);month+=1
    return date(year,month,min(today.day,monthrange(year,month)[1]))

def validar_inicio(value,today):
    try:result=date.fromisoformat(value)
    except ValueError:raise ValueError('Informe a data no formato AAAA-MM-DD.') from None
    if result>today:raise ValueError('A data inicial não pode ser futura.')
    return result

def intervalos(start,end,days=31):
    start=date.fromisoformat(start);end=date.fromisoformat(end)
    if start>end or days<1:raise ValueError('Intervalo inválido')
    while start<=end:
        stop=min(end,start+timedelta(days=days-1))
        yield start.isoformat(),stop.isoformat()
        start=stop+timedelta(days=1)

def estado():
    from postgres_local import conectar
    with conectar() as db:
        row=db.execute("SELECT dados FROM configuracao WHERE chave='carga_inicial'").fetchone()
        if not row:return None
        config=row[0]
        pending=[r[0] for r in db.execute("""SELECT d.dominio FROM dominios d
          WHERE d.dados->>'status_rhid'='Ativo' AND coalesce(d.dados->>'na_carteira','true')='true'
          AND (NOT EXISTS(SELECT 1 FROM empresas e WHERE e.dominio=d.dominio AND e.presente)
          OR EXISTS(SELECT 1 FROM empresas e LEFT JOIN cobertura_coletas c ON c.dominio=e.dominio AND c.empresa_id=e.id
            WHERE e.dominio=d.dominio AND e.presente AND (c.primeiro_inicio IS NULL OR c.primeiro_inicio>%s OR c.ultimo_fim<%s)))
          ORDER BY d.dominio""",(config['inicio'],config['fim']))]
    return {**config,'pendentes':pending}

def executar_cliente(bot,domain,stage,inicial=False,wait=None):
    from playwright.sync_api import TimeoutError as TimeoutNavegador
    from psycopg import OperationalError
    import time
    wait=wait or time.sleep
    for attempt in range(3):
        bot.checkpoint()
        try:
            bot.diagnostico_tela=None
            bot.etapa_coleta='cadastro de empresas e equipamentos' if inicial else 'iniciar atualização diária'
            if inicial:bot.cadastro(domain,stage)
            return bot.dados(domain,stage)
        except (TimeoutNavegador,OperationalError):
            if attempt==2:raise
            seconds=(10,30)[attempt]
            bot.update(domain+': resposta temporariamente indisponível. Nova tentativa '+str(attempt+2)+'/3 em '+str(seconds)+' segundos.')
            for _ in range(seconds):bot.checkpoint();wait(1)
            screen=getattr(bot,'diagnostico_tela',None) or {}
            if screen.get('rota')=='/login' and screen.get('formulario_email') is False and screen.get('formulario_senha') is False:
                recover=getattr(bot,'reiniciar_navegador',None)
                if recover:
                    bot.update(domain+': formulário de login ausente; reiniciando o navegador antes da nova tentativa.')
                    recover()

def concluir(errors):
    from banco_bafini_tec import configurar
    config=estado()
    if config is None:return
    config['concluida']=not errors and not config['pendentes']
    config['erros']=errors
    config.pop('pendentes',None);configurar('carga_inicial',config)
    return config

def atualizar_ao_finalizar():
    """Executa a mesma rotina do botão, com trava e registro de execução."""
    global ETAPA_CARGA
    ETAPA_CARGA='atualização diária após a carga inicial'
    import threading
    import servico_navegador as service
    print('Iniciando automaticamente Atualizar Dados para trazer os registros do dia...',flush=True)
    service.SECRET.update(__import__('acesso_rhid').obter_acesso())
    if not getattr(service,'_CLI_WORKER',None):
        service._CLI_WORKER=threading.Thread(target=service.worker,daemon=True)
        service._CLI_WORKER.start()
    ok,message=service.begin('dados',origem='pos_carga_inicial')
    if not ok:raise RuntimeError('Atualização diária não iniciada: '+message)
    finished=threading.Event()
    def wait():service.JOBS.join();finished.set()
    threading.Thread(target=wait,daemon=True).start();last=None
    while not finished.wait(1):
        snapshot=service.estado_atual();current=snapshot.get('message')
        if current and current!=last:print(current,flush=True);last=current
    result=service.estado_atual()
    print(result.get('message','Atualização encerrada.'),flush=True)
    if result.get('errors') or result.get('cancelada'):
        raise RuntimeError('Histórico preservado, mas a atualização diária ficou parcial. Consulte diagnosticos/coleta_*.json e execute 05 novamente ou Atualizar Dados no painel.')
    print('Histórico e atualização diária concluídos. Abra o painel pelo arquivo 03.',flush=True)

def executar():
    global ETAPA_CARGA,BOT_CARGA
    BOT_CARGA=None;ETAPA_CARGA='conectar ao banco e obter a trava de execução'
    from postgres_local import iniciar,conectar
    iniciar() # Também impede concorrência com o serviço na distribuição híbrida.
    from banco_bafini_tec import empresas,carteira_banco,configurar
    from acesso_rhid import obter_acesso
    from coletor_navegador import ColetorSite,FalhaAutenticacao,FalhaNavegacaoLogin
    from gestao_downloads import preparar,TEMP,limpar_pasta
    from psycopg.types.json import Jsonb
    with conectar() as db:
        row=db.execute("SELECT dados FROM configuracao WHERE chave='carga_inicial'").fetchone()
    if not row:raise RuntimeError('Execute primeiro o configurador da instalação nova.')
    config=row[0]
    if config.get('concluida'):
        print('Carga inicial já concluída; executando a atualização diária automaticamente.')
        atualizar_ao_finalizar();return
    ETAPA_CARGA='abrir as credenciais protegidas'
    secret=obter_acesso()
    ETAPA_CARGA='preparar a pasta temporária'
    preparar()
    ETAPA_CARGA='iniciar o navegador'
    bot=ColetorSite(secret,print,headless=True);BOT_CARGA=bot;errors=[]
    try:
        ETAPA_CARGA='conferir os clientes ativos na revenda'
        bot.etapa_coleta=ETAPA_CARGA
        bot.diagnostico_revenda()
        ETAPA_CARGA='obter as empresas disponíveis no RHiD'
        available=bot.login()
        ETAPA_CARGA='identificar clientes com histórico pendente'
        pending_domains=set(estado()['pendentes'])
        for customer in carteira_banco():
            domain=customer['Domínio']
            if domain not in pending_domains:print(domain+': carga já confirmada; preservada.');continue
            if domain not in available:errors.append({'dominio':domain,'motivo':'Domínio indisponível neste acesso'});continue
            stage=TEMP/'inicial'/domain;stage.mkdir(parents=True,exist_ok=True)
            ETAPA_CARGA='coletar o histórico de '+domain
            try:
                executar_cliente(bot,domain,stage,inicial=True)
            except FalhaAutenticacao:
                errors.append({'dominio':domain,'motivo':'Acesso recusado; tentativas interrompidas'});break
            except FalhaNavegacaoLogin:
                raise
            except Exception as ex:
                from diagnostico_coleta import registrar
                phase=getattr(bot,'etapa_coleta',None);report=registrar(domain,ex,phase,getattr(bot,'diagnostico_tela',None))
                errors.append({'dominio':domain,'motivo':'Falha de coleta/validação; execute novamente para retomar','tipo':type(ex).__name__,'etapa':phase,'relatorio':report})
                print(domain+': falha ('+type(ex).__name__+') em '+str(phase)+'. Relatório: '+report)
        ETAPA_CARGA='verificar a conclusão da carga histórica'
        result=concluir(errors)
        if not result['concluida']:raise CargaParcial('Carga parcial: '+str(len(errors))+(' empresa com falha.' if len(errors)==1 else ' empresas com falha.')+' Os demais foram preservados. Execute 05 novamente para retomar os pendentes.')
        limpar_pasta(TEMP)
    except FalhaNavegacaoLogin as ex:
        ETAPA_CARGA=bot.etapa_coleta
        print(str(ex),flush=True)
        raise
    except Exception:
        if not getattr(bot,'diagnostico_tela',None):
            try:bot.diagnostico_tela=bot.estado_estrutural()
            except Exception:pass
        raise
    finally:bot.close()
    ETAPA_CARGA='consolidar o painel após a carga histórica'
    from servico_navegador import preparar_abertura
    preparar_abertura();atualizar_ao_finalizar()

def main():
    print('Passo 05 — diagnóstico global V4.0',flush=True)
    try:executar();return 0
    except KeyboardInterrupt:
        print('Interrompido. Execute novamente para retomar os clientes pendentes.');return 1
    except Exception as ex:
        from diagnostico_coleta import registrar
        phase=ETAPA_CARGA
        if BOT_CARGA is not None and 'revenda' in phase:phase=getattr(BOT_CARGA,'etapa_coleta',phase)
        report=registrar('execucao_05',ex,phase,getattr(BOT_CARGA,'diagnostico_tela',None))
        print('Passo 05 interrompido na etapa: '+phase+' ('+type(ex).__name__+').',flush=True)
        print('Relatório técnico sem credenciais: '+report,flush=True)
        if isinstance(ex,CargaParcial):print(str(ex),flush=True)
        print('Os dados confirmados anteriormente foram preservados. Não refaça o 02 nem exclua o banco.',flush=True)
        return 1

if __name__=='__main__':raise SystemExit(main())
