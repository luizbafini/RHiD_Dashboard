"""Normalização de texto e datas nas saídas, sem alterar o histórico de origem."""
import html,re,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'.runtime_python'))
from datetime import datetime
from zoneinfo import ZoneInfo
SP=ZoneInfo('America/Sao_Paulo')

def texto(value):
    s=str(value or '')
    for _ in range(3):
        decoded=html.unescape(s).replace('\xa0',' ')
        if decoded==s:break
        s=decoded
    return s

def normalizar(value):
    if isinstance(value,str):return texto(value)
    if isinstance(value,list):return [normalizar(v) for v in value]
    if isinstance(value,dict):return {k:normalizar(v) for k,v in value.items()}
    return value

def data_br(value):
    if not value:return ''
    s=str(value)
    if not re.match(r'^\d{4}-\d{2}-\d{2}',s):return s
    try:
        if len(s)==10:return datetime.fromisoformat(s).strftime('%d/%m/%Y')
        d=datetime.fromisoformat(s.replace('Z','+00:00'))
        if d.tzinfo:d=d.astimezone(SP)
        return d.strftime('%d/%m/%Y - %H:%M')
    except ValueError:return s
