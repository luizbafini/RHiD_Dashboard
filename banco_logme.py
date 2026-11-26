"""Persistência transacional de cadastros, marcações e coletas do site RHiD."""
from pathlib import Path
from datetime import date,datetime,timedelta,timezone
from collections import defaultdict
import csv,json,hashlib,re,unicodedata
from apresentacao import texto,normalizar
from postgres_local import conectar,ROOT
from psycopg.types.json import Jsonb
TZ=timezone(timedelta(hours=-3))
ATIVO=ROOT/'.postgresql/ativo.json'

class DadosInvalidos(Exception):pass
class ConflitoMarcacao(DadosInvalidos):
    def __init__(self,domain,key,old,new):self.domain,self.key,self.old,self.new=domain,key,old,new

def norm(s):return ' '.join(unicodedata.normalize('NFKD',texto(s)).encode('ascii','ignore').decode().upper().split())
def num(s):return re.sub(r'\D','',str(s or '')).lstrip('0')
def mask(s):return '***'+str(s)[-3:] if num(s) else 'Não informado'
def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,default=str).encode()).hexdigest()
def read(p):
    b=Path(p).read_bytes()
    if b.startswith(b'%PDF'):raise DadosInvalidos('PDF real não é relatório CSV')
    try:s=b.decode('utf-8-sig')
    except UnicodeDecodeError:s=b.decode('cp1252')
    return list(csv.DictReader(s.splitlines(),delimiter=';'))

def esquema():
    with conectar() as db:db.execute((ROOT/'esquema_postgresql.sql').read_text(encoding='utf-8'))

def historico(db,domain,entity,key,stamp,payload):
    db.execute('INSERT INTO cadastro_historico(dominio,entidade,chave,observado_em,dados) VALUES(%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING',(domain,entity,key,stamp,Jsonb(payload)))

def configurar(key,payload):
    with conectar() as db:db.execute('INSERT INTO configuracao VALUES(%s,%s) ON CONFLICT(chave) DO UPDATE SET dados=excluded.dados',(key,Jsonb(payload)))

def diagnostico_rhid(value):
    return dict(conferido_em=value.get('conferido_em'),fonte=value.get('fonte','Status RHiD conferido na revenda'),clientes=[{k:r[k] for k in ('dominio','nome','status_rhid','acoes_rhid') if k in r} for r in value.get('clientes',[])])

def aplicar_escopo_rhid():
    """Atualiza elegibilidade sem apagar o histórico dos antigos clientes."""
    with conectar() as db:
        row=db.execute("SELECT dados FROM configuracao WHERE chave='diagnostico'").fetchone()
        diag=diagnostico_rhid(row[0] if row else {})
        statuses={r['dominio']:r.get('status_rhid') for r in diag['clientes']}
        for domain,old in db.execute('SELECT dominio,dados FROM dominios').fetchall():
            p={**old,'status_rhid':statuses.get(domain) or old.get('status_rhid','Não confirmado')}
            p.pop('status_idsecure',None)
            if p!=old:db.execute('UPDATE dominios SET dados=%s WHERE dominio=%s',(Jsonb(p),domain))
        diag['clientes']=[r for r in diag['clientes'] if r.get('status_rhid')=='Ativo']
        db.execute("INSERT INTO configuracao VALUES('diagnostico',%s) ON CONFLICT(chave) DO UPDATE SET dados=excluded.dados",(Jsonb(diag),))

def importar_catalogo(data,diagnosis):
    inv_path=ROOT/'entregas/inventario_rep_manual.json'
    inventory={c['dominio']:c for c in json.loads(inv_path.read_text(encoding='utf-8'))['clientes']} if inv_path.exists() else {}
    diagnosis=diagnostico_rhid(diagnosis or {});statuses={r['dominio']:r.get('status_rhid') for r in diagnosis['clientes']}
    with conectar() as db:
        for c in data['clientes']:
            payload={k:v for k,v in c.items() if k not in ('empresas','equipamentos','coleta_ponto','referencia','erro_validacao')}
            payload.pop('status_idsecure',None);payload['status_rhid']=statuses.get(c['dominio']) or c.get('status_rhid','Não confirmado')
            for k in ('rep_fisico','modalidade','data_conferencia_cadastro'):
                if k in inventory.get(c['dominio'],{}):payload[k]=inventory[c['dominio']][k]
            db.execute('INSERT INTO dominios VALUES(%s,%s) ON CONFLICT(dominio) DO UPDATE SET dados=excluded.dados',(c['dominio'],Jsonb(payload)))
        db.execute("INSERT INTO configuracao VALUES('diagnostico',%s) ON CONFLICT(chave) DO UPDATE SET dados=excluded.dados",(Jsonb(diagnosis),))

