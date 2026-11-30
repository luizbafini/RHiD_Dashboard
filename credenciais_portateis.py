"""Cofre Fernet portátil; a chave nunca acompanha o pacote de distribuição."""
from pathlib import Path
import os,json,secrets,subprocess,csv,io
ROOT=Path(__file__).resolve().parent
CONFIG=ROOT/'config/segredos.json'

def restringir(path):
    path=Path(path)
    if os.name=='nt':
        r=subprocess.run(['whoami','/user','/fo','csv','/nh'],capture_output=True,text=True,check=True)
        sid=next(csv.reader(io.StringIO(r.stdout)))[1]
        subprocess.run(['icacls',str(path),'/inheritance:r','/grant:r','*'+sid+':F','/grant:r','*S-1-5-18:F'],capture_output=True,check=True)
    else:path.chmod(0o600)

def gravar(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_name(path.name+'.'+secrets.token_hex(6)+'.tmp')
    try:
        fd=os.open(temp,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'wb') as f:f.write(data)
        restringir(temp);os.replace(temp,path)
    finally:
        if temp.exists():temp.unlink()

def chave_no_ambiente():
    return os.environ.get('BAFINI_TEC_KEY_FILE') or os.environ.get('LOGME_KEY_FILE')

def caminho_chave():
    env=chave_no_ambiente()
    if env:return Path(env).expanduser().resolve()
    if not CONFIG.exists():raise RuntimeError('Configure o cofre portátil antes de iniciar.')
    return Path(json.loads(CONFIG.read_text(encoding='utf-8'))['arquivo_chave']).expanduser().resolve()

def criar_chave(path=None):
    from cryptography.fernet import Fernet
    path=Path(path).expanduser().resolve() if path else Path.home()/'.rhid-dashboard'/('chave-'+secrets.token_hex(8)+'.key')
    if path.is_relative_to(ROOT):raise ValueError('Guarde a chave fora da pasta do projeto.')
    if path.exists():raise ValueError('Arquivo de chave já existe; nenhuma chave foi substituída.')
    gravar(path,Fernet.generate_key())
    gravar(CONFIG,json.dumps({'arquivo_chave':str(path)}).encode())
    return path

def salvar(nome,value):
    from cryptography.fernet import Fernet
    if nome not in ('rhid','postgres'):raise ValueError('Cofre desconhecido')
    encrypted=Fernet(caminho_chave().read_bytes()).encrypt(json.dumps(value,ensure_ascii=False).encode())
    gravar(ROOT/'.segredos'/(nome+'.enc'),encrypted)

def carregar(nome):
    from cryptography.fernet import Fernet,InvalidToken
    if nome not in ('rhid','postgres'):raise ValueError('Cofre desconhecido')
    try:return json.loads(Fernet(caminho_chave().read_bytes()).decrypt((ROOT/'.segredos'/(nome+'.enc')).read_bytes()))
    except (InvalidToken,ValueError,OSError):raise RuntimeError('Não foi possível abrir o cofre. Confira o arquivo de chave e as permissões; nenhuma tentativa de login foi feita.') from None
