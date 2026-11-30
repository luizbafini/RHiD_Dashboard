# Histórico consolidado

## Revisão 3 — Bafini.Tec e demonstração

- Marca Bafini.Tec no painel e nas saídas geradas. Nomes de clientes continuam vindo das fontes originais.
- Demonstração offline com sete clientes fictícios, filtros, gráfico e exportação CSV.
- A rota anterior e as variáveis de ambiente legadas continuam aceitas em instalações atualizadas.

## Correção de navegação do coletor

- A abertura do login tenta novamente uma vez em outro contexto para falhas transitórias e relança o navegador se ele estiver desconectado.
- O relatório técnico inclui o código da falha, o status HTTP quando disponível e o número de tentativas. As mensagens brutas do Playwright ficam fora do JSON.
- Falhas persistentes na abertura do endereço de login interrompem a rodada antes de repetir o erro nos demais domínios. A carga histórica pode ser retomada a partir dos registros já confirmados.

## v4.0 — base funcional de 23/11/2026

Este registro consolida o estado entregue em testes; não atribui datas individuais a mudanças antigas sem evidência. O manifesto `docs/BASE_V4_0_SHA256.json` registra os hashes das fontes da distribuição de referência, sem dados ou credenciais.

### Coleta e integridade

- Acesso por e-mail, escolha de revenda e empresa pelo navegador; sem API RHiD.
- Carteira apenas com Status RHiD ativo; iDSecure não participa dos controles.
- Análise cadastral separada da leitura diária de AFD: empresas, funcionários, equipamentos, modelos e iDCloud conforme acesso disponível.
- Coleta inicial com data escolhida pelo usuário, sugestão de três meses e janelas de até 31 dias; retomada de etapas pendentes.
- Atualizações incrementais D-3 até hoje, reconciliação ampliada e preservação do histórico já confirmado.
- PostgreSQL como fonte mestre; importação transacional por empresa, validação de chaves e deduplicação de marcações. Conflitos preservam dados anteriores e geram diagnóstico.
- Validação do conteúdo real antes de tratar um download como CSV; limpeza dos temporários conforme a rotina.
- Espera ampliada de exportação da revenda (180 segundos), fallback de interface validado e diagnóstico por etapa.
- Retentativas limitadas para falhas transitórias; falhas de autenticação interrompem novas tentativas. Retomada do navegador quando necessária.
- O passo 05 termina com atualização diária; se histórico já concluído, não repete a carga inteira.

### Dashboard

- Consulta por empresa/cliente e CNPJ; visão geral das empresas acessíveis.
- Funcionários ativos com/sem marcação até a coleta, cobertura diária/mensal e lista de ativos sem marcação, sem esperar o dia encerrar.
- Ausência de batidas não é classificada como falta; coleta antiga ou indisponível não entra como zero do dia.
- Inventário de REP físico, modelo em coluna separada, equipamentos/iDCloud, comunicação, autenticação e pendências conforme dados disponíveis.
- Exportação CSV da visão geral, equipamentos/iDCloud e ativos sem marcação respeitando filtros.
- Entidades HTML normalizadas; datas legíveis; documento da empresa completo e CPF/PIS de funcionários mascarados.
- Layout aplicado ao iniciar, independentemente de nova coleta; cabeçalhos no plural e rótulos Empresa.
- Gráfico de comunicação entre clientes ativos: verde quando há ao menos uma marcação de hoje disponível na coleta; vermelho quando não observada por esse critério. Não equivale a conexão física nem comprova indisponibilidade.
- Somente na janela principal, clique no segmento/legenda vermelha abre a lista filtrada de empresas sem comunicação, com pesquisa e ação de análise.
- Janela em rede 8771 somente com gráfico e última atualização; endpoint público restrito a totais, sem nomes ou controles.

### Operação e segurança

- Botões executam coleta local automaticamente. Configurações em janela própria; múltiplos agendamentos sem disparar coleta ao salvar.
- Execuções serializadas; escolha entre continuar atualização em andamento ou reiniciar desde a primeira empresa após parada segura.
- Duração da execução anterior, horário da última atualização e progresso disponíveis.
- Navegador de coleta sem janela por padrão, configurável.
- Cofre Fernet portátil com chave externa; logins visíveis e senhas mascaradas com contagem de caracteres no configurador.
- Serviço principal em loopback, validação de origem/host e chave de sessão para ações privadas.
- Instalação híbrida Windows/Linux; Python/Playwright/navegador exclusivos da instalação e downloads do uv conferidos por hash.
- Encadeamento opcional 01 → 02 → 05 → 03 somente após sucesso.
- Desinstalador 09 valida pasta, banco e usuário dedicados; bloqueia dependências compartilhadas e conexões ativas; confirmação explícita. Limpeza por helper externo permite iniciar dentro da pasta.
- Remoção opcional do PostgreSQL apenas após conferências de exclusividade. Programas compartilhados não são removidos sem escolha do usuário.
- Sobrescrita opcional não garante eliminação em SSD, nuvem ou backups; links externos não são percorridos e hardlinks não são sobrescritos.

## v4.0 / revisão de repositório 1 — 26/11/2026

- Fontes normalizadas a partir da mesma distribuição em testes, inclusive driver PostgreSQL portátil de credenciais (em lugar do driver específico da máquina de desenvolvimento).
- Retiradas coletas, backups, bancos, configurações locais, artefatos históricos, experimentos API e bibliotecas vendorizadas, após backup integral informado pelo proprietário.
- Empacotamento passa a usar lista explícita independente do empacotador legado; gera somente código em dist/.
- Utilitário manual utiliza Downloads do usuário corrente, sem caminho pessoal fixo.
- Removidos fallbacks específicos do cliente piloto no caminho manual sem banco; a rotina PostgreSQL atual de coleta permanece igual.
- Template mantém os mesmos pontos de renderização, com exemplos genéricos no lugar do nome do cliente piloto.
- Documentação, manifesto de referência, regras Git e verificador do repositório adicionados. Nenhuma coleta real foi executada nesta revisão; o banco PostgreSQL externo não foi apagado.

## Limites de validação

Testes anteriores da v4.0 usaram instalações, bancos e pastas descartáveis no Windows. Linux contém scripts equivalentes, mas instalação, dependências do sistema, serviço e limpeza ainda exigem validação completa no servidor Linux. Esta revisão não representa nova homologação ponta a ponta do site RHiD.
