# Notes — Qualificar o vault local e a primeira entrada de catálogo

**Data** 2026-12-28 · **Estado** planejado · **Primeiro alvo** Linux x86-64

Uma instalação limpa do Percival inicia o Notes com um vault vazio, dedicado
e pronto para uso. Um usuário pode depois selecionar seu próprio vault. Notes
é o piloto Percival do Plano 4 da IaC e a primeira entrada a disponibilizar no
índice pelo Plano 3. O digest homologado abastece a loja e o instalador.
[Plano 18 do Percival](../../../nanobot/docs/plans/18-2026-12-28-percival-runtime-mcps-incluidos.md) ·
[Plano 20 do Percival](../../../nanobot/docs/plans/20-2026-12-28-percival-skill-configuracao-mcps.md) ·
[Plano 4 da IaC](../../../positronic-bean-IaC/docs/plans/04-percival-mcp-agentico.md) ·
[Estratégia PBLabs](../../../positronic-bean-IaC/docs/PBLabs_MCP_Distribution_Services_Strategy_v2.0.md)

## Ordem de entrega

Concluir o perfil, publicar a imagem autorizada, homologar o pull por digest em
uma receita Docker independente e entregar a ficha e os metadados candidatos
à fase 1 do Plano 18. A etapa 3.2 é a entrega de origem. A integração pelo
gestor e pelo instalador usa a imagem já entregue. A qualificação e promoção da
loja, na etapa 3.3, ocorrem quando a prova de catálogo estiver disponível.

## Ponto de partida

