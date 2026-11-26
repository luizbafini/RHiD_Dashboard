# Segurança

Não versionar cadastros, AFDs, documentos de funcionários, CSVs, páginas preenchidas, imagens de clientes, backups, logs reais, senhas ou chaves. Não inserir credenciais em código, testes, issues ou argumentos de linha de comando.

O .gitignore protege diretórios de operação, mas não protege conteúdo sensível colado num arquivo de código. Sempre revise `git diff --cached` antes do commit. Arquivos já rastreados não são removidos do histórico pelo .gitignore.

Instale e execute em pasta separada do checkout, com permissões restritas. As dependências locais (.python, .venv, .browsers, .tools, .cache) não entram no pacote nem no Git; o instalador as cria na pasta da instalação. Coletas, relatórios, configurações e cofres são gerados apenas durante o uso e permanecem ignorados. A chave Fernet fica fora do projeto; mantenha backup seguro separado. Quem possui cofre e chave pode descriptografar as credenciais.

A interface 8770 é local. A 8771 publica somente gráfico/totais de leitura, quando habilitada. Use rede confiável e regras de firewall adequadas; não encaminhe essas portas para a internet. Ausência de registros não comprova falta ou falha de comunicação.

A limpeza desta revisão removeu arquivos da pasta, sem apagamento seguro de cópias OneDrive, lixeira, backups ou do banco PostgreSQL externo. O backup integral informado pelo proprietário continua sob sua responsabilidade.

Não publique vulnerabilidades com informações reais de clientes. Use dados sintéticos em qualquer reprodução.
