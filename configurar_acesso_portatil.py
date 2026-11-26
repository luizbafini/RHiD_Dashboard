"""Valida o acesso no site e salva somente no cofre portátil."""
import getpass
from credenciais_portateis import salvar

def main():
    from postgres_local import iniciar
    iniciar() # Impede troca durante coleta/serviço.
    from entrada_terminal import acesso_rhid
    secret=acesso_rhid()
    if not all(secret.values()):raise ValueError('Preencha e-mail e senha.')
    from coletor_navegador import ColetorSite
    bot=ColetorSite(secret,lambda _:None,headless=True)
    try:
        if not bot.login():raise RuntimeError('Login não confirmado; credencial anterior preservada.')
    finally:bot.close()
    salvar('rhid',secret);print('Acesso validado e salvo no cofre portátil.')

if __name__=='__main__':
    try:main()
    except Exception:print('Acesso não salvo. Confira o login, a chave e se o serviço está fechado.');raise SystemExit(1)