No checkout `db40fbd`, o produto declara `0.1.5` com OKF v0.2 e
`ripgrep` na imagem. O entrypoint exige um mount real e gravável em
`/vault`, e o usuário padrão é `65532:65532`. Há histórico de imagens
locais validadas pelo Positronic e de uma variante offline. A candidata
pública parte do Dockerfile canônico e recebe prova própria no Percival.
O índice tem manifesto em `0.1.5` e ainda precisa de `server.json`.
[Manifesto do índice](../../../pblabs-mcp-index/servers/notes/pblabs.app.yaml) ·
[Imagem e entrypoint](../../Dockerfile) · [Entrypoint](../../docker_entrypoint.py) ·
[Histórico do Positronic](../../README.md#managed-runtime-authoritative)

## Perfil de execução e mudanças

- [ ] **1.1 · Provisionar um vault funcional.** Provar startup com
  `/vault` novo, UID/GID `65532:65532` ou ACL equivalente, e rede
  `none`. Confirmar que o único bind persistente gravável é o vault.
  Validar o perfil de raiz somente leitura mais scratch limitado quando
  exercitado na receita de origem, pois o perfil histórico do Positronic
  usava raiz gravável. Exercitar mount ausente, link inválido e escrita
  negada. O instalador cria apenas a raiz dedicada e a configuração guiada
  pode escolher uma raiz existente previamente validada.
- [ ] **1.2 · Proteger formato e persistência.** Registrar quais tipos de
  vault e transições são compatíveis com OKF v0.2. Verificar leitura de
  conteúdo legado sem reescrita e que conteúdo novo exige `type`. Reusar
  os testes de fronteira de paths, permissões e atomicidade. Provar
  `notes_write`, `notes_read` e `notes_search` com dados sintéticos.
  Confirmar manutenção do envelope de dados não confiáveis. Validar saída
  da imagem sem acesso à rede e o comportamento de busca com `ripgrep`
  incluso, sem depender do binário do cliente.
  [OKF e migração](../../README.md#okf-v02-and-migration) ·
  [Smoke stdio](../../tests/smoke_stdio.py)
- [ ] **1.3 · Ensaiar ciclo e recuperação com fixtures.** Verificar
  `notes_get_status`, persistência após recriar o container, EOF, sinais e
  init único. Fazer backup de um vault sintético e restaurar em destino
  separado, comparando checksum e permissões. Exercitar A→B→A com a
  receita Docker e registrar se o retorno precisa restaurar dados.
  Encaminhar esse caso ao Plano 18 para confirmação pelo gestor. Usar a configuração e o gestor do
  Positronic somente para evidência no escopo daquele produto.
  [Backup e restore](../../README.md#vault-backup-and-restore) ·
  [Teste de entrypoint](../../tests/test_docker_entrypoint.py) ·
  [Contrato de lifecycle](../../README.md#container-lifecycle-contract)
- [ ] **1.4 · Reusar CI e evidência de segurança.** Partir dos testes e
  conformance do Dockerfile canônico, documentação e blockers vigentes
  de segurança do projeto. Qualificar só a variante pública deste plano.
  Associar scan e SBOM ao candidato exato e reavaliar os registros
  históricos de CVE/VEX caso o artefato ou as condições tenham mudado.
  [CI Docker](../../.github/workflows/ci.yml) ·
  [Revisão da IaC](../../../positronic-bean-IaC/docs/reports/2026-10-27-percival-notes-mcp-iac-readiness-report.md)

## Publicação da imagem no Docker Hub

- [ ] **2.1 · Preparar a candidata.** Confirmar a identidade canônica do GitHub e o
  repositório público oficial no Docker Hub antes de fixar os labels OCI e o workflow.
  Definir a versão em `pyproject.toml` para o SHA limpo selecionado. Usar somente
  `linux/amd64` no primeiro marco e registrar bases, lock, versão, revisão, plataforma
  e licença. Normalizar a tag Git `vX.Y.Z` para a tag OCI `X.Y.Z`. Se uma tag já
  publicada estiver associada a outros bytes, selecionar nova versão.
- [ ] **2.2 · Qualificar em CI.** Reusar os jobs de teste/build existentes. Rodar
  conformance MCP, scan de vulnerabilidades e segredos e gerar SBOM da candidata
  exata. Registrar a versão do scanner e do banco, a identidade do artefato e a
  disposição aplicável às descobertas. A CI de mudanças faz build local no runner.
  O caminho de publicação usa a tag autorizada, workflow protegido e credencial
  com escopo de push apenas para o destino aplicável no ambiente de release.
- [ ] **2.3 · Publicar a candidata autorizada.** Promover a imagem qualificada pelo
  workflow protegido. Vincular o artefato que passou nos gates ao manifesto OCI
  efetivamente publicado. Registrar repositório, tag, digest publicado e, quando
  aplicável, digest do manifesto da plataforma e image ID em campos próprios.
  Reter a procedência do build conforme o workflow de release.
  Se o pipeline reconstruir a imagem para a release, aplicar os gates aos bytes
  dessa build. A decisão de Bill pode cobrir o lote e a promoção do índice.
- [ ] **2.4 · Homologar o pull público.** Em Engine limpo, fazer pull anônimo pelo
  digest e pela plataforma do produto, verificar labels e executar
  `initialize`, `tools/list` e a prova de origem abaixo, com o perfil da
  imagem aplicado diretamente no Engine. Reusar o resultado
  no contrato de release e conservar os digests necessários para rollback.
  Classificar erros de acesso/digest e repetir HTTP 429 com backoff limitado
  sobre o mesmo pin. [Plano 3 da IaC](../../../positronic-bean-IaC/docs/plans/03-loja-mcp-docker-hub.md#3-publicar-no-docker-hub)

## Metadados reutilizados pelo instalador e pela futura loja

- [ ] **3.1 · Fechar os metadados de distribuição.** Reusar as entradas no
  `pblabs-mcp-index`, o schema externo de `server.json` pinado em
  `2025-12-11` e a extensão operacional `pblabs.app.yaml` 0.2. Conferir
  identidade MCP e de catálogo, publisher, licença, versão, transporte `stdio`,
  pacote `oci` com referência por digest, plataforma e parâmetros do perfil.
  Na ficha, documentar efeitos das tools, mounts, rede, segredos por
  referência, atualização e restauração. Registrar somente compatibilidade exercitada.
- [ ] **3.2 · Entregar a ficha de release ao Percival.** Registrar ID estável,
  referência OCI, versão, digest, plataforma, perfil efetivo e evidências da
  etapa 2. Entregar à fase 1 do Plano 18 antes da refatoração do runtime e
  manter a referência para o Plano 19. O bundle atestado por `positronic-apps`
  fixa o digest do Docker Hub diretamente.
- [ ] **3.3 · Qualificar e promover a entrada na loja.** Após a entrega de
  origem, provar a aquisição e a instalação pelo gestor com snapshot isolado
  e pinado, conforme os Planos 3 e 4 da IaC. Reusar as provas de runtime que
  se aplicarem ao mesmo digest e perfil. A promoção registra a versão
  homologada em `review.status: approved` e `approved_release`, atualiza
  `catalog.yaml` e valida `catalog.py --check`, os hashes e a suíte do índice.
  Docker MCP Catalog e GitHub Pages são canais opcionais.
  [Contrato do app](../../../positronic-bean-IaC/docs/mcp-app-contract.md) ·
  [Índice PBLabs](../../../pblabs-mcp-index/README.md) ·
  [Distribuição do bundle](../../../positronic-apps/README.md) ·
  [Plano 19](../../../nanobot/docs/plans/19-2026-12-28-percival-instalador-mcps-incluidos.md)

## Aceite específico

- [ ] **Origem.** O digest público passa protocolo e `notes_get_status` com a rede
  desativada. Uma escrita sintética sobrevive à recriação e o vault de
  backup é restaurado em caminho isolado com conteúdo e permissões
  verificados.
- [ ] **Integração no Percival.** O piloto exercita leitura por prompt do agente após instalação
  limpa. Reexecução, desativação, reativação e troca da composição
  preservam o vault e o estado desejado. Anotar a revisão e o digest
  dessa prova na ficha.
- [ ] **Metadados e loja.** Criar `server.json` para a entrada `pblabs.percival-notes`.
  O perfil publicado declara apenas o vault, sem egress ou segredo.
  Entregar o digest, a plataforma e a prova de origem pela etapa 3.2.
  Referenciar a prova do piloto após a integração e promover a primeira
  entrada pelo fluxo do Plano 3 da IaC.
