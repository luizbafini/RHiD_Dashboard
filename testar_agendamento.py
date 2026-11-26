"""Teste da agenda e do reinício serializado, sem acessar o RHiD."""
from pathlib import Path
from datetime import datetime
import tempfile,threading,queue,json
from unittest.mock import patch
from agendamento import Agenda,SP
from apresentacao import texto,data_br
import servico_navegador as s
ROOT=Path(__file__).resolve().parent
assert texto('Empresa &amp; Filial / Cidade&nbsp;Exemplo')=='Empresa & Filial / Cidade Exemplo'
assert data_br('2026-11-18T09:52:21.837576-03:00')=='18/11/2026 - 09:52'
assert data_br('2026-11-18T12:52:21Z')=='18/11/2026 - 09:52'
with tempfile.TemporaryDirectory(prefix='rhid_teste_agenda_') as folder:
    root=Path(folder);now=[datetime(2026,11,18,6,59,tzinfo=SP)];calls=[];busy=[False]
    def start():
        if busy[0]:return False,'ocupado'
        calls.append(now[0]);return True,'iniciado'
    a=Agenda(root/'config.json',start,lambda:now[0]);a.salvar(dict(ativo=True,tipo='diario',hora='07:00',data=''))
    assert not a.verificar()
    now[0]=datetime(2026,11,18,7,0,tzinfo=SP)
    assert a.verificar() and not a.verificar() and len(calls)==1
    a.concluir('concluida');assert not a.verificar()
    now[0]=datetime(2026,11,19,7,0,10,tzinfo=SP);busy[0]=True;assert not a.verificar();busy[0]=False;assert not a.verificar() # Sem fila ao terminar a coleta ativa.
    now[0]=datetime(2026,11,20,7,0,tzinfo=SP);assert a.verificar();a.recuperar_pendente();assert not a.verificar()
    a.concluir('falha');assert not a.verificar()
    a.salvar(dict(ativo=True,tipo='unico',hora='06:30',data='2026-11-21'));assert not a.verificar()
    now[0]=datetime(2026,11,21,6,30,tzinfo=SP);assert a.verificar();a.concluir('concluida');assert not a.verificar()
    a.salvar(dict(ativo=False,tipo='diario',hora='06:00',data=''));assert not a.verificar()
    # Horários passados ao salvar nunca disparam, inclusive com duas regras.
    past=Agenda(root/'passados.json',start,lambda:now[0]);past.salvar({'agendamentos':[dict(id='passado1',ativo=True,tipo='diario',hora='05:00',data='',dias=[]),dict(id='passado2',ativo=True,tipo='diario',hora='06:00',data='',dias=[])]});assert not past.verificar()
    # Vários horários independentes, coincidências agrupadas e frequência semanal.
    now[0]=datetime(2026,11,18,6,59,tzinfo=SP);multi=[]
    m=Agenda(root/'multi.json',lambda:(multi.append(now[0]) or True,'iniciado'),lambda:now[0])
    rules=[dict(id='manha',nome='Manhã',ativo=True,tipo='diario',hora='07:00',data='',dias=[]),dict(id='tambem_manha',nome='Outra regra',ativo=True,tipo='diario',hora='07:00',data='',dias=[]),dict(id='tarde',nome='Tarde',ativo=True,tipo='semanal',hora='12:00',data='',dias=[2])]
    m.salvar({'agendamentos':rules});now[0]=datetime(2026,11,18,7,0,tzinfo=SP);assert m.verificar() and len(multi)==1;assert not m.verificar();m.concluir('concluida')
    now[0]=datetime(2026,11,18,12,0,tzinfo=SP);assert m.verificar() and len(multi)==2;m.concluir('concluida')
    m.salvar({'agendamentos':rules});assert not m.verificar() # Salvar não reinicia as ocorrências concluídas.
    now[0]=datetime(2026,11,19,7,0,tzinfo=SP);assert m.verificar() and len(multi)==3;m.concluir('concluida');now[0]=datetime(2026,11,19,12,0,tzinfo=SP);assert not m.verificar()
    assert m.ler()['agendamentos'][2]['ultima_disparada_em'].startswith('2026-11-18') # Quinta não dispara regra de quarta.
    m.salvar({'agendamentos':[]});assert not m.verificar()
    legacy=root/'legado.json';legacy.write_text(json.dumps(dict(ativo=True,tipo='diario',hora='07:00',data='',_ultima_ocorrencia='formato-antigo',ultima_disparada_em='2026-11-18T07:00:00-03:00')),encoding='utf-8')
    migrated=Agenda(legacy,lambda:(True,'ok'),lambda:datetime(2026,11,18,8,0,tzinfo=SP));assert not migrated.verificar();assert migrated.ler()['agendamentos'][0]['hora']=='07:00'

    events=[];bots=[];done=threading.Event()
    class StopWorker(BaseException):pass
    class Jobs(queue.Queue):
        def get(self,*args,**kwargs):
            if len([e for e in events if e[0]=='close'])==2:raise StopWorker()
            return super().get(*args,**kwargs)
    jobs=Jobs()
    class FakeBot:
        def __init__(self,secret,update,cancel):self.n=len(bots)+1;bots.append(self)
        def checkpoint(self):s.verificar_cancelamento()
        def update(self,*_):pass
        def diagnostico_revenda(self):pass
        def login(self):return ['a','b']
        def dados(self,domain,stage):
            events.append(('dados',self.n,domain))
            if self.n==1:
                assert not s.solicitar_reinicio('execucao_antiga')[0]
                assert s.solicitar_reinicio(s.STATE['run_id'])[0]
                s.verificar_cancelamento()
        def close(self):events.append(('close',self.n))
    def prepare():
        s.TEMP=root/('job'+str(len(bots)));s.TEMP.mkdir(exist_ok=True)
    out=root/'out';out.mkdir();(out/'consulta_clientes.json').write_text('{"clientes":[]}',encoding='utf-8')
    def worker():
        try:s.worker()
        except StopWorker:done.set()
    with patch.object(s,'JOBS',jobs),patch.object(s,'ATIVO',root/'inexistente'),patch.object(s,'OUT',out),patch.object(s,'ColetorSite',FakeBot),patch.object(s,'preparar',prepare),patch.object(s,'rebuild',lambda *_:None),patch.object(s,'ler_csv',lambda *_:[{'Domínio':'a'},{'Domínio':'b'}]),patch.object(s,'limpar_pasta',lambda *_:0),patch.object(s,'limpar_afd_antigos',lambda:0),patch.object(s.AGENDA,'concluir',lambda *_:None):
        s.STATE.clear();s.STATE.update(running=False);s.REINICIAR=None;s.CANCELAR.clear()
        assert s.begin('dados',origem='agendada')[0]
        threading.Thread(target=worker,daemon=True).start();assert done.wait(8),'Reinício travou'
        assert events==[('dados',1,'a'),('close',1),('dados',2,'a'),('dados',2,'b'),('close',2)],events
        assert not s.STATE['running'] and s.STATE['done']==2 and not s.STATE['errors']
        assert jobs.unfinished_tasks==0
print(json.dumps({'entidades_e_datas':'ok','agenda_unica_diaria_recuperacao':'ok','sem_repeticao_em_falha':'ok','reinicio_desde_primeiro_cliente':'ok','navegadores_sem_sobreposicao':'ok','execucao_antiga_nao_cancela_nova':'ok'},ensure_ascii=True))
