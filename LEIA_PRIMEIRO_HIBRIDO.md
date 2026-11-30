# RHID Dashboard — instalação e manutenção V4.0

Pacote Windows/Linux de 23/11/2026. Não contém banco ou credenciais.
O código é o mesmo; scripts de instalação, inicialização e limpeza respeitam
cada sistema operacional. Linux de referência: Ubuntu 24.04 LTS x86-64.

## Instalação Windows

Instale o PostgreSQL (servidor e ferramentas de linha de comando). O Python
NÃO precisa estar instalado globalmente: o 01 instala uma cópia independente,
por meio do uv oficial, dentro da pasta do projeto. Requer Windows 11 ou
Windows Server 2019+, x86-64, PowerShell e acesso à internet.

Extraia em `D:\RHID_Dashboard\` e execute `01 - Instalar Dependencias.cmd`.
Ele prepara `.python`, `.venv`, `.browsers`, `.tools` e `.cache` dentro do projeto.
A distribuição uv é fixada em 0.13.9 e seu download tem SHA-256 conferido.
Depois de instalar sem erros, pergunta se deseja continuar para o 02.
O 02 concluído pergunta se deseja continuar para o 05.
O 05 concluído pergunta se deseja abrir o 03. Sim inicia o próximo passo em
outra janela e encerra a anterior quando executada por duplo clique. Não exibe
como prosseguir manualmente. Uma falha mantém a janela aberta com o resultado.

O 02 solicita data inicial (Enter sugere três meses de calendário), servidor,
porta, administrador PostgreSQL, senha, nome novo de banco e de usuário,
caminho do pg_dump e acesso RHiD. Logins ficam visíveis; senhas são mascaradas
com asteriscos e contador ao vivo. Banco e usuário padrão: `rhid_dashboard` e
`rhid_dashboard_app`. Nomes já existentes são recusados; nada é sobrescrito.

A chave Fernet é gerada automaticamente fora do projeto, em `.rhid-dashboard`
na pasta pessoal. Configuração local e registro no banco identificam a instalação
e quais recursos foram criados por ela. `.segredos/rhid.enc` e `postgres.enc`
contêm somente valores criptografados. `config/segredos.json` guarda o caminho
da chave; `BAFINI_TEC_KEY_FILE` pode indicar uma chave já existente. Quem possui
chave e cofre consegue abri-los; mantenha uma cópia segura e separada da chave.

O 05 confere os clientes ativos, empresas/unidades, funcionários e equipamentos.
Coleta o histórico escolhido em blocos de até 31 dias. Grava os dados de um
cliente somente depois de validar todos os blocos/CNPJs desse cliente. Retomar
preserva clientes confirmados e refaz os pendentes, sem duplicar pontos. Depois
executa automaticamente a atualização diária. Se o histórico já estava pronto,
executa apenas a atualização diária. Falhas temporárias têm novas tentativas
limitadas; senha recusada não provoca repetição. Ausência do formulário de login
pode reiniciar o navegador nas novas tentativas.

Cadastros e dados diários continuam separados no painel. Dados: D-3 até hoje,
com cobertura de interrupções e reconciliação periódica. Cadastros: botão
Refazer Análise Inicial, sem leitura de AFD. A apresentação é reconstruída na
abertura do serviço, sem precisar de uma nova coleta real.

## Linux

O administrador deve instalar PostgreSQL, cliente PostgreSQL, curl, tar, gzip,
ca-certificates e bibliotecas do navegador. Crie a conta `rhid`, com pasta
pessoal, e dê a ela a propriedade de `/opt/rhid-dashboard`. Extraia nessa pasta.
Como essa conta, execute `bash 01_instalar_linux.sh`. Esse script também instala
Python independente e navegador no projeto, sem alterar o Python do sistema.
Não execute todo o instalador como root. Quando necessário, o instalador solicita
a senha sudo mascarada para instalar bibliotecas; a conta precisa de autorização.
Se não tiver sudo, o administrador deve preparar as dependências previamente.

Os encadeamentos 01 -> 02 -> 05 -> 03 também existem no Linux. Em terminal Linux,
Sim substitui o processo pelo passo seguinte, na mesma sessão. Não informa o
arquivo correspondente a executar depois. As regras de coleta, banco, senha,
agendamento, diagnóstico, filtros e desinstalação são as mesmas do Windows.

Após instalar e concluir a carga, pode habilitar `rhid-dashboard.service.exemplo`
como serviço systemd, ajustando usuário e caminhos. Feche o processo manual antes
de iniciar o serviço. Para desinstalar, pare o serviço antes de rodar o 09.
O desinstalador pode parar/remover rhid-dashboard.service se ele apontar exatamente
para esta pasta. Unidades com outros nomes e tarefas Windows criadas manualmente
devem ser revisadas pelo administrador; nada de outras aplicações é removido.

## Comunicação, filtros e gráfico externo

Empresa é o nome apresentado ao usuário para cada cliente/identificador RHiD.
Os identificadores internos e as chaves do banco continuam estáveis, sem migração.
Somente Status RHiD Ativo participa da coleta e análise. iDSecure não participa.

Verde no gráfico: pelo menos um registro de ponto datado de hoje disponível na
coleta, por qualquer canal. Vermelho: nenhum registro de hoje observado. O dia
é o de Brasília. Isso não prova falta, irregularidade ou sistema offline.
A data da batida é utilizada; não é o instante exato de recepção no RHiD.

Na janela principal, a seção Comunicação por empresa possui filtro Com/Sem/Todas,
pesquisa por nome/identificador e botão Analisar que abre a consulta da empresa.
Clicar na fatia vermelha ou na legenda vermelha leva à lista já filtrada.
Última marcação e última coleta são exibidas; coleta antiga recebe destaque.

Painel operacional: `http://127.0.0.1:8770/`, somente no próprio computador.
Outro computador pode acessar apenas o gráfico: `http://IP-DO-SERVIDOR:8771/`.
A opção pode ser ligada/desligada em Configurações, com efeito ao salvar.
Instalações novas deixam essa opção ligada. O painel informa se a porta abriu.
A janela externa contém só gráfico e data/hora; o clique/filtro e os nomes das
empresas NÃO são expostos nela. API pública somente de totais:
`http://IP-DO-SERVIDOR:8771/api/comunicacao`.
A API com nomes de empresas exige a chave da sessão e fica no painel local.

