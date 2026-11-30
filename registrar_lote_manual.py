from pathlib import Path
import json,csv,shutil,sys,re
ROOT=Path(__file__).resolve().parent;DOWNLOAD=Path.home()/'Downloads'
source=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'lote_cadastro_site.json'
for item in json.loads(source.read_text(encoding='utf-8')):
    dom=item['dominio'];assert re.fullmatch(r'[a-zA-Z0-9_-]+',dom)
    folder=ROOT/'dados/manual'/dom;folder.mkdir(exist_ok=True,parents=True)
    arquivos={}
    for kind in ('empresas','equipamentos'):
        name=item.get(kind) or item['arquivos'][kind]
        src=Path(name) if Path(name).is_absolute() else DOWNLOAD/name
        assert src.is_file()
        arquivos[kind]=src
    rows=list(csv.DictReader(arquivos['equipamentos'].read_text(encoding='utf-8-sig').splitlines(),delimiter=';'))
    assert len(rows)==len(item['modelos']),f'{dom}: modelos e CSV divergem'
    models=[]
    for n,m in enumerate(item['modelos']):
        desc=' '.join(m.get('descricao','').split())
        name=re.search(r'Equipamento:\s*(.*?)\s*IP:',desc)
        name=m.get('nome') or (name[1] if name else rows[n]['Equipamento'])
        matches=[r for r in item['monitoramento'] if r['campos'][0]==name]
        assert len(matches)<=1,f'{dom}: nome de equipamento ambíguo'
        if matches:
            monitor=matches[0];v=monitor['campos'];icons=monitor.get('indicadores_status',monitor['indicadores'][:1] if len(monitor['indicadores'])>=2 or v[8]=='Desativado' else []);color=icons[0] if icons else '';status='iDCloud desativado' if v[8]=='Desativado' else 'Online' if 'green' in color else 'Offline' if 'red' in color else 'Não informado'
            models.append(dict(id=m['id'],nome=name,modelo=m['modelo'],serial=v[1],empresa=v[2],ultima_comunicacao_cadastro=m['ultima_comunicacao_cadastro'],ultima_conexao=v[4],ultima_sincronizacao=v[5],status=status,pendentes=int(v[6]),autenticacao=v[8],papel=v[9]))
        else:
            models.append(dict(id=m['id'],nome=name,modelo=m['modelo'],serial=m.get('serial','Não informado pelo monitoramento'),ultima_comunicacao_cadastro=m['ultima_comunicacao_cadastro'],ultima_conexao='Não listado no iDCloud',ultima_sincronizacao='Não listado no iDCloud',status='Não listado no iDCloud',pendentes=None,autenticacao='Não informado',papel='Não informado'))
    from banco_bafini_tec import ATIVO
    if ATIVO.exists():
        from banco_bafini_tec import importar_cadastro
        companies=list(csv.DictReader(arquivos['empresas'].read_text(encoding='utf-8-sig').splitlines(),delimiter=';'))
        importar_cadastro(dom,companies,models,item['coletado_em'])
        print(dom+': cadastro salvo no PostgreSQL; sem AFD')
        continue
    old=json.loads((folder/'coleta.json').read_text(encoding='utf-8')) if (folder/'coleta.json').exists() else {}
    for kind,src in arquivos.items():shutil.copy2(src,folder/(kind+'.csv'))
    meta={**old,'dominio':dom,'origem':'Exportações e telas do site RHiD; sem API de integração','coletado_em':old.get('coletado_em',item['coletado_em']),'conferencia_cadastro_em':item['coletado_em'],'rotina':'analise_inicial_sem_afd','monitoramento_verificado':True,'equipamentos':models,'consultas':old.get('consultas',[]),'limites':old.get('limites',[])}
    (folder/'coleta.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf-8')
    print(dom+': cadastro salvo; '+str(len(models))+' equipamento(s); sem leitura de AFD')
