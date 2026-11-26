"""Relatório técnico sem texto bruto de exceções, registros de ponto ou segredos."""
from pathlib import Path
from datetime import datetime
import traceback,json,re
ROOT=Path(__file__).resolve().parent

def registrar(domain,ex,etapa=None,tela=None):
    domain=domain if re.fullmatch('[A-Za-z0-9_-]+',domain or '') else 'execucao'
    chain=[];seen=set();current=ex
    while current is not None and id(current) not in seen and len(chain)<8:
        seen.add(id(current))
        entry=dict(tipo=type(current).__name__,pilha=[dict(arquivo=Path(f.filename).name,linha=f.lineno,funcao=f.name) for f in traceback.extract_tb(current.__traceback__)])
        state=getattr(current,'sqlstate',None)
        if isinstance(state,str) and re.fullmatch('[A-Z0-9]{5}',state):entry['sqlstate']=state
        chain.append(entry);current=current.__cause__ or current.__context__
    message=str(ex)
    known={'Empresa do banco não encontrada ou ambígua no seletor; revisar análise inicial':'EMPRESA_NAO_ENCONTRADA_OU_AMBIGUA','Colunas do relatório AFD não reconhecidas':'COLUNAS_AFD_NAO_RECONHECIDAS','A exportação gerou um PDF real, não CSV':'PDF_RECEBIDO_EM_VEZ_DE_CSV'}
    code=known.get(message)
    if 'strict mode violation' in message.lower():code='SELETOR_COM_MULTIPLOS_RESULTADOS'
    safe_screen={k:v for k,v in (tela or {}).items() if k in ('rota','formulario_email','formulario_senha','pagina_pronta','quantidade_radios','pagina','angular_presente','angular_inicializado','status_documento','falhas_recursos','erros_javascript') and isinstance(v,(str,int,bool))}
    payload=dict(versao='coleta-v4.0',dominio=domain,etapa=etapa or 'cadastro ou navegação',codigo=code,tela=safe_screen,data_hora=datetime.now().astimezone().isoformat(),excecoes=chain)
    target=ROOT/'diagnosticos'/('coleta_'+domain+'.json')
    try:
        target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf-8')
        return str(target)
    except OSError:return 'Não foi possível gravar o diagnóstico; confira permissões na pasta do projeto.'
