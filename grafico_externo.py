"""Servidor opcional de rede: expõe exclusivamente o gráfico e seus totais."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json,threading,socket
from comunicacao_clientes import resumo_comunicacao,pagina_grafico

class Visualizacao(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        if self.path in ('/','/comunicacao','/comunicacao.html'):
            try:body=pagina_grafico();typ='text/html';status=200
            except Exception:body='Gráfico indisponível';typ='text/plain';status=503
        elif self.path=='/api/comunicacao':
            try:body=json.dumps(resumo_comunicacao(),ensure_ascii=False);typ='application/json';status=200
            except Exception:body='{}';typ='application/json';status=503
        else:body='Não encontrado';typ='text/plain';status=404
        data=body.encode('utf-8');self.send_response(status);self.send_header('Content-Type',typ+'; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Access-Control-Allow-Origin','*');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data)
    def do_POST(self):self.send_error(405)

def iniciar(enabled):
    if not enabled:return None
    server=ThreadingHTTPServer(('0.0.0.0',8771),Visualizacao)
    threading.Thread(target=server.serve_forever,daemon=True).start();return server

_server=None
_mutex=threading.Lock()
_erro=None

def configurar(enabled):
    global _server,_erro
    with _mutex:
        _erro=None
        if enabled and _server is None:
            try:_server=iniciar(True)
            except OSError as ex:_erro='Não foi possível abrir a porta 8771 (código '+str(getattr(ex,'winerror',None) or ex.errno)+'). Confira porta em uso e permissões de rede.'
        elif not enabled and _server is not None:
            _server.shutdown();_server.server_close();_server=None
    return estado()

def estado():
    urls=['http://127.0.0.1:8771/'] if _server else []
    if _server:
        try:
            ips=sorted({r[4][0] for r in socket.getaddrinfo(socket.gethostname(),8771,socket.AF_INET) if not r[4][0].startswith('127.')})
            urls.extend('http://'+ip+':8771/' for ip in ips)
        except OSError:pass
    return dict(ativo=_server is not None,porta=8771,urls=urls,erro=_erro)
