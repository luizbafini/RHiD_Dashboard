"""Verificações locais sem RHiD, PostgreSQL ou dados de clientes."""
from pathlib import Path
import ast,hashlib,json,re,sys,zipfile
ROOT=Path(__file__).resolve().parent
PRIVATE={'.segredos','.postgresql','dados','entregas','backups','auditoria','config','diagnosticos','.runtime_python','.venv','.python','.tools','.browsers','.cache'}

def main():
    names=json.loads((ROOT/'FONTES_DISTRIBUICAO.json').read_text(encoding='utf-8'))
    assert len(names)==len(set(names))
    source=set(names)
    external=set(sys.stdlib_module_names)|{'psycopg','playwright','cryptography','winreg'}
    for name in names:
        path=ROOT/name
        assert path.is_file() and not path.is_symlink() and path.resolve().parent==ROOT.resolve(),name
        assert not set(Path(name).parts)&PRIVATE,name
        data=path.read_bytes();text=data.decode('utf-8-sig')
        assert not re.search(r'(?<![a-zA-Z0-9])[0-9]{11,14}(?![a-zA-Z0-9])',text),('Revisar identificador longo',name)
        if name.endswith('.py'):
            compile(data,name,'exec')
            for node in ast.walk(ast.parse(data)):
                modules=([node.module.split('.')[0]] if isinstance(node,ast.ImportFrom) and node.module else [a.name.split('.')[0] for a in node.names] if isinstance(node,ast.Import) else [])
                for module in modules:
                    assert module in external or module+'.py' in source,('Import ausente',name,module)
    # Preserva os hashes históricos e permite os arquivos com alterações documentadas.
    baseline=json.loads((ROOT/'docs/BASE_V4_0_SHA256.json').read_text(encoding='utf-8'))['sha256_lf_fontes_preservadas']
    allowed={'VERSAO_PACOTE.json','registrar_lote_manual.py','dashboard_template.html','renderizar_painel_pg.py','coletor_navegador.py'}
    allowed.update({'carga_inicial.py','diagnostico_coleta.py','servico_navegador.py'})
    for name,digest in baseline.items():
        if name not in allowed:assert hashlib.sha256((ROOT/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==digest,('Divergência da base',name)
    for path in (ROOT/'dist').glob('*.zip'):
        with zipfile.ZipFile(path) as z:
            assert z.testzip() is None
            assert set(z.namelist())==source|{'VERSAO_PACOTE.json','MANIFESTO_SHA256.json'},path.name
            for name,digest in json.loads(z.read('MANIFESTO_SHA256.json')).items():
                assert hashlib.sha256(z.read(name)).hexdigest()==digest,(path.name,name)
    print('OK: fontes completas, imports, baseline, ausência de identificadores longos e integridade dos pacotes.')

if __name__=='__main__':main()
