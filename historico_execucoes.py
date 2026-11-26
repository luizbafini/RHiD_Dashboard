"""Resumo de duração sem expor dados de acesso ou detalhes de funcionários."""
from datetime import datetime
import math

def resumir(value):
    if not isinstance(value,dict):return None
    if not value.get('started') or not value.get('finished'):return None
    try:
        seconds=float(value.get('duracao_segundos',max(0,(datetime.fromisoformat(value['finished'])-datetime.fromisoformat(value['started'])).total_seconds())))
        if not math.isfinite(seconds):return None
    except (TypeError,ValueError):return None
    return dict(duracao_segundos=round(max(0,float(seconds)),1),started=value['started'],finished=value['finished'],mode=value.get('mode'),done=value.get('done',0),total=value.get('total',0),resultado='cancelada' if value.get('cancelada') else 'com falhas' if value.get('errors') else 'concluída')

def ultima_do_banco():
    from postgres_local import conectar
    with conectar() as db:
        for (value,) in db.execute("SELECT dados FROM execucoes WHERE tipo IN ('dados','dados_pendentes') ORDER BY id DESC LIMIT 100"):
            result=resumir(value)
            if result:return result
    return None
