"""Desinstalador explícito e limitado ao banco, role e pasta desta instalação."""
from pathlib import Path
import os,sys,json,uuid,subprocess,tempfile,shutil
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'.runtime_python'))

def confirmar(text):
    while True:
        value=input(text+' (S/N): ').strip().lower()
        if value in ('s','sim'):return True
        if value in ('n','nao','não'):return False

def validar_pasta(root):
    root=Path(root).absolute()
    if root!=root.resolve() or root==Path.home().resolve() or len(root.parts)<3:raise RuntimeError('Pasta de instalação inválida para remoção automática.')
    if not all((root/p).is_file() for p in ('servico_navegador.py','carga_inicial.py','.postgresql/conexao.json')):raise RuntimeError('Assinatura de instalação não encontrada; nenhuma pasta será apagada.')
    # Evita remover conteúdo de outro volume ou junção do Windows.
    device=root.stat().st_dev
    for current,dirs,_ in os.walk(root,followlinks=False):
        for name in list(dirs):
            path=Path(current)/name
            if path.is_symlink() or (os.name=='nt' and path.is_junction()):dirs.remove(name);continue
            if not path.is_symlink() and path.stat().st_dev!=device:raise RuntimeError('Há outro volume montado dentro da instalação; remoção interrompida.')
    return root

def preflight(db,config):
    """Somente leitura. Retorna plano exato; não encerra conexões nem remove dados."""
    from psycopg import sql
    name,role=config['banco'],config['usuario']
    if name in ('postgres','template0','template1') or role=='postgres' or role.startswith('pg_'):raise RuntimeError('Banco ou role do sistema não pode ser removido pelo Dashboard.')
    target=db.execute('SELECT oid,pg_get_userbyid(datdba) FROM pg_database WHERE datname=%s',(name,)).fetchone()
    if not target:raise RuntimeError('O banco configurado não existe; não é possível confirmar a propriedade da instalação.')
    if target[1]!=role:raise RuntimeError('O banco não pertence ao usuário configurado. Desinstalação bloqueada.')
    props=db.execute('SELECT oid,rolsuper,rolcreatedb,rolcreaterole,rolreplication,rolcanlogin FROM pg_roles WHERE rolname=%s',(role,)).fetchone()
    if not props or any(props[1:5]) or not props[5]:raise RuntimeError('A role configurada possui privilégios administrativos, não faz login ou não existe; ela não será removida.')
    if role==db.info.user:raise RuntimeError('O administrador não pode ser o mesmo usuário da aplicação.')
    other=db.execute("SELECT 1 FROM pg_shdepend WHERE refclassid='pg_authid'::regclass AND refobjid=%s AND dbid<>%s AND NOT (dbid=0 AND classid='pg_database'::regclass AND objid=%s) LIMIT 1",(props[0],target[0],target[0])).fetchone()
    if other:raise RuntimeError('O usuário da aplicação possui dependências fora do banco configurado; remoção bloqueada.')
    if db.execute('SELECT 1 FROM pg_auth_members WHERE roleid=%s OR member=%s LIMIT 1',(props[0],props[0])).fetchone():raise RuntimeError('A role possui vínculos com outras roles; revisão administrativa necessária.')
    sessions=db.execute('SELECT count(*) FROM pg_stat_activity WHERE datname=%s',(name,)).fetchone()[0]
    if sessions:raise RuntimeError('O banco possui '+str(sessions)+' conexão(ões) ativa(s). Feche 03, 05 e conexões do pgAdmin antes de desinstalar.')
    databases=[r[0] for r in db.execute("SELECT datname FROM pg_database WHERE NOT datistemplate AND datname NOT IN ('postgres',%s)",(name,))]
    roles=[r[0] for r in db.execute("SELECT rolname FROM pg_roles WHERE rolname !~ '^pg_' AND rolname NOT IN ('postgres',%s,%s)",(role,db.info.user))]
    return dict(banco=name,usuario=role,banco_oid=target[0],role_oid=props[0],outros_bancos=databases,outras_roles=roles)

