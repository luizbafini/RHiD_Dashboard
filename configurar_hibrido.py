"""Instalação nova: banco dedicado vazio e período histórico escolhido."""
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import os,sys,json,getpass,secrets,re,shutil,traceback,platform,uuid
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'.runtime_python'))
from credenciais_portateis import criar_chave,caminho_chave,chave_no_ambiente,salvar,gravar,CONFIG as KEY_CONFIG
from carga_inicial import tres_meses_antes,validar_inicio
ETAPA='entrada dos parâmetros'
VERSAO='2026-11-23-v4.0'

def registrar_erro(ex):
    # Não usa format_exc, linhas de código, variáveis locais nem texto bruto
    # das exceções: bibliotecas podem incluir credenciais nesses campos.
    chain=[];seen=set();current=ex
    while current is not None and id(current) not in seen and len(chain)<8:
        seen.add(id(current))
        item=dict(tipo=type(current).__name__,pilha=[dict(arquivo=Path(f.filename).name,linha=f.lineno,funcao=f.name) for f in traceback.extract_tb(current.__traceback__)])
        for attr in ('errno','winerror'):
            value=getattr(current,attr,None)
            if isinstance(value,int):item[attr]=value
        state=getattr(current,'sqlstate',None)
        if isinstance(state,str) and re.fullmatch('[A-Z0-9]{5}',state):item['sqlstate']=state
        chain.append(item);current=current.__cause__ or current.__context__
    payload=dict(versao=VERSAO,data_hora=datetime.now().astimezone().isoformat(),etapa=ETAPA,arquivo_configurador=str(Path(__file__).resolve()),python=platform.python_version(),sistema=platform.system(),diagnostico=diagnostico(ex),excecoes=chain)
    path=ROOT/'diagnosticos/erro_instalacao.json'
    try:
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf-8')
        print('Relatório técnico sem credenciais: '+str(path),flush=True)
    except OSError:print('Não foi possível gravar o relatório. Tipo: '+type(ex).__name__+'; etapa: '+ETAPA,flush=True)

def etapa(value):
    global ETAPA
    ETAPA=value
    print('Etapa: '+value,flush=True)

def diagnostico(ex):
    message=str(ex).lower() # Usado somente para classificação; nunca impresso.
    if message=='esta instalação já possui banco configurado. não é uma instalação nova; nenhum dado foi alterado.':
        detail='Esta pasta já tem configuração de banco. Execute 03 para abrir o painel; para uma base nova use uma pasta vazia, preservando a instalação existente.'
    elif message=='guarde a chave fora da pasta do projeto.':
        detail='A chave precisa ficar fora da pasta do projeto. Nesta versão ela é gerada automaticamente na pasta pessoal.'
    elif 'executable doesn' in message or 'executable not' in message:
        detail='Navegador não instalado. Execute 01 - Instalar Dependencias.cmd, incluindo o download do Chromium.'
    elif 'password authentication failed' in message:
        detail='O PostgreSQL recusou a senha do usuário informado. Confira a senha administrativa do banco, não a senha RHiD.'
    elif 'no pg_hba.conf entry' in message:
        detail='O PostgreSQL não autorizou esse endereço/usuário. Se o banco é local, use 127.0.0.1; se é remoto, revise a regra de acesso com o administrador.'
    elif 'connection refused' in message or 'timeout expired' in message or 'connection timeout' in message:
        detail='Não foi possível conectar ao destino no prazo. Confira serviço, endereço e porta. Para PostgreSQL no próprio computador, use 127.0.0.1.'
    else:
        detail='Confira os pré-requisitos e permissões da etapa indicada. Tipo técnico: '+type(ex).__name__+'.'
    return 'Configuração interrompida na etapa: '+ETAPA+'. '+detail+' Nenhuma credencial foi exibida. Bancos existentes não foram apagados.'

def ask(text,default):return input(text+' ['+str(default)+']: ').strip() or str(default)

def perguntar(text,default):return input(text.format(padrao=default)).strip() or str(default)