TCP 8771 deve ser liberada apenas para a rede desejada pelo administrador.
Nenhuma regra de firewall é alterada automaticamente. Não exponha PostgreSQL
ou o painel operacional na internet. Administração remota Linux pode usar túnel:
`ssh -L 8770:127.0.0.1:8770 usuario@servidor`.

## Desinstalação

Feche 03, 05 e conexões do pgAdmin ao banco. Execute
`09 - Desinstalar Dashboard.cmd` (Windows) ou `bash 09_desinstalar_linux.sh`.
O script NÃO desinstala nada por ser copiado: pede administrador PostgreSQL,
mostra os alvos e exige digitar o nome exato do banco antes da exclusão.

Valida nome da pasta, assinatura do projeto, proprietário, privilégios da role,
conexões ativas, dependências em outros bancos e manifesto local/banco.
Recusa bancos/roles do sistema, role administrativa ou compartilhada e banco em
uso. Versões anteriores sem manifesto exigem confirmação adicional após conferir
assinatura e proprietário. Não usa DROP FORCE nem DROP OWNED/CASCADE.

Exclui somente o banco e usuário configurados. Depois agenda a remoção da pasta
inteira, incluindo históricos, backups locais, cofres, Python, Playwright e
navegador locais. A chave externa criada por essa instalação pode ser removida
se o usuário confirmar; não remova uma chave que compartilhou com outra instalação.

A limpeza pode ser iniciada DENTRO da pasta: um auxiliar temporário fora dela
aguarda o Python encerrar. No Windows, o CMD muda para TEMP antes de sair.
Junções e links são removidos como vínculos, sem percorrer seus destinos.
Um relatório fica na pasta temporária indicada no terminal. Se um arquivo estiver
travado ou houver falha de permissão, consulte esse relatório: não declare a
pasta removida até conferir. Não é um bypass de permissões do sistema.

O usuário escolhe sobrescrever arquivos regulares antes de removê-los (operação
similar à finalidade do SDelete), ou apenas remover. Não há garantia de eliminação
física em SSD, nuvem, snapshots ou backups; não há limpeza do espaço livre do disco.
Arquivos com múltiplos hardlinks não são sobrescritos, para preservar outras
referências ao conteúdo; o vínculo dentro da pasta é removido. A remoção de banco
também não elimina cópias anteriores em backups externos/WAL.

PostgreSQL: a remoção do programa é opcional e só é oferecida se o cluster local
não apresentar outros bancos de usuário, roles próprias, dados no banco postgres
ou sessões, e houver somente um serviço/cluster identificado. Em dúvida, preserva.
Windows abre o desinstalador oficial correspondente ou Programas e Recursos para
revisão. Linux oferece remoção da versão via apt/sudo. Não apaga PostgreSQL remoto.
Se PostgreSQL for preservado, seu serviço e instalação continuam no computador.

Instalações antigas com Python externo: Playwright do Python base é verificado;
se encontrado fora do projeto, sua remoção exige escolha explícita e não remove
outros pacotes nem caches compartilhados. No Windows, pode abrir Programas e
Recursos para revisar a remoção do Python externo. No Linux o Python do sistema
é preservado. Nas novas instalações, todo o Python usado pelo Dashboard é local,
então a remoção da pasta já o remove sem mexer em Python de outras aplicações.

## Atualizar instalação híbrida existente

Use o ZIP de atualização V4.0 somente sobre a instalação híbrida existente.
Feche o serviço, extraia, execute 01 para criar o runtime local, responda N
quando oferecer o 02 e execute 03. A configuração já existe; não deve ser refeita.
Banco, chave, cofres e agendamentos existentes são preservados. Não refaça o 02.
Para uma instalação nova use pasta vazia e nomes de banco/role livres. Excluir
somente a pasta não remove o banco/role do PostgreSQL; o 09 trata a remoção completa.

## Diagnóstico e validação

Falhas gerais do 05: `diagnosticos/coleta_execucao_05.json`; falhas por empresa:
`coleta_IDENTIFICADOR.json`; rotina do painel: `coleta_execucao_servico.json`.
Os logs não incluem senhas, mensagens brutas de bibliotecas ou CPF/PIS dos pontos.

Testado no Windows com dados sintéticos: runtime independente real instalado e
reinstalado, navegador local, nove caminhos de encadeamento, desinstalação de banco
e role em cluster descartável, recusa de conexões/role compartilhada, limpeza
externa e preservação de destino de junção, filtro e clique no gráfico principal,
proteção da janela externa e exportações. Nenhuma instalação real do usuário foi
apagada, e nenhum PostgreSQL/Python global foi removido nesses testes.
Linux: scripts e código incorporam as mesmas funcionalidades; sintaxe pode ser
conferida aqui, mas execução completa no servidor Linux AINDA PRECISA DE VALIDAÇÃO.

Referências: https://docs.astral.sh/uv/guides/install-python/
https://playwright.dev/python/docs/browsers
https://learn.microsoft.com/en-us/sysinternals/downloads/sdelete