def remover_banco_role(db,plan):
    from psycopg import sql
    name,role=plan['banco'],plan['usuario']
    current=preflight(db,dict(banco=name,usuario=role))
    if current['banco_oid']!=plan['banco_oid'] or current['role_oid']!=plan['role_oid']:raise RuntimeError('O banco ou usuário mudou após a conferência; interrompido.')
    # Bloqueia novas conexões entre a conferência e o DROP. Não usa FORCE/CASCADE.
    db.execute(sql.SQL('ALTER DATABASE {} ALLOW_CONNECTIONS false').format(sql.Identifier(name)))
    try:
        if db.execute('SELECT 1 FROM pg_stat_activity WHERE datname=%s LIMIT 1',(name,)).fetchone():raise RuntimeError('Uma conexão abriu durante a conferência; interrompido.')
        db.execute(sql.SQL('DROP DATABASE {}').format(sql.Identifier(name)))
    except Exception:
        db.execute(sql.SQL('ALTER DATABASE {} ALLOW_CONNECTIONS true').format(sql.Identifier(name)))
        raise
    try:db.execute(sql.SQL('DROP ROLE {}').format(sql.Identifier(role)))
    except Exception:raise RuntimeError('O banco foi removido, mas a role não pôde ser removida. A pasta foi preservada para revisão administrativa.') from None

def verificar_exclusividade(db,plan,config):
    databases=db.execute("SELECT 1 FROM pg_database WHERE NOT datistemplate AND datname NOT IN ('postgres',%s) LIMIT 1",(plan['banco'],)).fetchone()
    roles=db.execute("SELECT 1 FROM pg_roles WHERE rolname !~ '^pg_' AND rolname NOT IN ('postgres',%s,%s) LIMIT 1",(plan['usuario'],db.info.user)).fetchone()
    if databases or roles:return False
    if config.get('host','127.0.0.1') not in ('localhost','127.0.0.1','::1'):return False
    if db.execute('SELECT 1 FROM pg_stat_activity WHERE pid<>pg_backend_pid() AND backend_type=\'client backend\' LIMIT 1').fetchone():return False
    if db.execute("SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname NOT IN ('pg_catalog','information_schema') AND n.nspname !~ '^pg_toast' AND c.relkind IN ('r','p','v','m','f') LIMIT 1").fetchone():return False
    try:
        if os.name=='nt':
            probe=subprocess.run(['powershell.exe','-NoProfile','-Command',"@(Get-CimInstance Win32_Service | Where-Object { $_.Name -like 'postgresql*' } | Select-Object PathName,State) | ConvertTo-Json -Compress"],capture_output=True,text=True,timeout=20)
            services=json.loads(probe.stdout);services=[services] if isinstance(services,dict) else services
            if probe.returncode or not isinstance(services,list) or len(services)!=1 or services[0]['State']!='Running':return False
            data=db.execute('SHOW data_directory').fetchone()[0].replace('/','\\').lower()
            bindir=str(Path(config.get('pg_dump','')).resolve().parent).lower()
            command=services[0]['PathName'].lower()
            if data not in command or bindir not in command:return False
        else:
            probe=subprocess.run(['pg_lsclusters','--json'],capture_output=True,text=True,timeout=10)
            clusters=json.loads(probe.stdout)
            if probe.returncode or len(clusters)!=1 or int(clusters[0]['port'])!=int(config['porta']) or not clusters[0].get('status','').startswith('online'):return False
            directory=clusters[0].get('data_directory') or clusters[0].get('pgdata')
            if not directory or Path(directory).resolve()!=Path(db.execute('SHOW data_directory').fetchone()[0]).resolve():return False
    except (OSError,ValueError,KeyError,TypeError,subprocess.TimeoutExpired):return False
    return True