def empresas(domain):
    with conectar() as db:return [r[0] for r in db.execute("SELECT e.dados FROM empresas e JOIN dominios d ON d.dominio=e.dominio WHERE e.dominio=%s AND e.presente AND d.dados->>'status_rhid'='Ativo' ORDER BY e.id",(domain,))]

def atualizar_carteira(rows,diagnosis,fonte='Status RHiD conferido na revenda'):
    diagnosis=diagnostico_rhid({'clientes':diagnosis})['clientes']
    status={c['dominio']:c for c in diagnosis}
    with conectar() as db:
        db.execute("UPDATE dominios SET dados=jsonb_set(dados,'{na_carteira}','false')")
        for c in rows:
            domain=c['Domínio'];old=db.execute('SELECT dados FROM dominios WHERE dominio=%s',(domain,)).fetchone()
            p=old[0] if old else dict(dominio=domain,inventario='Não verificado')
            p.update(nome=c['Nome'],na_carteira=True,status_rhid=status.get(domain,{}).get('status_rhid','Não confirmado'))
            s=status.get(domain,{}).get('status_rhid','')
            if s=='Inativo' or s.startswith('Sem cadastro'):p['inventario']='Não disponível neste acesso'
            db.execute('INSERT INTO dominios VALUES(%s,%s) ON CONFLICT(dominio) DO UPDATE SET dados=excluded.dados',(domain,Jsonb(p)))
        db.execute("INSERT INTO configuracao VALUES('diagnostico',%s) ON CONFLICT(chave) DO UPDATE SET dados=excluded.dados",(Jsonb({'conferido_em':datetime.now(TZ).isoformat(),'clientes':[r for r in diagnosis if r.get('status_rhid')=='Ativo'],'fonte':fonte}),))

def carteira_banco():
    with conectar() as db:return [{'Domínio':d,'Nome':p['nome']} for d,p in db.execute("SELECT dominio,dados FROM dominios WHERE coalesce(dados->>'na_carteira','true')='true' AND dados->>'status_rhid'='Ativo' ORDER BY dominio")]

def retomou_comunicacao(domain,monitor):
    with conectar() as db:old=[r[0] for r in db.execute('SELECT dados FROM equipamentos WHERE dominio=%s AND presente',(domain,))]
    for p in old:
        for m in monitor:
            v=m['campos'];icons=m.get('indicadores_status',[])
            if len(v)>=10 and v[1]==p.get('serial') and str(p.get('status','')).startswith('Offline') and v[8]!='Desativado' and any('green' in icon for icon in icons):return True
    return False

def ultima_referencia(domain):
    with conectar() as db:
        row=db.execute("SELECT max(fim) FROM coletas WHERE dominio=%s AND tipo='dados'",(domain,)).fetchone()
        return row[0].isoformat() if row[0] else None

