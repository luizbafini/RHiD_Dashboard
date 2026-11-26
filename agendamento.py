"""Vários agendamentos locais, sem sobreposição e com migração do formato anterior."""
from pathlib import Path
from datetime import datetime,time
from zoneinfo import ZoneInfo
import json,threading,hashlib,sys,re,uuid
sys.path.insert(0,str(Path(__file__).resolve().parent/'.runtime_python'))
SP=ZoneInfo('America/Sao_Paulo')

class Agenda:
    def __init__(self,path,iniciar,agora=None):
        self.path=Path(path);self.iniciar=iniciar;self.agora=agora or (lambda:datetime.now(SP));self.lock=threading.RLock()
        self.disponivel_desde=self.agora().astimezone(SP)
    def ler(self):
        with self.lock:
            if not self.path.exists():return dict(versao=2,fuso='America/Sao_Paulo',navegador_sem_janela=True,grafico_rede=False,agendamentos=[])
            p=json.loads(self.path.read_text(encoding='utf-8'))
            if 'agendamentos' not in p:
                row={**p,'id':'legado-1','nome':'Agendamento anterior','dias':[]}
                if row.get('_ultima_ocorrencia') and row.get('ultima_disparada_em'):
                    day=row['data'] if row['tipo']=='unico' else datetime.fromisoformat(row['ultima_disparada_em']).astimezone(SP).date().isoformat()
                    row['_ultima_ocorrencia']=hashlib.sha256(json.dumps([row['id'],row['tipo'],day,row['hora'],[]],sort_keys=True).encode()).hexdigest()
                p=dict(versao=2,fuso='America/Sao_Paulo',navegador_sem_janela=True,agendamentos=[row])
            p.setdefault('navegador_sem_janela',True)
            p.setdefault('grafico_rede',False)
            return p
    def salvar(self,value):
        with self.lock:
            old=self.ler();previous={r['id']:r for r in old['agendamentos']}
            rows=value.get('agendamentos')
            if rows is None:
                if len(previous)>1:raise ValueError('Recarregue o painel para editar varios agendamentos')
                rows=[{**value,'id':next(iter(previous),'legado-1')}]
            if not isinstance(rows,list) or len(rows)>100:raise ValueError('Lista de agendamentos invalida')
            result=[];ids=set()
            for index,row in enumerate(rows):
                if not isinstance(row,dict):raise ValueError('Agendamento invalido')
                key=row.get('id') or uuid.uuid4().hex
                if not isinstance(key,str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,80}',key) or key in ids:raise ValueError('Identificador de agendamento invalido')
                ids.add(key)
                if not isinstance(row.get('ativo'),bool):raise ValueError('Ativacao invalida')
                kind=row.get('tipo')
                if kind not in ('unico','diario','semanal'):raise ValueError('Frequencia invalida')
                hour=str(row.get('hora',''));time.fromisoformat(hour)
                if len(hour)!=5:raise ValueError('Informe hora e minuto')
                day=str(row.get('data','')) if kind=='unico' else ''
                if kind=='unico':
                    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',day):raise ValueError('Data invalida')
                    datetime.strptime(day,'%Y-%m-%d')
                days=row.get('dias',[]) if kind=='semanal' else []
                if not isinstance(days,list) or not days and kind=='semanal' or any(type(d)!=int or not 0<=d<=6 for d in days):raise ValueError('Selecione os dias da semana')
                p=dict(id=key,nome=str(row.get('nome') or 'Agendamento '+str(index+1))[:80],ativo=row['ativo'],tipo=kind,hora=hour,data=day,dias=sorted(set(days)))
                for k,v in previous.get(key,{}).items():
                    if k.startswith('_') or k in ('ultima_disparada_em','ultimo_resultado'):p[k]=v
                oldrule=previous.get(key,{})
                fields=('ativo','tipo','hora','data','dias')
                changed=any(p.get(k)!=oldrule.get(k) for k in fields)
                if changed or '_vigente_desde' not in p:
                    p['_vigente_desde']=self.agora().astimezone(SP).isoformat()
                    p.pop('_pendente',None)
                if changed and p['ativo'] and kind=='unico' and datetime.fromisoformat(day+'T'+hour).replace(tzinfo=SP)<=self.agora().astimezone(SP):
                    raise ValueError('A data e hora da execução única devem estar no futuro')
                result.append(p)
            hidden=value.get('navegador_sem_janela',old.get('navegador_sem_janela',True))
            if not isinstance(hidden,bool):raise ValueError('Modo do navegador inválido')
            network=value.get('grafico_rede',old.get('grafico_rede',False))
            if not isinstance(network,bool):raise ValueError('Opção de gráfico em rede inválida')
            config=dict(versao=2,fuso='America/Sao_Paulo',navegador_sem_janela=hidden,grafico_rede=network,agendamentos=result);self._gravar(config);return config
    def _gravar(self,p):
        self.path.parent.mkdir(parents=True,exist_ok=True);temp=self.path.with_suffix('.tmp');temp.write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding='utf-8');temp.replace(self.path)
    def ocorrencia(self,p,now=None):
        if not p.get('ativo'):return None
        now=(now or self.agora()).astimezone(SP)
        if p['tipo']=='semanal' and now.weekday() not in p.get('dias',[]):return None
        day=p['data'] if p['tipo']=='unico' else now.date().isoformat()
        due=datetime.fromisoformat(day+'T'+p['hora']).replace(tzinfo=SP)
        if due<self.disponivel_desde:return None
        if p.get('_vigente_desde') and due<=datetime.fromisoformat(p['_vigente_desde']).astimezone(SP):return None
        if (now-due).total_seconds()>60:return None
        if due>now:return None
        token=hashlib.sha256(json.dumps([p.get('id'),p['tipo'],day,p['hora'],p.get('dias',[])],sort_keys=True).encode()).hexdigest()
        return None if p.get('_ultima_ocorrencia')==token else token
    def verificar(self):
        with self.lock:
            config=self.ler();due=[(p,self.ocorrencia(p)) for p in config['agendamentos']];due=[(p,t) for p,t in due if t]
            if not due:return False
            ok,_=self.iniciar()
            if not ok:
                for p,token in due:
                    p['_ultima_ocorrencia']=token;p['ultimo_resultado']='nao_executada_coleta_em_andamento'
                self._gravar(config);return False
            # Uma coleta atual cobre todos os horarios vencidos/coincidentes.
            for p,token in due:
                p['_anterior_ocorrencia']=p.get('_ultima_ocorrencia');p['_ultima_ocorrencia']=token;p['_pendente']=True;p['ultima_disparada_em']=self.agora().isoformat()
            self._gravar(config);return True
    def concluir(self,result):
        with self.lock:
            config=self.ler()
            for p in config['agendamentos']:
                if p.get('_pendente'):p['_pendente']=False;p['ultimo_resultado']=result
            self._gravar(config)
    def recuperar_pendente(self):
        with self.lock:
            self.disponivel_desde=self.agora().astimezone(SP)
            config=self.ler();changed=False
            for p in config['agendamentos']:
                if p.get('_pendente'):p['_pendente']=False;p['ultimo_resultado']='interrompida';changed=True
            if changed:self._gravar(config)