def revisar_playwright_global(root):
    base=Path(getattr(sys,'_base_executable',sys.executable)).resolve()
    if base.is_relative_to(root) or not base.is_file():return
    code="import importlib.metadata as m,json;\ntry: print(json.dumps(str(m.distribution('playwright').locate_file(''))))\nexcept m.PackageNotFoundError: print('null')"
    try:
        probe=subprocess.run([str(base),'-I','-c',code],capture_output=True,text=True,timeout=15)
        location=json.loads(probe.stdout) if probe.returncode==0 else None
        if location and not Path(location).resolve().is_relative_to(root):
            print('Playwright também encontrado fora do projeto:',location)
            if confirmar('Esse pacote pode atender outras aplicações. Deseja desinstalar somente o pacote Playwright desse Python externo?'):
                result=subprocess.run([str(base),'-I','-m','pip','uninstall','--yes','playwright'],check=False)
                print('Playwright externo removido.' if result.returncode==0 else 'Playwright externo não removido; revise manualmente.')
                print('Caches externos de navegadores foram preservados, pois podem ser compartilhados.')
    except (OSError,ValueError,subprocess.TimeoutExpired):print('Não foi possível verificar o Playwright externo; nenhum pacote global foi alterado.')

def remover_servico_linux(root):
    if os.name=='nt' or not shutil.which('systemctl'):return
    unit='rhid-dashboard.service'
    probe=subprocess.run(['systemctl','show',unit,'--property=WorkingDirectory','--value'],capture_output=True,text=True,timeout=10)
    if probe.returncode or probe.stdout.strip()!=str(root):return
    if not confirmar('O serviço systemd do Dashboard aponta para esta pasta. Deseja pará-lo e remover seu registro?'):return
    from dependencias_linux import executar_administrativo
    for command in (['systemctl','stop',unit],['systemctl','disable',unit]):
        if executar_administrativo(command):raise RuntimeError('Não foi possível parar/desabilitar o serviço. Nenhum banco foi removido.')
    fragment=subprocess.run(['systemctl','show',unit,'--property=FragmentPath','--value'],capture_output=True,text=True,timeout=10).stdout.strip()
    if fragment=='/etc/systemd/system/'+unit:
        if executar_administrativo(['rm','--',fragment]):raise RuntimeError('Não foi possível remover a unidade systemd; banco preservado.')
        executar_administrativo(['systemctl','daemon-reload'])