def importar_cadastro(domain,rows,models,stamp):
    with conectar() as db:
        previous=db.execute('SELECT dados FROM dominios WHERE dominio=%s',(domain,)).fetchone()
        if not previous:raise DadosInvalidos('Domínio não cadastrado na carteira')
        if previous[0].get('status_rhid')!='Ativo':raise DadosInvalidos('Cliente fora do escopo: Status RHiD não está ativo')
        db.execute('UPDATE empresas SET presente=false WHERE dominio=%s',(domain,))
        byname=defaultdict(set);aliases=defaultdict(set)
        for n,r in enumerate(rows):
            raw=re.sub(r'\D','',r['CNPJ']);key=hashlib.sha256((raw or (r['Razão Social']+'|'+str(n))).encode()).hexdigest()[:20]
            p=dict(id=key,nome=texto(r['Razão Social']),fantasia=texto(r['Fantasia']),documento=raw)
            byname[norm(p['nome'])].add(key)
            for name in (p['nome'],p['fantasia']):aliases[norm(name)].add(key)
            db.execute('INSERT INTO empresas VALUES(%s,%s,%s,true,%s) ON CONFLICT(dominio,id) DO UPDATE SET nome_normalizado=excluded.nome_normalizado,presente=true,dados=excluded.dados',(domain,key,norm(p['nome']),Jsonb(p)))
            historico(db,domain,'empresa',key,stamp,p)
        db.execute('UPDATE equipamentos SET presente=false WHERE dominio=%s',(domain,))
        for e in models:
            label=norm(e.get('empresa'))
            ids=(byname[label] or aliases[label]) if label else set()
            company=next(iter(ids)) if len(ids)==1 else None
            p={**e,'empresa_id':company,'coletado_em':stamp}
            p['ultima_conexao']=p.get('ultima_conexao',p.get('ultima_conexao_idcloud'))
            db.execute('INSERT INTO equipamentos VALUES(%s,%s,%s,true,%s) ON CONFLICT(dominio,id) DO UPDATE SET empresa_id=excluded.empresa_id,presente=true,dados=excluded.dados',(domain,str(e['id']),company,Jsonb(p)))
            historico(db,domain,'equipamento',str(e['id']),stamp,p)
        payload=previous[0];payload['inventario']='Conferido no site';payload['conferido_em']=stamp
        payload['rep_fisico']='Sim' if any(any(x in e['modelo'] for x in ('REP-C','REP-A','iDClass')) for e in models) else 'Coletor físico REP-P' if any('Coletor' in e['modelo'] for e in models) else 'Não cadastrado' if not models else 'Modelo a verificar'
        db.execute('UPDATE dominios SET dados=%s WHERE dominio=%s',(Jsonb(payload),domain))
        k=digest([domain,'cadastro',stamp,rows and [r['Razão Social'] for r in rows],models])
        db.execute("INSERT INTO coletas(dominio,tipo,chave,observado_em,completa,dados) VALUES(%s,'cadastro',%s,%s,false,%s) ON CONFLICT(chave) DO NOTHING",(domain,k,stamp,Jsonb({'empresas':len(rows),'equipamentos':len(models)})))

def planejar(domain,end=None,force=False,reconnected=False):
    end=end or datetime.now(TZ).date();floor=end-timedelta(days=59)
    with conectar() as db:
        rows=db.execute('SELECT e.id,c.ultimo_fim,c.ultima_completa FROM empresas e LEFT JOIN cobertura_coletas c ON c.dominio=e.dominio AND c.empresa_id=e.id WHERE e.dominio=%s AND e.presente',(domain,)).fetchall()
        initial=db.execute("SELECT dados FROM configuracao WHERE chave='carga_inicial'").fetchone()
    plans={}
    for key,last,full in rows:
        complete=force or reconnected or last is None or full is None or (end-full).days>=7
        start=floor if complete else max(floor,min(end-timedelta(days=3),last-timedelta(days=3)))
        if last is None and initial:
            start=date.fromisoformat(initial[0]['inicio'])
            if start>end:raise DadosInvalidos('Início da carga está depois da data da coleta')
        plans[key]={'inicio':start.isoformat(),'fim':end.isoformat(),'completa':complete,'motivo':'inicial/reconciliação/retorno de comunicação' if complete else 'incremental com sobreposição e cobertura da interrupção'}
    return plans

def confirmar_documento(domain,company,text):
    """Recupera documento da opção de empresa, validando a chave já cadastrada."""
    candidates=re.findall(r'\b\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}\b|\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b',text)
    for value in candidates:
        raw=re.sub(r'\D','',value)
        if hashlib.sha256(raw.encode()).hexdigest()[:20]!=company:continue
        with conectar() as db:
            row=db.execute('SELECT dados FROM empresas WHERE dominio=%s AND id=%s',(domain,company)).fetchone()
            if row:
                p=row[0];p['documento']=raw
                db.execute('UPDATE empresas SET dados=%s WHERE dominio=%s AND id=%s',(Jsonb(p),domain,company))
                historico(db,domain,'empresa',company,datetime.now(TZ).isoformat(),p)
        return True
    return False

