"""Retenção dos downloads do painel, limitada a caminhos fixos do projeto."""
from pathlib import Path
import json,shutil,stat,os

ROOT=Path(__file__).resolve().parent
TEMP=ROOT/'dados/temporarios/downloads'
MAN=ROOT/'dados/manual'
ALLOWED=(TEMP,MAN/'execucoes',MAN/'revenda')

def verificar(p,base):
    p=Path(p);base=Path(base)
    if base not in ALLOWED or not base.resolve().is_relative_to(ROOT):raise ValueError('Pasta fora do escopo de limpeza')
    if not p.resolve().is_relative_to(base.resolve()):raise ValueError('Destino fora da pasta de downloads')
    item=p.absolute()
    while True:
        if item.exists() and (item.is_symlink() or getattr(item.lstat(),'st_file_attributes',0)&stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ValueError('Limpeza recusada em link ou junção')
        if item==ROOT:break
        item=item.parent

def limpar_pasta(base):
    base=Path(base);verificar(base,base)
    if not base.exists():return 0
    targets=list(base.iterdir())
    for p in targets:
        verificar(p,base)
        if p.is_dir():
            for nested in p.rglob('*'):verificar(nested,base)
    count=0
    def somente_leitura(func,path,error):
        verificar(Path(path),base)
        if not isinstance(error,PermissionError) or not Path(path).lstat().st_file_attributes&stat.FILE_ATTRIBUTE_READONLY:raise error
        os.chmod(path,stat.S_IWRITE);func(path)
    for p in targets:
        count+=sum(1 for f in p.rglob('*') if f.is_file()) if p.is_dir() else 1
        if p.is_dir():shutil.rmtree(p,onexc=somente_leitura)
        else:
            try:p.unlink()
            except PermissionError as error:somente_leitura(os.unlink,p,error)
    return count

def preparar():
    count=limpar_pasta(TEMP);TEMP.mkdir(parents=True,exist_ok=True)
    return count

def limpar_afd_antigos():
    # Só elimina versões que não são mais referenciadas por uma coleta conciliada.
    data=json.loads((ROOT/'entregas/consulta_clientes.json').read_text(encoding='utf-8'))
    count=0
    for c in data['clientes']:
        folder=MAN/c['dominio'];meta=folder/'coleta.json'
        if not meta.exists() or c.get('erro_validacao'):continue
        m=json.loads(meta.read_text(encoding='utf-8'))
        if not m.get('consultas') or m.get('fim')!=c.get('referencia'):continue
        keep={q['arquivo'] for q in m['consultas'] if q.get('arquivo')}
        if not all((folder/f).is_file() for f in keep):continue
        for p in folder.glob('afd*.csv'):
            if p.name in keep:continue
            if not p.resolve().is_relative_to(MAN.resolve()) or p.is_symlink():raise ValueError('AFD fora da pasta do cliente')
            if getattr(p.lstat(),'st_file_attributes',0)&stat.FILE_ATTRIBUTE_READONLY:os.chmod(p,stat.S_IWRITE)
            p.unlink();count+=1
    return count

if __name__=='__main__':
    import sys
    targets=[{'pasta':str(p.resolve()),'arquivos':sum(1 for f in p.rglob('*') if f.is_file()) if p.exists() else 0} for p in ALLOWED]
    if '--executar' not in sys.argv:print(json.dumps(targets,ensure_ascii=True,indent=2))
    else:
        valid=json.loads((ROOT/'entregas/validacao_indicadores.json').read_text(encoding='utf-8'))
        assert valid['integridade']=='ok' and valid['chaves_estrangeiras']=='ok' and not valid['dominios_com_exportacao_nao_conciliada']
        print(json.dumps({'temporarios_excluidos':sum(limpar_pasta(p) for p in ALLOWED),'afds_obsoletos_excluidos':limpar_afd_antigos()},ensure_ascii=True))
