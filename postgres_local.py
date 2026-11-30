"""Driver de distribuição Windows/Linux; PostgreSQL instalado e cofre portátil."""
from pathlib import Path
import sys,os,json,subprocess,shutil
ROOT=Path(__file__).resolve().parent
from runtime_projeto import preparar
preparar()
os.environ.setdefault('BAFINI_TEC_BROWSER_CHANNEL',os.environ.get('LOGME_BROWSER_CHANNEL',''))
sys.path.insert(0,str(ROOT/'.runtime_python'))
import psycopg
from credenciais_portateis import carregar
CONFIG=ROOT/'.postgresql/conexao.json'
_lock=None

def configuracao():
    if not CONFIG.exists():raise RuntimeError('Execute primeiro configurar_hibrido.py.')
    return json.loads(CONFIG.read_text(encoding='utf-8'))

def conectar():
    c=configuracao()
    return psycopg.connect(host=c.get('host','127.0.0.1'),port=c['porta'],user=c['usuario'],dbname=c['banco'],password=carregar('postgres')['password'],connect_timeout=8,options='-c timezone=America/Sao_Paulo')

def iniciar():
    global _lock
    if _lock is not None:return
    db=conectar();db.autocommit=True
    if not db.execute("SELECT pg_try_advisory_lock(hashtext(current_database()),8770)").fetchone()[0]:
        db.close();raise RuntimeError('Já há uma rotina ou serviço usando este banco. Feche-o antes de continuar.')
    _lock=db # Trava liberada pelo PostgreSQL quando o processo encerra.

def backup():
    from datetime import datetime
    c=configuracao();out=ROOT/'backups/postgresql';out.mkdir(parents=True,exist_ok=True)
    target=out/('Bafini.Tec_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.dump')
    binary=c.get('pg_dump') or shutil.which('pg_dump')
    if not binary:raise RuntimeError('Configure o caminho do pg_dump para gerar backups.')
    env={**os.environ,'PGPASSWORD':carregar('postgres')['password']}
    r=subprocess.run([binary,'-h',c.get('host','127.0.0.1'),'-p',str(c['porta']),'-U',c['usuario'],'-d',c['banco'],'-Fc','-f',str(target)],env=env,capture_output=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),timeout=300)
    if r.returncode:raise RuntimeError('Falha no backup PostgreSQL; confira versão do pg_dump e permissões.')
    return target
