"""Instala bibliotecas do navegador via sudo, com senha mascarada em memória."""
import os,sys,subprocess,getpass
from entrada_terminal import senha_mascarada

def executar_administrativo(command):
    if os.geteuid()==0:return subprocess.run(command).returncode
    test=subprocess.run(['sudo','-n','true'],capture_output=True)
    if test.returncode==0:return subprocess.run(['sudo','-n',*command]).returncode
    print('Autorização administrativa Linux para executar o procedimento solicitado. Usuário:',getpass.getuser())
    password=senha_mascarada('Senha de acesso administrativo Linux: ')
    return subprocess.run(['sudo','-S','-p','',*command],input=password+'\n',text=True).returncode

def main():
    return executar_administrativo([sys.executable,'-m','playwright','install-deps','chromium'])

if __name__=='__main__':raise SystemExit(main())
