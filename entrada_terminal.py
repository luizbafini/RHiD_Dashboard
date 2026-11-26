"""Entrada interativa: e-mail visível e senha com máscara, sem eco do segredo."""
import os,sys

def _editar(read,write):
    chars=[];width=0
    def render():
        nonlocal width
        text='*'*len(chars)+' ('+str(len(chars))+' caracteres)'
        extra=max(0,width-len(text))
        write('\b'*width+text+' '*extra+'\b'*extra);width=len(text)
    render()
    while True:
        ch=read()
        if ch is None:continue
        if ch in ('\r','\n'):
            write('\n');return ''.join(chars)
        if ch=='\x03':raise KeyboardInterrupt
        if ch in ('','\x04'):raise EOFError('Entrada encerrada')
        if ch in ('\b','\x7f'):
            if chars:chars.pop();render()
        elif ch=='\x15':
            chars.clear();render()
        elif ch.isprintable():chars.append(ch);render()

def senha_mascarada(prompt='Insira Senha de Acesso do RHiD: '):
    if not sys.stdin.isatty() or not sys.stdout.isatty():raise RuntimeError('Abra o configurador em um terminal interativo para digitar a senha com máscara.')
    def write(s):sys.stdout.write(s);sys.stdout.flush()
    write(prompt)
    if os.name=='nt':
        import msvcrt
        def read():
            ch=msvcrt.getwch()
            if ch in ('\x00','\xe0'):msvcrt.getwch();return None
            return ch
        try:return _editar(read,write)
        except BaseException:write('\n');raise
    import termios,select
    fd=sys.stdin.fileno();before=termios.tcgetattr(fd);after=termios.tcgetattr(fd)
    after[3]&=~(termios.ECHO|termios.ICANON);after[6][termios.VMIN]=1;after[6][termios.VTIME]=0
    def read():
        ch=sys.stdin.read(1)
        if ch=='\x1b':
            # Ignora sequências de navegação sem adicioná-las ao segredo.
            while select.select([sys.stdin],[],[],0.03)[0]:sys.stdin.read(1)
            return None
        return ch
    try:
        termios.tcsetattr(fd,termios.TCSADRAIN,after)
        return _editar(read,write)
    finally:termios.tcsetattr(fd,termios.TCSADRAIN,before)

def acesso_rhid():
    return dict(email=input('Insira E-mail de Acesso do RHiD: ').strip(),password=senha_mascarada())
