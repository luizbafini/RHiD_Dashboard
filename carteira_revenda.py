"""Alternativa à exportação: somente relação completa e validada da tela."""
import re

def validar_tela(diagnosis,total_linhas):
    if not diagnosis or len(diagnosis)!=total_linhas:raise ValueError('Relação de clientes incompleta; carteira anterior preservada.')
    domains=[r.get('dominio','') for r in diagnosis]
    if len(set(domains))!=len(domains) or not all(re.fullmatch('[A-Za-z0-9_-]+',d) for d in domains):raise ValueError('Domínios inválidos ou duplicados na tela; carteira anterior preservada.')
    if any(not r.get('nome') or not r.get('status_rhid') for r in diagnosis):raise ValueError('Nome ou Status RHiD ausente na tela; carteira anterior preservada.')
    return [{'Domínio':r['dominio'],'Nome':r['nome']} for r in diagnosis]

def obter_carteira(diagnosis,total_linhas,baixar,aviso):
    from playwright.sync_api import TimeoutError
    screen=validar_tela(diagnosis,total_linhas)
    try:download=baixar()
    except TimeoutError as ex:
        aviso(ex)
        return screen,'Relação completa conferida na tela da revenda; download CSV não recebido'
    if not download or len(download)!=len(screen) or {r.get('Domínio') for r in download}!={r['Domínio'] for r in screen}:
        raise ValueError('CSV e relação da tela não conferem; carteira anterior preservada.')
    return download,'CSV de clientes e Status RHiD conferido na tela da revenda'