def main():
    print('Configurador Dashboard RHiD '+VERSAO,flush=True)
    print('Arquivo em execução: '+str(Path(__file__).resolve()),flush=True)
    if (ROOT/'.postgresql/ativo.json').exists():raise RuntimeError('Esta instalação já possui banco configurado. Não é uma instalação nova; nenhum dado foi alterado.')
    import psycopg
    from psycopg import sql
    today=datetime.now(ZoneInfo('America/Sao_Paulo')).date()
    start=validar_inicio(perguntar('Insira a data de inicio no formato: (AAAA-MM-DD) - Se nao quiser alterar [{padrao}] tecle <Enter>: ',tres_meses_antes(today).isoformat()),today)
    host=perguntar('Caso este seja o servidor do PostgreSQL [{padrao}] tecle <Enter>, Para alterar insira IP do servidor: ','127.0.0.1')
    port=int(perguntar('Caso a porta do PostgreSQL seja [{padrao}] tecle <Enter>, Para alterar insira a porta: ',5432))
    from entrada_terminal import senha_mascarada
    admin=perguntar('Caso o usuario administrador PostgreSQL seja [{padrao}] tecle <Enter> - Ou Digite o Usuario Correto: ','postgres')
    password=senha_mascarada('Insira Senha do administrador PostgreSQL: ')
    name=perguntar('Nome NOVO do banco [{padrao}] - Para alterar digite outro nome: ','rhid_dashboard')
    role=ask('Nome NOVO do usuário da aplicação','rhid_dashboard_app')
    if not all(re.fullmatch('[a-z][a-z0-9_]{0,50}',v) for v in (name,role)):raise ValueError('Use nomes com letras minúsculas, números e sublinhado.')
    binary=shutil.which('pg_dump') or (r'C:\Program Files\PostgreSQL\18\bin\pg_dump.exe' if os.name=='nt' else '/usr/bin/pg_dump')
    binary=ask('Caminho do pg_dump',binary)
    if not Path(binary).is_file():raise ValueError('pg_dump não encontrado. Instale o cliente PostgreSQL e informe o caminho correto.')
    from entrada_terminal import acesso_rhid
    secret=acesso_rhid()
    if not all(secret.values()):raise ValueError('Preencha o acesso RHiD.')
    (ROOT/'entregas').mkdir(parents=True,exist_ok=True)
    etapa('abrir o navegador Chromium')
    from coletor_navegador import ColetorSite
    bot=ColetorSite(secret,lambda _:None,headless=True)
    try:
        etapa('validar o acesso no site RHiD')
        if not bot.login():raise RuntimeError('RHiD não retornou os domínios; configuração interrompida.')
    finally:bot.close()
    etapa('conectar ao PostgreSQL administrativo')
    with psycopg.connect(host=host,port=port,user=admin,password=password,dbname='postgres',connect_timeout=8,autocommit=True) as db:
        etapa('conferir nomes do banco e usuário')
        if db.execute('SELECT 1 FROM pg_database WHERE datname=%s',(name,)).fetchone() or db.execute('SELECT 1 FROM pg_roles WHERE rolname=%s',(role,)).fetchone():raise RuntimeError('Banco ou usuário já existe. Escolha nomes novos; nenhum banco existente foi sobrescrito.')
        created_key=False
        if not KEY_CONFIG.exists() and not chave_no_ambiente():
            etapa('gerar a chave de criptografia')
            path=criar_chave()
            created_key=True
            print('Chave gerada automaticamente fora do projeto: '+str(path),flush=True)
        else:caminho_chave().read_bytes()
        app_password=secrets.token_urlsafe(36)
        etapa('criar banco e usuário dedicados')
        # Envia verificador SCRAM ao criar a role, sem senha legível no SQL.
        verifier=db.pgconn.encrypt_password(app_password.encode(),role.encode(),algorithm=b'scram-sha-256').decode()
        db.execute(sql.SQL('CREATE ROLE {} LOGIN PASSWORD {}').format(sql.Identifier(role),sql.Literal(verifier)))
        db.execute(sql.SQL('CREATE DATABASE {} OWNER {}').format(sql.Identifier(name),sql.Identifier(role)))
    etapa('salvar os cofres criptografados')
    salvar('postgres',dict(password=app_password));salvar('rhid',secret)
    gravar(ROOT/'.postgresql/conexao.json',json.dumps(dict(host=host,porta=port,usuario=role,banco=name,pg_dump=binary)).encode())
    for directory in ('entregas','dados/temporarios','config'):(ROOT/directory).mkdir(parents=True,exist_ok=True)
    from banco_bafini_tec import esquema,configurar
    etapa('criar tabelas e registrar o período inicial')
    esquema();configurar('carga_inicial',dict(inicio=start.isoformat(),fim=today.isoformat(),concluida=False,erros=[]))
    manifest=dict(id=uuid.uuid4().hex,produto='RHID_Dashboard',banco=name,usuario=role,arquivo_chave=str(caminho_chave()),chave_criada_pela_instalacao=created_key)
    configurar('instalacao_dashboard',manifest)
    gravar(ROOT/'config/instalacao.json',json.dumps(manifest).encode())
    gravar(ROOT/'config/agendamento.json',json.dumps(dict(versao=2,fuso='America/Sao_Paulo',navegador_sem_janela=True,grafico_rede=True,agendamentos=[])).encode())
    gravar(ROOT/'.postgresql/ativo.json',b'{"modo":"hibrido"}')
    print('Configuração concluída. Execute 05 para coletar o histórico; depois 03 para abrir o painel.')

if __name__=='__main__':
    try:main()
    except Exception as ex:
        print(diagnostico(ex));registrar_erro(ex);raise SystemExit(1)
