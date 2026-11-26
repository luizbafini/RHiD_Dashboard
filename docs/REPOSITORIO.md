# Organização do repositório

## Separação

- Raiz: código da distribuição, scripts Windows/Linux, template e recursos do dashboard.
- FONTES_DISTRIBUICAO.json: lista fechada de arquivos permitidos em um pacote.
- VERSAO_PACOTE.json: versão funcional e revisão de organização.
- docs/BASE_V4_0_SHA256.json: referência dos hashes antes da limpeza; não contém conteúdo dos clientes.
- docs/INVENTARIO_LIMPEZA.json: nomes dos itens existentes antes da limpeza, sem seu conteúdo.
- dist/: ZIPs recriáveis, ignorados pelo Git.
- Configuração, cofre, dados, entregas e dependências: criados na instalação e ignorados; não são distribuídos pré-preenchidos.

## Validação

`python verificar_repositorio.py` deve passar antes de empacotar/publicar. Compila fontes sem executá-las, confere imports locais esperados, impede diretórios privados em pacotes, detecta identificadores longos suspeitos nas fontes distribuídas e valida hashes/CRC dos ZIPs. Isso complementa a revisão humana; não é uma garantia universal contra vazamento.

`python testar_agendamento.py` exige dependências instaladas, usa apenas empresas sintéticas e não conecta ao RHiD/PostgreSQL. O teste do gráfico também usa respostas sintéticas, mas precisa do navegador Playwright instalado.

O banco, as credenciais, o acesso real RHiD e o servidor Linux devem ser homologados em ambiente de instalação separado. Não teste desinstalação em banco de produção.

## GitHub

Crie o repositório com visibilidade escolhida pelo proprietário, confira os arquivos apresentados pelo Git e revise o diff antes de publicar. Não há commit, remote ou publicação automática. Não foi escolhida uma licença; adicionar uma exige decisão do proprietário.

## Histórico removido

Foram retirados experimentos API, scripts e testes dependentes de clientes reais, exportações, bases antigas, arquivos de configuração da máquina e pacotes anteriores. O backup integral foi informado pelo proprietário. O banco PostgreSQL externo à pasta não foi removido. Consulte CHANGELOG.md para a consolidação funcional preservada.

A referência conserva hashes originais e hashes das fontes preservadas com quebras normalizadas para LF. Assim o verificador funciona após checkout Windows/Linux, sem confundir conversão CRLF/LF com mudança de código.
