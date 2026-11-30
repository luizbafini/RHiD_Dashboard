"""Amplia a consulta usando cadastro manual e dados de ponto já exportados."""
from pathlib import Path
from collections import defaultdict
from datetime import date,timedelta
from datetime import datetime,timezone
import sqlite3,json,csv,re,unicodedata,sys
ROOT=Path(__file__).resolve().parent;OUT=ROOT/'entregas';MAN=ROOT/'dados/manual';ORIG=ROOT/'dados/originais'
def norm(s):return ' '.join(unicodedata.normalize('NFKD',s or '').encode('ascii','ignore').decode().upper().split())
def num(s):return re.sub(r'\D','',str(s or '')).lstrip('0')
def masked(s):return '***'+str(s)[-3:] if num(s) else 'Não informado'
def read(p):
    b=p.read_bytes()
    if b.startswith(b'%PDF'):raise ValueError('PDF não é CSV')
    try:t=b.decode('utf-8-sig')
    except UnicodeDecodeError:t=b.decode('cp1252')
    return list(csv.DictReader(t.splitlines(),delimiter=';'))
from banco_bafini_tec import ATIVO
if ATIVO.exists():
    from banco_bafini_tec import painel,resumo
    from renderizar_painel_pg import gerar
    gerar(painel())
    print(json.dumps(resumo(),ensure_ascii=True))
    raise SystemExit(0)

raise RuntimeError('Configure primeiro o banco da instalação.')
