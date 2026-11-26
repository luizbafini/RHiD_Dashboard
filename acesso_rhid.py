"""Acesso RHiD opcionalmente protegido por DPAPI; nunca incluído no pacote."""
from pathlib import Path
import getpass,json,sys
ROOT=Path(__file__).resolve().parent
FILE=ROOT/'.segredos/rhid.dpapi'

def obter_acesso():
    if (ROOT/'.segredos/rhid.enc').exists():
        from credenciais_portateis import carregar
        value=carregar('rhid')
        if not isinstance(value,dict) or set(value)!={'email','password'}:raise RuntimeError('Cofre RHiD inválido.')
        return value
    if FILE.exists():
        from credenciais_windows import recuperar
        value=json.loads(recuperar(FILE.read_bytes()))
        if not isinstance(value,dict) or set(value)!= {'email','password'}:raise RuntimeError('Acesso protegido inválido; execute 04 - Configurar Acesso RHiD.cmd.')
        return value
    from entrada_terminal import acesso_rhid
    return acesso_rhid()

def salvar_validado(value,tester,protect=None,destination=None):
    value={'email':value['email'].strip(),'password':value['password']}
    if not value['email'] or not value['password']:raise ValueError('Preencha e-mail e senha.')
    tester(value) # Só persiste se o site confirmar o login.
    if protect is None:
        from credenciais_windows import proteger
        protect=proteger
    target=destination or FILE;target.parent.mkdir(parents=True,exist_ok=True)
    encrypted=protect(json.dumps(value,ensure_ascii=False))
    temporary=target.with_suffix('.tmp');temporary.write_bytes(encrypted);temporary.replace(target)

def main():
    print('Feche o serviço do dashboard antes de continuar.')
    print('O acesso será validado no site e salvo protegido pela sua conta Windows.')
    from entrada_terminal import acesso_rhid
    value=acesso_rhid()
    def validate(secret):
        from coletor_navegador import ColetorSite
        bot=ColetorSite(secret,lambda s:None,headless=False)
        try:
            if not bot.login():raise RuntimeError('O site não retornou os domínios do usuário; acesso não salvo.')
        finally:bot.close()
    salvar_validado(value,validate)
    print('Acesso validado e salvo protegido. Abra 03 - Iniciar Dashboard.cmd usando esta mesma conta Windows.')

if __name__=='__main__':
    try:main()
    except Exception as ex:
        from coletor_navegador import FalhaColeta
        print(str(ex) if isinstance(ex,(FalhaColeta,ValueError)) else 'Não foi possível validar ou proteger o acesso. Nenhuma nova credencial foi salva. Confira o login manual no RHiD.')
        sys.exit(1)
