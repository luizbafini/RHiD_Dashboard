"""Resumo público: somente totais de clientes RHiD ativos e data da coleta."""
from datetime import datetime,timedelta,time
from zoneinfo import ZoneInfo
from pathlib import Path
import json
from banco_bafini_tec import conectar
from apresentacao import texto
SP=ZoneInfo('America/Sao_Paulo')
ROOT=Path(__file__).resolve().parent

def empresas_comunicacao(agora=None):
    today=(agora or datetime.now(SP)).astimezone(SP).date()
    start=datetime.combine(today,time.min,SP);end=start+timedelta(days=1)
    with conectar() as db:
        rows=db.execute("""SELECT d.dominio,d.dados->>'nome',
          EXISTS(SELECT 1 FROM marcacoes m WHERE m.dominio=d.dominio AND m.instante>=%s AND m.instante<%s),
          (SELECT max(c.observado_em) FROM coletas c WHERE c.dominio=d.dominio AND c.tipo='dados'),
          (SELECT max(m.instante) FROM marcacoes m WHERE m.dominio=d.dominio)
          FROM dominios d WHERE coalesce(d.dados->>'na_carteira','true')='true' AND d.dados->>'status_rhid'='Ativo'
          ORDER BY d.dados->>'nome',d.dominio""",(start,end)).fetchall()
    return dict(referencia=today.isoformat(),empresas=[dict(id=d,nome=texto(n or d),com_comunicacao=bool(ok),ultima_coleta=c.isoformat() if c else None,ultima_marcacao=m.replace(tzinfo=SP).isoformat() if m else None,coleta_do_dia=bool(c and c.astimezone(SP).date()==today)) for d,n,ok,c,m in rows])

def resumo_comunicacao(agora=None):
    today=(agora or datetime.now(SP)).astimezone(SP).date()
    start=datetime.combine(today,time.min,SP);end=start+timedelta(days=1)
    with conectar() as db:
        rows=db.execute("""SELECT d.dominio,EXISTS(SELECT 1 FROM marcacoes m WHERE m.dominio=d.dominio AND m.instante>=%s AND m.instante<%s)
          FROM dominios d WHERE coalesce(d.dados->>'na_carteira','true')='true' AND d.dados->>'status_rhid'='Ativo'""",(start,end)).fetchall()
        last=db.execute("""SELECT max(c.observado_em) FROM coletas c JOIN dominios d ON d.dominio=c.dominio
          WHERE c.tipo='dados' AND coalesce(d.dados->>'na_carteira','true')='true' AND d.dados->>'status_rhid'='Ativo'""").fetchone()[0]
    green=sum(bool(r[1]) for r in rows)
    return dict(referencia=today.isoformat(),ultima_atualizacao=last.isoformat() if last else None,total=len(rows),com_comunicacao=green,sem_comunicacao=len(rows)-green,criterio='marcacao_do_dia')

def fragmento():return (ROOT/'grafico_comunicacao.html').read_text(encoding='utf-8')
def pagina_grafico(data=None):
    payload=data if data is not None else resumo_comunicacao()
    return '<!doctype html><html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Comunicação de empresas</title></head><body style="margin:0;background:#f2f6fa;font-family:Segoe UI,Arial,sans-serif;color:#183044"><main style="max-width:900px;margin:auto;padding:24px">'+fragmento()+'</main><script>window.COMUNICACAO_INICIAL='+json.dumps(payload,ensure_ascii=False).replace('</','<\\/')+';</script><script>'+(ROOT/'grafico_comunicacao.js').read_text(encoding='utf-8')+'</script></body></html>'