def importar_diario(domain,people_file,queries,meta,monitor=None):
    people=read(people_file);stamp=meta['coletado_em'];end=meta['fim'];start=meta['inicio']
    try:
        with conectar() as db:
            status=db.execute('SELECT dados FROM dominios WHERE dominio=%s',(domain,)).fetchone()
            if not status or status[0].get('status_rhid')!='Ativo':raise DadosInvalidos('Cliente fora do escopo: Status RHiD não está ativo')
            companies={r[0]:r[1] for r in db.execute('SELECT id,dados FROM empresas WHERE dominio=%s AND presente',(domain,))}
            names=defaultdict(set)
            for k,c in companies.items():names[norm(c['nome'])].add(k)
            persons={};cpf=defaultdict(set);pis=defaultdict(set)
            for p in people:
                pid=p['id_funcionario'];ids=names[norm(p['Empresa'])]
                if len(ids)!=1:raise DadosInvalidos('Empresa do funcionário sem vínculo único; refazer análise inicial')
                clean=dict(id=pid,nome=p['Nome'],departamento=p['Departamento'],cpf=mask(p['CPF']),pis=mask(p['PIS']),empresa_id=next(iter(ids)),ativo=p['Ativo']=='1')
                if pid in persons and persons[pid]!=clean:raise DadosInvalidos('ID de funcionário repetido com dados divergentes')
                persons[pid]=clean
                if num(p['CPF']):cpf[num(p['CPF'])].add(pid)
                if num(p['PIS']):pis[num(p['PIS'])].add(pid)
            incoming={};exports=[];scopes=set()
            for q in queries:
                cid=q.get('empresa_id')
                if not cid:
                    ids=names[norm(q['empresa'])]
                    if len(ids)!=1:raise DadosInvalidos('CNPJ da exportação sem vínculo único')
                    cid=next(iter(ids))
                if cid not in companies:raise DadosInvalidos('Empresa não cadastrada')
                scopes.add(cid);qs=q.get('inicio',start);qe=q.get('fim',end)
                path=Path(q['caminho']) if q.get('caminho') else None
                rows=read(path) if path else []
                exports.append((cid,'afd',hashlib.sha256(path.read_bytes()).hexdigest() if path else digest([cid,qs,qe,'zero']),len(rows)))
                for m in rows:
                    cp=cpf.get(num(m['CPF']),set());ps=pis.get(num(m['PIS']),set())
                    if len(cp)==len(ps)==1 and cp!=ps:raise DadosInvalidos('Conflito entre chaves CPF/PIS; lote preservado para revisão')
                    pid=next(iter(cp)) if len(cp)==1 else next(iter(ps)) if len(ps)==1 else None
                    if pid is None:raise DadosInvalidos('Marcação sem funcionário único')
                    moment=datetime.strptime(m['Data*'],'%d/%m/%Y %H:%M')
                    if not date.fromisoformat(qs)<=moment.date()<=date.fromisoformat(qe):raise DadosInvalidos('Marcação fora do intervalo solicitado')
                    key=m['Id'].strip()
                    if not key:raise DadosInvalidos('Marcação sem identificador')
                    clean=dict(funcionario_id=pid,instante=moment.isoformat(),nsr=m.get('NSR',''),dispositivo=m['Dispositivo*'])
                    if key in incoming and incoming[key]!=clean:raise ConflitoMarcacao(domain,key,incoming[key],clean)
                    incoming[key]=clean
            if scopes!=set(companies):raise DadosInvalidos('Coleta incompleta: nem todas as empresas foram consultadas')
            identity=digest([domain,stamp,sorted(exports),hashlib.sha256(Path(people_file).read_bytes()).hexdigest()])
            existing=db.execute('SELECT id,dados FROM coletas WHERE chave=%s',(identity,)).fetchone()
            if existing:return {**existing[1],'novas':0,'repetidas':existing[1].get('marcacoes_recebidas',0),'reimportacao':True}
            latest=db.execute("SELECT max(observado_em) FROM coletas WHERE dominio=%s AND tipo='dados'",(domain,)).fetchone()[0]
            is_current=latest is None or datetime.fromisoformat(stamp)>=latest
            complete=all(q.get('completa',(date.fromisoformat(q.get('fim',end))-date.fromisoformat(q.get('inicio',start))).days>=59) for q in queries)
            row=db.execute("INSERT INTO coletas(dominio,tipo,chave,observado_em,inicio,fim,completa,dados) VALUES(%s,'dados',%s,%s,%s,%s,%s,%s) RETURNING id",(domain,identity,stamp,start,end,complete,Jsonb({'etapa':'validando'}))).fetchone();batch=row[0]
            if is_current:db.execute('UPDATE funcionarios SET presente=false WHERE dominio=%s',(domain,))
            with db.cursor() as cur:
                action='DO UPDATE SET empresa_id=excluded.empresa_id,ativo=excluded.ativo,presente=true,dados=excluded.dados' if is_current else 'DO NOTHING'
                cur.executemany('INSERT INTO funcionarios VALUES(%s,%s,%s,%s,true,%s) ON CONFLICT(dominio,id) '+action,[(domain,k,p['empresa_id'],p['ativo'],Jsonb(p)) for k,p in persons.items()])
                cur.executemany("INSERT INTO cadastro_historico(dominio,entidade,chave,observado_em,dados) VALUES(%s,'funcionario',%s,%s,%s) ON CONFLICT DO NOTHING",[(domain,k,stamp,Jsonb(p)) for k,p in persons.items()])
            old={r[0]:(r[1],r[2]) for r in db.execute('SELECT id,impressao,dados FROM marcacoes WHERE dominio=%s AND id=ANY(%s)',(domain,list(incoming)))} if incoming else {}
            for key,p in incoming.items():
                if key in old and old[key][0]!=digest(p):raise ConflitoMarcacao(domain,key,old[key][1],p)
            with db.cursor() as cur:
                cur.executemany('INSERT INTO marcacoes VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT(dominio,id) DO UPDATE SET ultima_coleta=excluded.ultima_coleta',[(domain,k,p['funcionario_id'],p['instante'],p['nsr'],p['dispositivo'],digest(p),Jsonb(p),batch,batch) for k,p in incoming.items()])
                cur.executemany('INSERT INTO exportacoes(coleta_id,empresa_id,tipo,sha256,registros) VALUES(%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING',[(batch,*x) for x in exports])
            for q in queries:
                cid=q.get('empresa_id') or next(iter(names[norm(q['empresa'])]));qs=q.get('inicio',start);qe=q.get('fim',end)
                full=q.get('completa',(date.fromisoformat(qe)-date.fromisoformat(qs)).days>=59)
                db.execute('INSERT INTO cobertura_coletas VALUES(%s,%s,%s,%s,%s) ON CONFLICT(dominio,empresa_id) DO UPDATE SET primeiro_inicio=LEAST(cobertura_coletas.primeiro_inicio,excluded.primeiro_inicio),ultimo_fim=GREATEST(cobertura_coletas.ultimo_fim,excluded.ultimo_fim),ultima_completa=GREATEST(cobertura_coletas.ultima_completa,excluded.ultima_completa)',(domain,cid,qs,qe,qe if full else None))
            if monitor is not None and is_current:
                for key,p in db.execute('SELECT id,dados FROM equipamentos WHERE dominio=%s AND presente',(domain,)).fetchall():
                    matches=[m for m in monitor if len(m['campos'])>=10 and (m['campos'][1]==p.get('serial') if p.get('serial') else m['campos'][0]==p['nome'])]
                    if len(matches)>1:raise DadosInvalidos('Equipamento ambíguo no monitoramento')
                    if matches:
                        m=matches[0];v=m['campos'];icons=m.get('indicadores_status',[]);color=icons[0] if icons else ''
                        p.update(ultima_conexao=v[4],ultima_sincronizacao=v[5],status='iDCloud desativado' if v[8]=='Desativado' else 'Online' if 'green' in color else 'Offline' if 'red' in color else 'Não informado',pendentes=int(v[6]),autenticacao=v[8],papel=v[9],coletado_em=stamp)
                    else:p.update(status='Não listado no monitoramento atual',coletado_em=stamp)
                    db.execute('UPDATE equipamentos SET dados=%s WHERE dominio=%s AND id=%s',(Jsonb(p),domain,key))
                    db.execute('INSERT INTO monitoramento_historico VALUES(%s,%s,%s,%s,%s)',(batch,domain,key,stamp,Jsonb(p)))
            result=dict(marcacoes_recebidas=len(incoming),novas=len(set(incoming)-set(old)),repetidas=len(set(incoming)&set(old)),funcionarios=len(persons))
            db.execute('UPDATE coletas SET dados=%s WHERE id=%s',(Jsonb(result),batch))
            return result
    except ConflitoMarcacao as ex:
        with conectar() as db:db.execute('INSERT INTO conflitos_marcacao(dominio,marcacao_id,anterior,recebido) VALUES(%s,%s,%s,%s)',(ex.domain,ex.key,Jsonb(ex.old),Jsonb(ex.new)))
        raise DadosInvalidos('Identificador de marcação com conteúdo divergente; revisão necessária. Histórico anterior preservado.') from None

