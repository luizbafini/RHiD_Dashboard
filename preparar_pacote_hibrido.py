"""Empacota somente a lista explícita de fontes, nunca a instalação local."""
from pathlib import Path
import hashlib,json,zipfile
ROOT=Path(__file__).resolve().parent

def contents():
    names=json.loads((ROOT/'FONTES_DISTRIBUICAO.json').read_text(encoding='utf-8'))
    files={}
    for name in names:
        path=ROOT/name
        if path.is_symlink() or path.resolve().parent!=ROOT.resolve():
            raise RuntimeError('Fonte fora da raiz: '+name)
        files[name]=path.read_bytes()
        if name.endswith('.py'):compile(files[name],name,'exec')
    files['VERSAO_PACOTE.json']=(ROOT/'VERSAO_PACOTE.json').read_bytes()
    return files

def build():
    folder=ROOT/'dist';folder.mkdir(exist_ok=True)
    for kind in ('instalacao','atualizacao'):
        files=contents()
        version=json.loads(files['VERSAO_PACOTE.json'])
        version['instalacao']='nova' if kind=='instalacao' else 'atualizacao_hibrida'
        files['VERSAO_PACOTE.json']=json.dumps(version,indent=2,ensure_ascii=False).encode()
        files['MANIFESTO_SHA256.json']=json.dumps({n:hashlib.sha256(v).hexdigest() for n,v in files.items()},indent=2).encode()
        release=version['versao'].replace('.','_')
        revision=version['revisao_repositorio']
        target=folder/f'RHID_Dashboard_{kind}_{release}_repositorio_{revision}.zip'
        with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
            for name,data in files.items():
                info=zipfile.ZipInfo(name);info.compress_type=zipfile.ZIP_DEFLATED
                info.external_attr=(0o100755 if name.endswith('.sh') else 0o100644)<<16
                z.writestr(info,data)
        with zipfile.ZipFile(target) as z:
            assert z.testzip() is None
            for name,digest in json.loads(z.read('MANIFESTO_SHA256.json')).items():
                assert hashlib.sha256(z.read(name)).hexdigest()==digest,name
        print(target)

if __name__=='__main__':build()
