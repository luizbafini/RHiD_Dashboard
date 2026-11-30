# Bafini.Tec | RHiD Dashboard

Dashboard local de acompanhamento de ponto, com coleta pelas telas do RHiD via Playwright, persistência PostgreSQL e interface web. Não utiliza a API de integração do RHiD.

## Demonstração

Baixe ou clone o repositório pelo GitHub e abra [demo/index.html](demo/index.html)
em um navegador. As sete empresas, os documentos e as marcações são fictícios.
Os filtros, o gráfico de comunicação e os três CSVs funcionam offline e usam a
referência fixa de 26/11/2026, às 10h30 em Brasília.

Execute `python demo/gerar.py` para regravar o HTML após alterações nos componentes.
Para servir a demo localmente, use `python -m http.server 8080 --directory demo`.

## Versão

Base funcional **v4.0**, revisão de repositório **3 (30/11/2026)**.

- [Histórico e funcionalidades preservadas](CHANGELOG.md)
- [Instalação Windows/Linux e manutenção](LEIA_PRIMEIRO_HIBRIDO.md)
- [Segurança e arquivos locais](SECURITY.md)
- [Organização e validação](docs/REPOSITORIO.md)

## Instalar

Use uma pasta de instalação separada do checkout, sem compartilhamento público. Instale o PostgreSQL e extraia nela um pacote gerado por este repositório. Não transporte bancos ou credenciais junto com o código.

Windows: execute `01 - Instalar Dependencias.cmd`. Ao concluir cada etapa com sucesso, responda S para seguir para 02 (configuração), 05 (coleta inicial) e 03 (iniciar). Linux: `bash 01_instalar_linux.sh`, com a mesma sequência. A referência Linux é Ubuntu 24.04 LTS x86-64; teste completo no Linux ainda pendente.

O instalador cria Python, ambiente virtual e navegador exclusivos na pasta da instalação. O PostgreSQL é instalado à parte. A chave do cofre fica fora da instalação, conforme o configurador. Nunca publique essa chave.

Interface principal: `http://127.0.0.1:8770`. Gráfico somente leitura em rede: porta 8771, quando habilitada nas configurações. Não exponha a interface principal à internet.

## Gerar pacotes

Com Python disponível, execute:

```console
python preparar_pacote_hibrido.py
python verificar_repositorio.py
```

Os ZIPs de instalação e atualização ficam em `dist/`, ignorada pelo Git. A lista explícita `FONTES_DISTRIBUICAO.json` impede incluir dados locais. Para atualizar uma instalação híbrida existente, feche o serviço, extraia o pacote, execute 01 e responda N à oferta de executar 02; depois abra 03. Não recrie banco ou credenciais numa atualização comum.

## Desenvolvimento

Use um ambiente virtual e dependências de `requirements.txt`; não use dados reais como fixtures. Execute `python testar_agendamento.py` com dependências instaladas para verificar agenda e reinício sem RHiD real. `python verificar_repositorio.py` verifica fontes, imports locais, privacidade básica e conteúdo dos pacotes sem depender de PostgreSQL ou acesso ao RHiD.

Uma instalação nova exige configuração e coleta inicial. Consulte a [licença MIT](LICENSE).