def agendar_limpeza(root,secure,owned_key=None):
    root=validar_pasta(root)
    work=Path(tempfile.mkdtemp(prefix='RHID_desinstalacao_'));token=uuid.uuid4().hex
    (root/'.desinstalacao_token').write_text(token,encoding='ascii')
    log=work/'resultado.txt'
    if os.name=='nt':
        script=work/'limpar.ps1';shutil.copyfile(ROOT/'limpar_instalacao.ps1',script)
        plan=work/'plano.json';plan.write_text(json.dumps(dict(pasta=str(root),token=token,pid=os.getpid(),sobrescrever=secure,log=str(log),chave=str(owned_key) if owned_key else None)),encoding='utf-8')
        subprocess.Popen(['powershell.exe','-NoProfile','-ExecutionPolicy','Bypass','-File',str(script),'-Plano',str(plan)],cwd=work,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),close_fds=True)
    else:
        script=work/'limpar.sh';shutil.copyfile(ROOT/'limpar_instalacao.sh',script)
        subprocess.Popen(['bash',str(script),str(root),token,str(os.getpid()),str(log),'1' if secure else '0',str(owned_key) if owned_key else ''],cwd=work,start_new_session=True,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    return log

def main():
    root=validar_pasta(ROOT)
    remover_servico_linux(root)
    config=json.loads((root/'.postgresql/conexao.json').read_text(encoding='utf-8'))
    print('Servidor PostgreSQL:',str(config.get('host','127.0.0.1'))+':'+str(config['porta']))
    from entrada_terminal import senha_mascarada
    import psycopg
    admin=input('Usuário administrador PostgreSQL [postgres]: ').strip() or 'postgres'
    password=senha_mascarada('Senha do administrador PostgreSQL: ')
    with psycopg.connect(host=config.get('host','127.0.0.1'),port=config['porta'],dbname='postgres',user=admin,password=password,autocommit=True,connect_timeout=10) as db:
        plan=preflight(db,config)
        # Confere identidade no próprio banco antes de qualquer DROP.
        with psycopg.connect(host=config.get('host','127.0.0.1'),port=config['porta'],dbname=config['banco'],user=admin,password=password,connect_timeout=10) as target:
            found={r[0] for r in target.execute("SELECT tablename FROM pg_tables WHERE schemaname='public'")}
            if not {'dominios','marcacoes','configuracao','cobertura_coletas'}.issubset(found):raise RuntimeError('O banco não tem a assinatura do Dashboard; remoção bloqueada.')
            marker=target.execute("SELECT dados FROM configuracao WHERE chave='instalacao_dashboard'").fetchone()
        manifest_path=root/'config/instalacao.json';manifest=json.loads(manifest_path.read_text(encoding='utf-8')) if manifest_path.exists() else None
        if manifest:
            if not marker or marker[0].get('id')!=manifest.get('id'):raise RuntimeError('Manifesto local e banco não correspondem; nenhuma remoção será feita.')
        else:
            if not confirmar('Instalação anterior sem manifesto: assinatura e proprietário conferidos. Prosseguir com esses alvos?'):return
        exclusive=verificar_exclusividade(db,plan,config)
        print('Banco que será EXCLUÍDO:',plan['banco']);print('Usuário que será EXCLUÍDO:',plan['usuario']);print('Pasta que será EXCLUÍDA:',root)
        print('Os pontos, configurações, backups e credenciais dentro desta pasta serão removidos.')
        if input('Para confirmar, digite exatamente o nome do banco: ').strip()!=plan['banco']:print('Cancelado.');return
        secure=confirmar('Sobrescrever arquivos regulares antes de remover? Isso não garante eliminação em SSD, snapshots ou nuvem')
        owned_key=None
        if manifest and manifest.get('chave_criada_pela_instalacao'):
            from credenciais_portateis import caminho_chave
            key=caminho_chave()
            if str(key)==manifest.get('arquivo_chave') and key.is_file() and not key.is_symlink():
                if confirmar('Remover também a chave externa criada por esta instalação? Não remova se a compartilhou com outra instalação'):owned_key=key
        remover_banco_role(db,plan)
        print('Banco e usuário da aplicação removidos.')
        major=int(db.execute('SHOW server_version_num').fetchone()[0])//10000
        exclusive=exclusive and verificar_exclusividade(db,plan,config)
    if exclusive:
        print('Não foram encontrados outros bancos de usuário, roles próprias ou sessões no cluster local conferido.')
        if confirmar('Deseja abrir a desinstalação do PostgreSQL? Confira também possíveis outros clusters/serviços antes de confirmar no instalador'):
            if os.name=='nt':
                binary=Path(config.get('pg_dump','')).resolve().parent.parent/'uninstall-postgresql.exe'
                if binary.is_file() and binary.parent.name==str(major):subprocess.run([str(binary)],check=False)
                else:subprocess.Popen(['control.exe','appwiz.cpl']);print('Selecione a instalação PostgreSQL correspondente na lista de programas.')
            else:
                print('O gerenciador de pacotes solicitará autorização administrativa para remover apenas esta versão.')
                from dependencias_linux import executar_administrativo
                code=executar_administrativo(['apt-get','remove','--yes','postgresql-'+str(major),'postgresql-client-'+str(major)])
                if code:print('PostgreSQL não foi removido pelo gerenciador. A remoção da aplicação pode continuar.')
    else:print('PostgreSQL preservado: existem outros usos ou a exclusividade não pôde ser confirmada.')
    runtime=root/'config/runtime.json'
    if runtime.exists():print('Python, Playwright e navegador locais serão removidos junto com a pasta.')
    else:
        revisar_playwright_global(root)
        print('Instalação anterior: Python e caches Playwright externos podem ser compartilhados e serão preservados.')
        if os.name=='nt' and confirmar('Deseja abrir Programas e Recursos para revisar a remoção do Python externo?'):
            subprocess.Popen(['control.exe','appwiz.cpl'])
    log=agendar_limpeza(root,secure,owned_key)
    print('A limpeza finalizará após este processo encerrar. Relatório fora da pasta:',log)

if __name__=='__main__':
    try:main()
    except KeyboardInterrupt:print('Cancelado.');raise SystemExit(1)
    except Exception as ex:
        if isinstance(ex,RuntimeError):print(str(ex))
        else:print('Desinstalação interrompida ('+type(ex).__name__+'). A pasta foi preservada. Confira as permissões e as conexões do PostgreSQL.')
        raise SystemExit(1)