def painel():
    clients=[]
    with conectar() as db:
        diag=db.execute("SELECT dados FROM configuracao WHERE chave='diagnostico'").fetchone()
        for domain,payload in db.execute("SELECT dominio,dados FROM dominios WHERE coalesce(dados->>'na_carteira','true')='true' AND dados->>'status_rhid'='Ativo' ORDER BY dominio").fetchall():
            c={**payload,'dominio':domain,'empresas':[],'equipamentos':[],'coleta_ponto':None,'referencia':None}
            batch=db.execute("SELECT observado_em,inicio,fim FROM coletas WHERE dominio=%s AND tipo='dados' ORDER BY observado_em DESC,id DESC LIMIT 1",(domain,)).fetchone()
            if batch:c.update(coleta_ponto=batch[0].isoformat(),referencia=batch[2].isoformat())
            for key,p in db.execute('SELECT id,dados FROM empresas WHERE dominio=%s AND presente ORDER BY nome_normalizado',(domain,)).fetchall():
                p={**p,'ponto':None}
                coverage=db.execute('SELECT 1 FROM cobertura_coletas WHERE dominio=%s AND empresa_id=%s',(domain,key)).fetchone()
                if batch and coverage:
                    end=batch[2];start=end-timedelta(days=59)
                    active=db.execute('SELECT id,dados FROM funcionarios WHERE dominio=%s AND empresa_id=%s AND ativo AND presente',(domain,key)).fetchall()
                    marks=defaultdict(set)
                    for pid,day in db.execute('SELECT m.funcionario_id,m.instante::date FROM marcacoes m JOIN funcionarios f ON f.dominio=m.dominio AND f.id=m.funcionario_id WHERE m.dominio=%s AND f.empresa_id=%s AND f.ativo AND f.presente AND m.instante::date BETWEEN %s AND %s GROUP BY 1,2',(domain,key,start,end)):marks[pid].add(day)
                    n=len(active);daily=[dict(data=(start+timedelta(days=i)).isoformat(),ativos=n,com=sum(start+timedelta(days=i) in marks[pid] for pid,_ in active)) for i in range(60)]
                    months=sorted({d['data'][:7] for d in daily})
                    monthly=[dict(mes=m,ativos=n,com=sum(any(d.isoformat().startswith(m) for d in marks[pid]) for pid,_ in active)) for m in months]
                    missing=[dict(nome=v['nome'],departamento=v['departamento'],cpf=v['cpf'],pis=v['pis'],ultima=max(marks[pid]).isoformat() if marks[pid] else 'Sem marcação no recorte') for pid,v in active if end not in marks[pid]]
                    p['ponto']=dict(ativos=n,com_hoje=sum(end in marks[pid] for pid,_ in active),com_mes=next(m['com'] for m in monthly if m['mes']==end.isoformat()[:7]),diario=daily,mensal=monthly,sem_marcacao=missing)
                c['empresas'].append(p)
            c['equipamentos']=[r[0] for r in db.execute('SELECT dados FROM equipamentos WHERE dominio=%s AND presente ORDER BY id',(domain,))]
            clients.append(c)
    return normalizar(dict(clientes=clients,fonte='PostgreSQL; importações pelas telas RHiD, sem API de integração',data_atual=datetime.now(TZ).date().isoformat(),diagnostico_acesso=diag[0] if diag else None))

def resumo():
    with conectar() as db:
        return {table:db.execute('SELECT count(*) FROM '+table).fetchone()[0] for table in ['dominios','empresas','equipamentos','funcionarios','marcacoes','coletas','cadastro_historico','conflitos_marcacao']}
