# Notes — Qualificar a imagem oficial e integrar ao Percival

**Data** 2026-12-28 · **Revisão** 2026-12-30 · **Estado** planejado · **Primeiro alvo** `linux/amd64`

A entrega de origem é a imagem oficial do Notes no Docker Hub, homologada
por digest, com ficha de release e metadados candidatos para a fase 1 do
Plano 18. O Plano 18 qualifica o runtime gerenciado e repassa o mesmo
digest ao Plano 19 para o bundle atestado do instalador. Uma instalação
limpa provisiona um vault vazio e dedicado, e o Notes aparece como
**Pronto** após o teste de protocolo e uma leitura segura. O Plano 20
permite selecionar explicitamente um vault existente e testar a
configuração efetiva. A qualificação e a promoção na loja seguem os
Planos 03 e 04 da IaC. Docker MCP Catalog, claim no MCP Registry oficial
e `linux/arm64` ficam para outro ciclo.

[Percival 18 — Runtime](../../../nanobot/docs/plans/18-2026-12-28-percival-runtime-mcps-incluidos.md) ·
[Percival 19 — Instalador](../../../nanobot/docs/plans/19-2026-12-28-percival-instalador-mcps-incluidos.md) ·
[Percival 20 — Configuração](../../../nanobot/docs/plans/20-2026-12-28-percival-skill-configuracao-mcps.md) ·
[IaC 03 — Loja](../../../positronic-bean-IaC/docs/plans/03-loja-mcp-docker-hub.md) ·
[IaC 04 — Percival MCP](../../../positronic-bean-IaC/docs/plans/04-percival-mcp-agentico.md)

## Ponto de partida

- O checkout declara a versão de desenvolvimento `0.1.5`, com OKF v0.2 e
  `ripgrep`. O Dockerfile canônico usa Python 3.12 e executa como
  `65532:65532`. O entrypoint exige um diretório montado com permissões
  de leitura, escrita e travessia. `/vault` é o caminho padrão e o alvo
  deste perfil. O override `PERCIVAL_NOTES_VAULT_PATH` fica fora da
  configuração da primeira release.
  A CI roda a suíte Python, constrói para `linux/amd64` e gera manifesto
  de build e SBOM. A sondagem Docker usa `tmpfs` em `/vault`, verifica
  `initialize`, `tools/list`, a presença de `notes_get_status` e a saída
  por EOF. A chamada de `notes_get_status` e a persistência por bind são
  cobertas pelo smoke optativo em `tests/smoke_stdio.py`. O caller e o
  smoke específicos para release ainda precisam ser preparados.
  [Versão](../../pyproject.toml) · [Dockerfile](../../Dockerfile) ·
  [Entrypoint](../../docker_entrypoint.py) · [CI](../../.github/workflows/ci.yml)
- O remote local e os labels OCI apontavam para
  `bill-kopp-ai-dev/percival-notes-mcp`; a origem canônica prevista é
  `p-bean-labs/percival-notes-mcp` e o destino é
  `docker.io/pbeanlabs/percival-notes-mcp`. O alinhamento foi feito na
  etapa 2 (2.1). O índice já tem a entrada `pblabs.percival-notes` em
  `manifest-approved`, na versão `0.1.5`, com o bind obrigatório em
  `/vault` e ainda sem `server.json`.
  [Manifesto do Notes](../../../pblabs-mcp-index/servers/notes/pblabs.app.yaml)
- A qualificação do Positronic de 2026-11-12 registrou conformance, smoke
  MCP e 118 testes contra a imagem fixada na revisão 26. O pin e a
  variante offline pertencem ao histórico local. A candidata pública
  parte do Dockerfile canônico e recebe evidência vinculada ao próprio
  artefato. A prova de origem usa Docker em fixture independente. O
  gestor do Percival entra na qualificação do Plano 18.
  [Ciclo de imagem do Positronic](../issues/closed/2026-11-09-notes-nfb-remediation-image-cycle.md) ·
  [Ciclo local de imagem](../../AGENTS.md#image-lifecycle-build-pin-test-decide-promote-clean)
- O AgentMail publicou e homologou `0.5.1` com GitHub Actions por tag.
  Deep Research e Khan Calendar adotam o mesmo SHA validado do workflow
  compartilhado. O Notes segue esse fluxo e começa pela preparação e
  qualificação local. As autorizações para esta release estão registradas
  abaixo; a atualização remota do índice depende de autorização própria.
  [Padrão AgentMail](../../../percival-agentmail-mcp/docs/plans/2026-12-28-distribuicao-docker-hub-e-catalogo.md#padrão-para-os-mcps-oficiais) ·
  [Ficha do piloto](../../../percival-agentmail-mcp/docs/plans/ficha-agentmail-0.5.1.md)

A revisão de 2026-12-30 obteve 114 testes aprovados e 4 skips
dependentes de imagem Docker. O smoke stdio do processo local também
passou em vault temporário. A execução da receita com a candidata
continua pendente.

## Decisões de Bill para esta execução

- Usar a versão `0.1.5` se a execução do plano não alterar o código do
  servidor MCP; se alterá-lo, usar `0.1.6`. Verificar a disponibilidade
  e a coerência das tags Git e OCI antes de criá-las. Se a versão aplicável
  estiver ocupada por outro artefato, preservar as refs e definir outra
  versão antes da publicação.
- Seguir o padrão de proteção de tags do AgentMail, Deep Research e Khan
  Calendar: confirmar imutabilidade das tags SemVer no Docker Hub. Se ela
  não estiver disponível, implementar no fluxo compartilhado a verificação
  inequívoca de ausência da tag no registry combinada com a serialização
  antes de habilitar a publicação.
- Autorizar a preparação do GitHub e do Docker Hub para esta release,
  incluindo o alinhamento da origem canônica, a visibilidade e proteção
  necessárias e o cadastro dos repository secrets conforme o padrão
  compartilhado. Verificar os acessos e registrar as evidências sem expor
  os valores dos secrets.
- Autorizar o push da candidata ao repositório canônico após revisão e
  testes locais, para obter CI verde no SHA exato da release.
- Autorizar a criação e o envio da tag Git e a publicação automática da
  imagem no Docker Hub após CI verde, revisão de segurança, confirmação
  das tags e preparação do registry, respeitando os gates do plano.
  Esta autorização não inclui a atualização remota do índice nem sua
  promoção no catálogo.

## Etapa 1 — Perfil de execução e evidência local

### Execução iniciada em 2026-12-30

Na revisão `c3d52ca20bd226318518d6f9bc34cbc99e8edf6c`, a suíte
`uv run pytest -q` passou com **114 testes aprovados e 4 skips**. O
`uv run python tests/smoke_stdio.py` também passou com vault sintético,
exercitando o processo local, as 12 ferramentas, recurso, prompts,
escrita e leitura OKF, busca e persistência entre processos. Essas
provas locais não substituem a qualificação da imagem nem os ensaios
de backup e restauração com a identidade do contêiner.

O gerenciador Positronic informou o servidor `notes` ativo na revisão
27, com imagem fixada
`sha256:409b8d76909ab5d0617aba0e633713b976b27c95b029397df2231e5ccfc18aab`,
rede `none` e um único bind gravável em `/vault`, descrito pelo
gerenciador como fixture isolada de qualificação. Nenhum ensaio de
falha ou restauração foi executado nesse vault. A consulta
`positronic mcp maintenance capabilities` retornou
`executor-unavailable`, indicando que a ponte OCI do host configurada
está indisponível. Restabelecer a ponte e confirmar a receita concedida
antes de construir a candidata e executar os ensaios de imagem; não há
evidência nova de lifecycle, recuperação ou rollback. O smoke de release
ainda precisa ser implementado e validado com a candidata. Os itens da
etapa permanecem abertos nesse ponto; o desfecho está em **Execução
concluída em 2026-12-30**, abaixo.

### Execução concluída em 2026-12-30

Artefato examinado: candidata construída localmente a partir da revisão
`f64ded4bd95331509b95e5f34d32288e6a4a449f` (árvore commitada), com o
Dockerfile canônico, `VERSION=0.1.5` e `GIT_SHA` explícitos.

| Campo | Valor |
| --- | --- |
| Digest do índice local | `sha256:24eef26f8bc147ccb3ce68a084dd41350c49f8d36143c584a8954cd466a16a4d` |
| Digest do manifesto `linux/amd64` | `sha256:47c19624b20d1b5f712384e878c382a105088042f2d69c9a80e092300d6e7829` |
| Digest da configuração | `sha256:ba86ebbe967dfb15570fbe5f8687408fb8fcbff606765d724f6ed14edaf0d60f` |
| Labels OCI | `version=0.1.5`, `revision=f64ded4bd95331509b95e5f34d32288e6a4a449f` |
| Imagem A (rollback) | `sha256:409b8d76909ab5d0617aba0e633713b976b27c95b029397df2231e5ccfc18aab` (pin `notes` rev. 27, `db40fbd`) |
| Suíte canônica | `114 passed, 4 skipped`; com `PERCIVAL_NOTES_TEST_IMAGE` e `NOTES_MCP_TEST_IMAGE`: `118 passed, 0 skipped` |
| Smoke stdio histórico | passou contra a candidata: `12 tools, resource, prompts, OKF read/write, rg, envelope, traversal, mounted image and host persistence` |

A construção foi direta no Engine da workstation e **não é um recibo de
build gerenciado**. `positronic mcp maintenance capabilities` continua
retornando `executor-unavailable`, então a receita `canonical` do executor
não pôde ser executada: o ciclo gerenciado (build, scan, SBOM, autorização
e pin) permanece pendente para a etapa 2. A evidência abaixo qualifica o
**perfil e o artefato**, não a promoção.

O.fixture de ensaio é sintético e descartável: nunca é o vault do pin. Os
três ensaios novos são reexecutáveis e imprimem o image ID do artefato
examinado, de modo que a evidência fica ligada ao próprio artefato.

- [x] **Qualificar o perfil direto.** Usar stdio com stdin aberto,
  stdout reservado ao JSON-RPC e diagnósticos sanitizados em stderr.
  Aplicar UID/GID `65532:65532`, um init fornecido pelo runtime, rede
  `none`, raiz somente leitura, tmpfs de 64 MiB em `/tmp` com
  `noexec,nosuid,nodev`, `cap_drop: ALL` e `no-new-privileges`.
  Verificar a execução sem TTY, portas publicadas, healthcheck HTTP ou
  credenciais de runtime. O vault é o único mount persistente gravável.
  Aplicar a rede `none` explicitamente, pois o Compose local não a
  declara. Medir startup, EOF, SIGTERM e SIGINT, inclusive com
  operação em curso. Registrar tempos, códigos e o estado da nota
  após uma escrita interrompida para informar o prazo de parada ao
  Plano 18. Os testes Docker existentes medem a parada por SIGTERM em
  repouso. Qualificar a parada com nomes próprios da fixture e
  encerramento normal, sem a remoção forçada do harness histórico.
  [Compose](../../docker-compose.yml) ·
  [Testes de lifecycle](../../tests/test_docker_lifecycle.py) ·
  [Contrato de lifecycle](../../README.md#container-lifecycle-contract)

  **Evidência (candidata `sha256:24eef26f…`).** `scripts/docker-profile-probe.sh`
  e `scripts/docker-release-smoke.sh` qualificaram o perfil direto com a
  receita da etapa. Controles efetivos lidos de dentro do contêiner: UID/GID
  `65532:65532`, PID 1 `docker-init` (um único init, do runtime), `CapEff=0`,
  `NoNewPrivs=1`, raiz somente leitura, `/tmp` em tmpfs com
  `rw,nosuid,nodev,noexec,size=65536k`, apenas `lo` em `/proc/net/dev`,
  ambiente sem credencial (`HOME`, `HOSTNAME`, `LC_CTYPE`, `PATH`,
  `PYTHONDONTWRITEBYTECODE`, `PYTHONUNBUFFERED`), nenhum TTY, nenhuma porta
  publicada, nenhum healthcheck e `/vault` como único mount gravável. O
  `docker-compose.yml` passou a declarar `network_mode: "none"` e o
  `scripts/docker-ci-conformance.py` passou a exigir essa declaração.

  Tempos e códigos medidos: startup (spawn até a resposta do `initialize`)
  **1,58 s**; EOF (stdin fechado) **0,21 s** com código **0**; SIGTERM em
  repouso **0,09 s** com código **143**; SIGINT em repouso **não para o
  contêiner** — em 10 s o servidor deixa de responder e o processo fica
  pendurado, e a saída só vem do escalonamento para SIGTERM (0,03 s, código
  **130**). Escrita interrompida: a nota em curso nunca ficou parcial
  (`note_state: complete`, 900 042 bytes, sem resíduo `.notes-*`), a nota
  vizinha ficou intacta e o código foi **143**.

  **Consequência para o
  [Plano 18](../../../nanobot/docs/plans/18-2026-12-28-percival-runtime-mcps-incluidos.md):**
  o prazo de parada precisa ser ancorado em SIGTERM, com escalonamento.
  SIGINT sozinho deixa o contêiner no ar e não pode ser o sinal de parada do
  gestor. O harness histórico (`tests/test_docker_lifecycle.py`) foi mantido
  intacto; os ensaios novos usam contêineres e nomes próprios e encerram sem
  remoção forçada. Os dois achados foram registrados no Plano 18 em
  2026-12-30, na fase 1 e na linha do Notes da fase 4.
- [x] **Provisionar o vault de teste.** Identificar caminho e dono da
  fixture antes de montá-la. Usar uma raiz sintética vazia, gravável por
  `65532:65532` ou ACL equivalente. Exercitar uma origem de bind
  inexistente (recusa do Engine), o startup sem mount em `/vault`,
  o bind somente leitura e um caminho interno que seja um link
  (recusas do entrypoint). Para o último caso, apontar o override
  para o link dentro da fixture, pois um link na origem do bind
  pode ser resolvido pelo Engine. Conferir diagnóstico em stderr e
  stdout vazio nas recusas do entrypoint. O instalador
  provisiona a raiz dedicada e a configuração guiada pode selecionar
  uma raiz existente previamente validada.
  [Testes de entrypoint](../../tests/test_docker_entrypoint.py)

  **Evidência (candidata `sha256:24eef26f…`).** `scripts/docker-profile-probe.sh`
  montou uma raiz sintética descartável, registrou o caminho e o dono antes
  de montá-la (`owner=65532:65532`) e exercitou as quatro recusas, todas
  com stdout vazio e diagnóstico em stderr: origem de bind inexistente
  recusada pelo Engine (`does not exist`), ausência do mount em `/vault`
  recusada pelo entrypoint (`must be a mounted directory`), bind somente
  leitura recusado (`not readable and writable`) e caminho interno que é um
  link recusado (`must be a mounted directory`). O caso do link usa o
  override `PERCIVAL_NOTES_VAULT_PATH` apontando para o link **dentro** da
  fixture, porque um link na origem do bind seria resolvido pelo Engine.
  O caminho de montagem precisa ser atravessável pela identidade do
  contêiner: o diretório da fixture recebe modo `0755` e a posse do vault
  fica com `65532:65532`.
- [x] **Preservar formato e dados.** Verificar leitura de conteúdo
  legado sem reescrita, `type` obrigatório em escritas de conceitos
  e as regras de `index.md` e `log.md`. Reusar as regressões de
  contenção de caminhos, permissões e atomicidade. Ensaiar backup e
  restauração em uma fixture com pelo menos uma nota. Usar `--dest`
  no backup para manter a retenção em um diretório exclusivo do ensaio.
  Usar um destino separado e vazio na restauração, com acesso root
  para reaplicar UID/GID numéricos. Conferir checksum, dono e modos,
  além da leitura e escrita pela identidade `65532:65532` no vault
  restaurado. Ensaiar A→B→A com imagens identificadas e um único
  processo utilizando o bind de cada vez.
  Registrar se o retorno exige restauração e encaminhar o resultado ao
  Plano 18 para a prova pelo gestor.
  [OKF e legado](../../README.md#okf-v02-and-migration) ·
  [Backup e restauração](../../README.md#vault-backup-and-restore) ·
  [Testes de restauração](../../tests/test_vault_backup_restore.py)

  **Evidência (candidata `sha256:24eef26f…`).** `scripts/docker-vault-rehearsal.sh`
  ensaiou o conjunto com uma fixture de pelo menos uma nota. Uma nota legada
  (frontmatter sem `type`) foi plantada direto no vault e lida pelo MCP:
  conteúdo, sha256 e mtime idênticos antes e depois, sem reescrita. A escrita
  de um conceito sem `type` foi recusada e **não criou arquivo**; `index.md`
  e `log.md` recusaram frontmatter e o `index.md` da raiz aceitou apenas
  `okf_version: "0.2"`. Backup com `--dest` para um diretório exclusivo do
  ensaio: arquivo com 5 notas, manifesto com dono `65532:65532` e modo
  `600`. Restauração em destino separado e vazio, como root: checksum do
  arquivo conferido, `content_failures=0`, `owner_failures=0`, nota
  restaurada com uid/gid `65532:65532`, modo `600` e sha256 idêntico ao
  original, `read-after-restore ok`. O vault restaurado foi lido e escrito
  pelo MCP como `65532:65532`. O A→B→A usou as imagens identificadas
  `sha256:409b8d76…` (A, pin vigente) e `sha256:24eef26f…` (B, candidata),
  um processo por vez sobre o mesmo bind: A escreveu, B leu e escreveu, A
  leu as duas e a nota legada sobreviveu ao ciclo.

  **Retorno:** o procedimento de backup e restauração preserva conteúdo,
  dono e modo, e o vault restaurado é utilizável pela identidade do
  servidor. A restauração **não é necessária** para o caminho normal: o
  vault permanece íntegro entre processos e entre as duas imagens, sem
  restauração. O resultado deve ser reencaminhado ao Plano 18 para a prova
  pelo gestor.
- [x] **Preparar o smoke de release.** Implementar
  `scripts/docker-release-smoke.sh IMAGE VERSION` a partir da
  conformance e das asserções do smoke stdio existentes. O smoke atual
  importa o SDK MCP no host, usa o UID/GID do runner no teste com bind
  e só verifica o texto `operational` no status. No smoke de release,
  seguir a abordagem da sondagem com Python padrão para que `publish`
  e `verify` possam executá-lo após o checkout. Usar a imagem recebida
  por tag local ou digest e preparar um bind descartável com acesso
  para `65532:65532`. Verificar conteúdo e permissões sob essa identidade.
  As notas novas têm modo `0600`, portanto uma ACL no diretório pode
  permitir acesso ao vault e ainda deixar as notas ilegíveis ao runner.
  Comparar a versão passada ao script com o label OCI,
  `initialize.result.serverInfo.version` e a versão no texto de
  `notes_get_status`. O entrypoint rejeita argumentos como `--version`.
  Conferir os nomes e schemas das 12 ferramentas em `tools/list`,
  o recurso `notes://guide/okf-v0.2` e os prompts
  `notes_create_concept` e `notes_research_and_link`. Demonstrar leitura
  segura com `total_notes: 0` no resultado de `notes_get_stats`,
  escrita OKF sintética,
  leitura com o envelope de dados não confiáveis e busca por um termo
  literal não vazio no corpo com `in_markdown=true`. Recriar o
  contêiner com o mesmo bind e verificar conteúdo, dono e modo da nota.
  Manter stdin aberto até receber as respostas e verificar EOF,
  códigos de saída e controles efetivos do contêiner.
  [Conformance Docker](../../scripts/docker-ci-conformance.py) ·
  [Smoke stdio existente](../../tests/smoke_stdio.py)

  **Evidência (candidata `sha256:24eef26f…`).** `scripts/docker-release-smoke.sh`
  foi implementado com a interface `bash scripts/docker-release-smoke.sh
  IMAGE VERSION`, a mesma que o workflow compartilhado
  `publish-mcp-dockerhub.yml` já chama, e com o `scripts/notes_container.py`
  como sondagem de protocolo em Python padrão (sem SDK MCP, para rodar
  depois de um checkout simples). O smoke confere: identidade da imagem
  (label OCI `version`, usuário `65532:65532`, sem portas, sem healthcheck,
  sem TTY) e recusa de argumento (`--version`); configuração declarada do
  contêiner (rede `none`, raiz somente leitura, `cap_drop: ALL`,
  `no-new-privileges`, tmpfs de 64 MiB, um init do runtime, `/vault` como
  único mount gravável); controles efetivos lidos de dentro do contêiner;
  `initialize` com `serverInfo.version` igual à versão passada; as 12
  ferramentas com nome, propriedades, tipos e obrigatoriedade do schema;
  o recurso `notes://guide/okf-v0.2` e os prompts `notes_create_concept` e
  `notes_research_and_link`; `notes_get_stats` com `total_notes: 0`; escrita
  OKF sintética; leitura com o envelope `Source:` e
  `<<<BEGIN_UNTRUSTED_NOTE_CONTENT>>>`; busca literal de um termo do corpo
  com `in_markdown=true` (e o mesmo termo **sem** `in_markdown` não acha o
  corpo); recriação do contêiner com o mesmo bind com o conteúdo, o dono
  `65532:65532` e o modo `0600` preservados; EOF com código de saída `0` e
  stdout exclusivamente JSON-RPC. Passou contra a candidata; o mesmo smoke
  contra a imagem A passa sem alteração.

### Receita direta candidata

`NOTES_FIXTURE` aponta para um diretório absoluto descartável, já
preparado para o UID/GID do contêiner. `NOTES_IMAGE` identifica a imagem
já disponível no Engine. Registrar a receita efetiva e os resultados da
qualificação na ficha.

A receita está implementada e reexecutável em
`scripts/docker-profile-probe.sh` (perfil, lifecycle e recusas),
`scripts/docker-release-smoke.sh` (portão de release) e
`scripts/docker-vault-rehearsal.sh` (formato, backup, restauração e
A→B→A), todos apoiados pelo `scripts/notes_container.py`. Cada ensaio
imprime o image ID do artefato examinado e usa uma fixture descartável
própria.

```sh
docker run --pull=never --rm -i --init --network=none --user=65532:65532 \
  --read-only --tmpfs /tmp:size=64m,mode=1777,noexec,nosuid,nodev \
  --cap-drop=ALL --security-opt=no-new-privileges:true \
  --mount "type=bind,src=${NOTES_FIXTURE},dst=/vault" \
  "${NOTES_IMAGE}"
```

## Etapa 2 — Candidata e publicação por tag

### Preparação do GitHub registrada em 2026-12-30

Bill informou que realizou as configurações e checagens do GitHub. As
capturas em `~/Pictures/Screenshots/` mostram o repositório público
`p-bean-labs/percival-notes-mcp` e os repository secrets
`DOCKERHUB_USERNAME` e `DOCKERHUB_TOKEN` cadastrados. A captura das
permissões do Actions mostra selecionada a opção que permite todas as
actions e workflows reutilizáveis, com permissões padrão de leitura para
conteúdo e pacotes. Os valores dos secrets não são exibidos e não foram
verificados; seu uso efetivo será comprovado no fluxo da release. As
capturas tampouco comprovam o acesso de push da sessão do agente, a
execução do workflow compartilhado ou a configuração do Docker Hub;
essas verificações continuam pendentes nas etapas correspondentes.

### 2.1 · Fechar o SHA e preparar o caller

- [x] Confirmar acesso à origem canônica prevista e alinhar o remote,
  os labels OCI de origem e documentação e as referências de
  distribuição afetadas antes de fechar o SHA. Aplicar a regra de versão
  registrada acima após as mudanças da etapa 1. Alinhar `pyproject.toml`,
  `uv.lock`, README e CHANGELOG com a versão que o servidor reporta.
  Usar tag Git `vX.Y.Z` e tag OCI `X.Y.Z`. Se a versão estiver
  ocupada por outro artefato, preservar as refs e definir outra versão.

  **Evidência (2026-12-30).** A origem canônica foi confirmada por acesso
  SSH: `git ls-remote git@github.com-pblabs:p-bean-labs/percival-notes-mcp.git`
  devolve `refs/heads/main` em `db40fbd5fa5913b5a62f2302a1c1a87a79d1099f`,
  o mesmo commit que a URL antiga carregava — `bill-kopp-ai-dev/percival-notes-mcp`
  ainda redireciona para a mesma árvore —, e **nenhuma tag**. O remote
  `origin` passou a ser
  `git@github.com-pblabs:p-bean-labs/percival-notes-mcp.git`. Os labels OCI
  `source` e `documentation` do `Dockerfile` e do `Dockerfile.offline`
  passaram a apontar para `https://github.com/p-bean-labs/percival-notes-mcp`;
  a CI compara o label com `$GITHUB_SERVER_URL/$GITHUB_REPOSITORY` e o job
  compartilhado repete a mesma comparação antes do push.

  A versão aplicável continua **`0.1.5`**: a 2.1 não alterou o código do
  servidor MCP. `pyproject.toml` e `uv.lock` já estavam em `0.1.5`; o README
  deixou de dizer "Development version 0.1.5 — … (no git tag published)" e
  passou a dizer "Version 0.1.5"; o CHANGELOG passou a ter a seção
  `[0.1.5] — 2026-12-30`. As referências de distribuição do README apontam
  para o repositório canônico e para `docker.io/pbeanlabs/percival-notes-mcp`.

  O versionamento está livre nas duas pontas:
  `docker.io/pbeanlabs/percival-notes-mcp` **não existe** ainda — o namespace
  `pbeanlabs` tem `percival`, `percival-agentmail-mcp` e
  `percival-khan-calendar` —, e o repositório canônico não tem tag. A tag Git
  será `v0.1.5` e a tag OCI `0.1.5`; se alguma delas estiver ocupada por
  outro artefato, as refs existentes são preservadas e outra versão é
  definida.

- [x] Tornar a CI chamável por `workflow_call`. Criar
  `.github/workflows/release.yml` para tags de versão, com `qualify`
  chamando a CI local. Após seu sucesso, chamar
  `p-bean-labs/percival-agentmail-mcp/.github/workflows/publish-mcp-dockerhub.yml@b95c8959c2e638c1d36b7dab0c2a47056a99f6b1`
  com `image: percival-notes-mcp`. Conceder ao job `contents: read`,
  `id-token: write` e `attestations: write` e encaminhar
  explicitamente `DOCKERHUB_USERNAME` e `DOCKERHUB_TOKEN`. O job Docker
  atual usa `tomllib` e não provisiona seu próprio Python. Configurar
  Python 3.12 nesse job ao preparar o caller e confirmar que o job
  Python tem `rg` no PATH para executar as regressões de busca.
  Conferir a igualdade entre o label OCI de origem e a URL exata do
  repositório que dispara o workflow.
  [Caller do piloto](../../../percival-agentmail-mcp/.github/workflows/release.yml) ·
  [Workflow compartilhado fixado](https://github.com/p-bean-labs/percival-agentmail-mcp/blob/b95c8959c2e638c1d36b7dab0c2a47056a99f6b1/.github/workflows/publish-mcp-dockerhub.yml)

  **Evidência (2026-12-30).** A CI local (`ci.yml`) passou a aceitar
  `workflow_call`, e o `.github/workflows/release.yml` foi criado: `qualify`
  chama `./.github/workflows/ci.yml` e `publish` chama, só depois do
  sucesso, `p-bean-labs/percival-agentmail-mcp/.github/workflows/publish-mcp-dockerhub.yml@b95c8959c2e638c1d36b7dab0c2a47056a99f6b1`
  com `image: percival-notes-mcp`, com `contents: read`, `id-token: write`
  e `attestations: write`, e com `DOCKERHUB_USERNAME` e `DOCKERHUB_TOKEN`
  encaminhados explicitamente.

  Duas correções evitam uma CI verde que não cobriria o release. O job
  `docker` agora provisiona **Python 3.12** (`actions/setup-python@v5`): a
  leitura da versão usa `tomllib`, que existe a partir do 3.11, e o
  interpretador padrão do runner `ubuntu-22.04` é anterior. O job `test`
  garante **`rg` no PATH** (instala `ripgrep` quando o runner não o tem):
  as regressões de busca são marcadas com `skipif` na ausência da
  ferramenta, e um skip silencioso deixaria a rodada mais fraca que a suíte
  local.

  O job compartilhado chama `bash scripts/docker-release-smoke.sh "$LOCAL_TAG"
  "$VERSION"` — a mesma interface do portão de release do Notes, validado
  contra a candidata local.

- [x] Ajustar o gerador local do manifesto para registrar
  `uv-bootstrap-requirements.lock` com o Dockerfile canônico quando
  receber apenas `--lock uv.lock`, como no workflow compartilhado.
  O Dockerfile instala o `uv` a partir desse lock e a CI já passa
  ambos ao gerador. Verificar que o manifesto da release inclui os
  dois locks, os digests das bases, o SHA completo e o image ID do
  artefato que passou pelo gate. A imagem do Notes
  não é reproduzível byte a byte, portanto comparar o artefato publicado
  com o que passou pelos gates do próprio job de publicação.
  [Gerador de manifesto](../../scripts/write_docker_ci_manifest.py) ·
  [Reprodutibilidade](../../README.md#build-reproducibility)

  **Evidência (2026-12-30).** O gerador deduz os locks do próprio
  Dockerfile: o canônico instala o `uv` a partir de
  `uv-bootstrap-requirements.lock`, então esse lock passa a ser registrado
  mesmo quando o job compartilhado chama com apenas `--lock uv.lock`; o
  `Dockerfile.offline` referencia só `uv.lock` e não muda de comportamento.
  As bases repetidas (a mesma base em dois estágios) foram deduplicadas.

  Manifesto gerado com a invocação do job compartilhado (`--lock uv.lock`),
  contra a candidata da etapa:

  ```json
  {
    "base_images": [
      "python:3.12-slim-trixie@sha256:2b4f19dae3a777dfc3b76730bda1e82e1f66ab2a2686fa93ca78edbfb4f04ffe",
      "debian:forky-slim@sha256:4cee6ff3ebc49e32d55a857e25164ef8e5f8fecff2a186c6393f7e8bd8c23b53"
    ],
    "dependency_locks_sha256": {
      "uv-bootstrap-requirements.lock": "be4e7ade23a01fd7f9a8fa998b398e39cea08e5f39b86cdfdc0f4c8175911646",
      "uv.lock": "bfa2efaaca798a8d0c65a4e15480090c300c7edb9428556725d1c6e343a85814"
    },
    "image_id": "sha256:c839c3174c64ada9fc9209c33a7db4c1f5d519276516f9c456e45cbb5198df2d",
    "platform": "linux/amd64",
    "revision": "5932c7cad99b9b9d39a96d7b3be25bda02772e92",
    "source_sha": "5932c7cad99b9b9d39a96d7b3be25bda02772e92",
    "version": "0.1.5"
  }
  ```

  A imagem do Notes não é reproduzível byte a byte: a comparação do
  artefato publicado com o que passou pelos gates é feita no próprio job de
  publicação, pelo digest e pelo image ID, não por igualdade de bytes.

- [x] Obter a CI de `main` verde para o SHA exato da candidata no
  remoto canônico. Reusar o run aplicável e vincular ensaios locais
  aos image IDs examinados. Revisar os achados de segurança do
  candidato local antes da tag, pois a CI atual gera SBOM sem executar
  Trivy. Scans e registros CVE/VEX históricos orientam a triagem, e o
  gate definitivo roda sobre a imagem da release.

  **Evidência local (2026-12-30).** A suíte canônica mede `115 passed,
  4 skipped` na árvore local e `119 passed, 0 skipped` com
  `PERCIVAL_NOTES_TEST_IMAGE` e `NOTES_MCP_TEST_IMAGE`; num checkout
  limpo, como o runner da CI, são `114 passed, 5 skipped`.

  **O primeiro run remoto foi vermelho, e a causa era da própria CI.** O run
  `52796439550` (SHA `3e1b65a…`) reprovou no job `test`, enquanto o job
  `docker` passou inteiro — inclusive a leitura da versão com `tomllib`
  sob Python 3.12 e a comparação do label de origem. O job `test` falhou
  em `uv run pytest -q` com `FileNotFoundError:
  .positronic/project.json`: o teste `test_offline_variant_is_not_activated`
  lia o estado local do operador, que é ignorado pelo Git e não existe num
  checkout limpo. A guarda passa a ser pulada quando o estado local não
  existe, e a decisão versionada — a receita `canonical` continua apontando
  para o `Dockerfile` com rede — passa a ser verificada no README, que todo
  checkout enxerga. Os runs anteriores deste repositório também estavam
  vermelhos, pela mesma causa: a CI nunca chegou a ficar verde.

  **Evidência da candidata (2026-12-30).** A candidata foi reconstruída a
  partir da revisão `5932c7cad99b9b9d39a96d7b3be25bda02772e92` (a árvore
  commitada da 2.1), com `VERSION=0.1.5` e `GIT_SHA` explícitos. A
  construção foi direta no Engine da workstation e **não é um recibo de
  build gerenciado**: a ponte do executor continua indisponível.

  | Verificação | Resultado |
  | --- | --- |
  | Artefato | image ID `sha256:c839c3174c64ada9fc9209c33a7db4c1f5d519276516f9c456e45cbb5198df2d`; config `sha256:9b2d73275ed74a2cf1515f2e07003f74fc428bd4f728e7931e841021a72421fc`; manifesto `linux/amd64` `sha256:af69f691d7defcac9341409fd137870aa3b068f239b8617bab2e4f59f1de3d39` |
  | Labels OCI | `version=0.1.5`, `revision=5932c7ca…`, `source=https://github.com/p-bean-labs/percival-notes-mcp` |
  | Suíte canônica | `115 passed, 4 skipped`; com `PERCIVAL_NOTES_TEST_IMAGE` e `NOTES_MCP_TEST_IMAGE`: `119 passed, 0 skipped`; num checkout limpo: `114 passed, 5 skipped` |
  | Conformance | `scripts/docker-ci-conformance.py` passou: `initialize` + `tools/list` com 12 ferramentas |
  | Portão de release | `scripts/docker-release-smoke.sh` passou |
  | Perfil | `scripts/docker-profile-probe.sh` passou: startup 1,66 s; EOF 0,21 s (código 0); SIGTERM 0,09 s (código 143); **SIGINT não parou o contêiner** (10,03 s, saída só no escalonamento para SIGTERM em 0,03 s, código 130); escrita interrompida deixou a nota `complete` e sem resíduo; as quatro recusas de vault ok |
  | Ensaio do vault | `scripts/docker-vault-rehearsal.sh` passou entre `sha256:409b8d76…` (A, pin vigente) e a candidata (B): nota legada intacta, `type` obrigatório, A→B→A, backup com checksum, restauração com conteúdo, dono e modo preservados, leitura após restauração ok |
  | Triagem de segurança | Trivy 0.76.1 na candidata: **0 vulnerabilidades** em `os` e `library` (base `debian forky/sid`) e **0 achados de segredo** na árvore versionada e na imagem |

  O image ID local não é o digest publicado: a imagem não é reproduzível
  byte a byte e o build local carrega um manifesto de atestação. O que amarra
  a candidata ao código é o label `revision`, que carrega o SHA da revisão
  examinada. A comparação entre o artefato publicado e o que passou pelos
  gates é feita no próprio job de publicação, pelo digest e pelo image ID.

  **CI verde no remoto canônico.** O run `52802678774`
  (https://github.com/p-bean-labs/percival-notes-mcp/actions/runs/52802678774,
  SHA `4ea7ab19cddc…`) terminou com `success`: o job `test` em 33 s e o job
  `docker` — build, identidade, conformance, contrato Compose, manifesto de
  build e SBOM — em 49 s. O artefato `docker-evidence-notes-4ea7ab1…`
  (manifesto de build e SBOM CycloneDX) fica disponível até 2027-03-30. O
  run anterior, `52796439550`, foi o vermelho descrito acima.

  A candidata foi examinada na revisão `5932c7ca…` (o código) e o run verde
  é da revisão `4ea7ab19cddc…`, que acrescenta apenas este registro: o
  documento do plano não entra no contexto do build, de modo que as camadas
  publicadas são as mesmas da candidata examinada e apenas o label
  `revision` distingue o artefato publicado da revisão da tag.

  A revisão `15e131e…` (run `52803168012`) também está verde, o que
  confirma que a cadeia de commits somente-documento continua passando. A
  tag da etapa 2.3 deve apontar para a cabeça de `main` com o run verde mais
  recente, porque é essa revisão que carrega o registro completo e é
  contra ela que o job de publicação vai construir o artefato.

### 2.2 · Preparar Docker Hub e GitHub

- [x] Confirmar o acesso ao repositório
  `docker.io/pbeanlabs/percival-notes-mcp`, a visibilidade pública e
  a imutabilidade das tags SemVer. O workflow fixado serializa releases
  por imagem e depende dessa proteção. Se o destino não a oferecer,
  implementar no fluxo compartilhado a verificação inequívoca de
  ausência da tag no registry, combinada com a serialização, antes de
  habilitar a publicação.
- [x] Usar **Repository secrets** do Notes para `DOCKERHUB_USERNAME`
  (`pbeanlabs`) e `DOCKERHUB_TOKEN`, com o token compartilhado do
  padrão AgentMail. Os nomes cadastrados foram vistos nas capturas de Bill;
  comprovar seu uso no fluxo sem expor valores. A rotação atualiza os
  repositórios adotantes e a sessão
  Docker Hub do host Percival, conforme o piloto. O fluxo usa os gates
  automatizados e dispensa environment individual, revisores
  obrigatórios e proteção adicional de `main`.
  [Padrão e rotação no AgentMail](../../../percival-agentmail-mcp/docs/plans/2026-12-28-distribuicao-docker-hub-e-catalogo.md#padrão-para-os-mcps-oficiais)

  **Evidência (2026-12-30).** Os repository secrets
  `DOCKERHUB_USERNAME` e `DOCKERHUB_TOKEN` estão cadastrados no Notes.
  O [run manual 52812927655](https://github.com/p-bean-labs/percival-notes-mcp/actions/runs/52812927655),
  na revisão `e05948b582f8b92c886c2de6cfa310b2b8453776`, confirmou que
  o usuário configurado é `pbeanlabs` e que a credencial recebe as ações
  `pull`, `push` e `delete` sobre `pbeanlabs/percival-notes-mcp`, sem
  expor os valores ou enviar imagem. A consulta anônima confirmou o
  repositório público e a imutabilidade habilitada com regra `.*`; o token
  do registry também informou essa regra, que cobre as tags SemVer. A CI
  da mesma revisão passou no [run 52810573300](https://github.com/p-bean-labs/percival-notes-mcp/actions/runs/52810573300).

  A prova confirma o uso e a autorização da credencial cadastrada, mas não
  compara seu valor com o secret do AgentMail; o compartilhamento segue a
  decisão e o cadastro do proprietário. O push efetivo e a comprovação do
  fluxo completo de release ficam para a etapa 2.3. A rotação segue o
  procedimento do piloto, incluindo os repositórios adotantes e o host.

### 2.3 · Publicar o artefato qualificado

- [x] Com autorização de publicação, CI verde, registry e secrets
  prontos, confirmar a situação das tags Git e OCI. Diagnosticar
  falhas de consulta antes de prosseguir. Criar a tag anotada no SHA
  exato e enviar somente essa ref. Registrar o SHA apontado pela tag
  remota e a URL do run `Release`.
- [x] O job `publish` constrói a candidata `linux/amd64` com
  `VERSION` e `GIT_SHA`, verifica a identidade OCI, roda o smoke do
  Notes e gera manifesto de build, SBOM CycloneDX e relatórios Trivy.
  Aplicar os scans de segredos do repositório e da imagem e o gate
  de zero HIGH/CRITICAL para sistema e bibliotecas, inclusive
  achados sem correção (`ignore-unfixed: false`). Registrar scanner,
  banco quando disponível, data, achados, SHA e image ID. Corrigir
  bloqueios e requalificar a candidata antes da publicação.
- [x] Após os gates, enviar a própria imagem examinada, sem
  reconstrução. Reconciliar o digest retornado pelo push com o da
  tag pública, registrar o digest do manifesto `linux/amd64` e o
  image ID da configuração e verificar a atestação GitHub para o
  digest publicado e a origem canônica. Preservar
  `release-record.json`, `registry-manifest.json`, manifesto de
  build, SBOM e relatórios em `release-evidence-<SHA>`.
- [x] O job `verify` faz pull anônimo em Engine limpo com
  `DOCKER_CONFIG` vazio, por digest e plataforma, compara o image ID
  com o da imagem examinada e repete o smoke. Preservar
  `verify-record.json` em `release-verification-<SHA>`. Para HTTP
  429, o fluxo faz até quatro tentativas no mesmo digest, com pausas
  de 30/60/90 s. Erro de acesso ou manifesto ausente exige diagnóstico.

  **Evidência (2026-12-30).** A tag anotada `v0.1.5` aponta para
  `41034bd9447ac5a53d1a33cb9b39ea7f5117b107`; antes do envio, a tag
  Git estava ausente e a consulta da tag OCI retornou HTTP 404. A
  [CI de main 52813211029](https://github.com/p-bean-labs/percival-notes-mcp/actions/runs/52813211029)
  passou nesse SHA. O [run Release 52813404599](https://github.com/p-bean-labs/percival-notes-mcp/actions/runs/52813404599)
  concluiu `qualify`, `publish` e `verify` com sucesso.

  | Identidade e prova | Resultado |
  | --- | --- |
  | Imagem | `docker.io/pbeanlabs/percival-notes-mcp:0.1.5` (`linux/amd64`) |
  | Digest publicado e manifesto da plataforma | `sha256:ed0e0ff2b700254a0764b70e5b2519666417069b9e01de635d05cc1197ef624c` |
  | Image ID da candidata e do pull | `sha256:fbb3321a6e0e08673c578bd5d12e459cefda551b0e89837a5c2b50f6cb6091e5` |
  | Gates | Identidade OCI e smoke aprovados; Trivy `0.76.1`, zero vulnerabilidades reportadas e scans de segredos do repositório e da imagem aprovados; gate HIGH/CRITICAL aprovado, incluindo achados sem correção |
  | Publicação | A própria candidata examinada foi enviada; o digest da tag pública foi reconciliado com o digest do push |
  | Atestação | Criada no run e verificada para o digest e SHA acima com `gh attestation verify`, repositório de origem `p-bean-labs/percival-notes-mcp` e assinante reutilizável `p-bean-labs/percival-agentmail-mcp` |
  | Verificação | Pull anônimo por digest na primeira tentativa, mesmo image ID e smoke aprovado |

  O manifesto registra as duas bases por digest e os dois locks; os
  relatórios, SBOM, `release-record.json`, `registry-manifest.json` e
  manifesto estão no artefato `release-evidence-41034bd9447ac5a53d1a33cb9b39ea7f5117b107`.
  O `verify-record.json` está em `release-verification-41034bd9447ac5a53d1a33cb9b39ea7f5117b107`.
  Ambos pertencem ao run de release e expiram em 2027-03-30; a etapa 3
  preservará os registros sanitizados além desse prazo. A versão do banco
  do Trivy não consta em `trivy-version.txt`.

Se o push concluir e uma etapa posterior falhar, registrar **publicada,
homologação pendente**. Recuperar a atestação, o pull ou a evidência
afetada pelo digest existente, sem novo push. Se o SHA ou os bytes
precisarem mudar após o envio da tag, abrir nova versão e preservar
as refs publicadas.

## Etapa 3 — Homologar a origem e entregar a ficha

Em 2026-12-30, os ensaios complementares de perfil e recuperação passaram
para o digest publicado, e a [ficha de origem 0.1.5](ficha-notes-0.1.5.md)
registra a identidade, a receita, os resultados e a evidência durável. O
pull anônimo por `tag@digest` foi repetido em Engine 29.10.1 descartável,
com armazenamento novo, sem imagens ou contêineres e `DOCKER_CONFIG` vazio.
Protocolo, persistência, permissões, recuperação e lifecycle passaram nesse
Engine; a ficha e os [registros sanitizados](evidencias/notes-0.1.5/SHA256SUMS)
identificam o digest e os resultados. A fase 1 do Plano 18 referencia a ficha.
Os metadados candidatos foram reconciliados com a ficha no índice local
(commit `b643578e0c604921888956b8d8ffeb31d228b5a8`) e validados
contra os schemas; o catálogo permanece vazio.

- [x] Homologar o digest publicado com a receita direta da etapa 1.
  Reusar a prova do job `verify` quando ela cobrir o mesmo artefato,
  perfil e Engine requerido. Para as lacunas, usar a fixture Linux
  descartável do Percival, com Engine sem cache e `DOCKER_CONFIG`
  vazio. Adquirir anonimamente por `repo:tag@sha256:…` para
  `linux/amd64`. Registrar versão do Engine e o armazenamento quando
  afetar a representação do ID. Completar as provas pendentes de
  protocolo, persistência, permissões, recuperação e lifecycle.
- [x] Registrar a ficha canônica neste repositório e referenciá-la na
  fase 1 do Plano 18. Reconciliar a ficha com os metadados da etapa 4
  antes de fechar a entrega. Manter os registros sanitizados acessíveis
  após a expiração dos artefatos de CI. O Plano 18 qualifica o gestor
  e entrega o mesmo pin ao Plano 19.

  **Concluído localmente:** ficha e evidências duráveis versionadas, referência
  na fase 1 do Plano 18 atualizada e metadados reconciliados no índice. Os
  commits locais precisam ser enviados para disponibilizar os registros e os
  vínculos no remoto; a prova pelo gestor e a promoção seguem pendentes.

| Campo da ficha | Conteúdo |
| --- | --- |
| Identidade | ID `pblabs.percival-notes`, nome MCP `io.github.p-bean-labs/percival-notes-mcp`, nome anunciado `Percival Notes MCP`, publisher Positronic Bean Labs e licença MIT |
| Origem | Repositório canônico, versão, tag Git, SHA completo e runs de CI e release |
| Imagem | Repositório e tag OCI, digest do registry, digest do manifesto `linux/amd64`, image ID da configuração, referência de aquisição `repo:tag@sha256:…` e referência do índice `repo@sha256:…` |
| Evidência | Manifesto de build com bases e locks, SBOM, scans, atestação verificada, pull anônimo, protocolo e persistência sintética |
| Perfil | Receita homologada, ferramentas e seus efeitos, recurso e prompts, UID/GID, bind e permissões do vault, rede desativada, ausência de credenciais, limites e tempos de startup e parada observados |
| Retorno | Digest anterior utilizável ou registro de primeira release pública, compatibilidade OKF comprovada, necessidade de restauração e resultado do ensaio isolado |

## Etapa 4 — Reconciliar os metadados candidatos

- [x] Após homologar o digest, confirmar o remote do
  `pblabs-mcp-index` antes de escrever no checkout autorizado.
  Criar `servers/notes/server.json` com a origem canônica, o schema
  pinado `2025-12-11` e um pacote OCI stdio
  `docker.io/pbeanlabs/percival-notes-mcp@sha256:…` para o artefato
  homologado. Em `server.json`, alinhar `name`, `version`,
  `repository` e o identificador OCI com a ficha. Manter o pacote
  sem argumentos para o entrypoint e sem variáveis obrigatórias.
  Registrar a plataforma na extensão operacional e na ficha.
- [x] Em `pblabs.app.yaml` 0.2, manter `linux/amd64`,
  `required_secrets: []`, `writable_data: true` e
  `needs_network: false`. Declarar o único bind `/vault` como dado
  obrigatório, gravável e definido pela instalação, sem caminho
  específico de host. Vincular a ficha e a receita na entrada do
  índice, com os efeitos das ferramentas, permissões, atualização e
  restauração. Identificar os resultados legados de `lifecycle.observed`
  como históricos e reconciliar os campos gerenciados com a prova do
  Plano 18 quando disponível. Manter `manifest-approved`, sem
  `approved_release` e fora de `catalog.yaml` neste ciclo.
- [x] Validar `server.json` diretamente contra o schema pinado,
  conferir a coerência com o YAML e a ficha e executar
  `python scripts/catalog.py --check` no índice. A validação
  cruzada do gerador se aplica às entradas presentes em `catalog.yaml`.
  Encaminhar o draft ao Plano 18 pela ficha. O loader atual do catálogo
  aceita apenas entradas promovidas com `review.status: approved`
  e `approved_release` correspondente à versão.

[Contrato dos apps MCP](../../../positronic-bean-IaC/docs/mcp-app-contract.md) ·
[Índice PBLabs](../../../pblabs-mcp-index/README.md) ·
[Schema do servidor](../../../pblabs-mcp-index/schemas/server.schema.2025-12-11.json) ·
[Gerador do índice](../../../pblabs-mcp-index/scripts/catalog.py) ·
[Loader do Percival](../../../nanobot/nanobot/mcp_docker/catalog.py) ·
[Distribuição do bundle](../../../positronic-apps/README.md)

### Reconciliação com o broker atual

Para a prova gerenciada do Plano 18, usar `mounts: []` no perfil do
host e um único `app_mounts` em `/vault` com escrita. O broker já
aplica rede, init, remoção de capabilities e `no-new-privileges`.
Hoje ele não aplica raiz somente leitura nem cria o tmpfs privado de
`/tmp` da receita direta. Registrar essa lacuna na ficha para o
Plano 18 reconciliar os controles e verificar o perfil efetivo pelo
gestor. O schema operacional atual não tem campos para esses dois
controles.

[Broker](../../../nanobot/nanobot/mcp_docker/broker.py) ·
[Política de mounts](../../../nanobot/nanobot/mcp_docker/mount_policy.py) ·
[Schema operacional](../../../pblabs-mcp-index/schemas/pblabs-mcp-app.schema.0.2.json)

## Aceite

- [x] **Origem entregue.** O digest público da ficha foi construído,
  examinado e publicado pelo fluxo compartilhado. A prova direta
  demonstra protocolo, escrita e persistência em `/vault` com a
  rede desativada. A restauração isolada preserva conteúdo, dono e
  permissões. A fase 1 do Plano 18 referencia a ficha, e o draft do
  índice aponta para a mesma imagem e o mesmo perfil.

  **Revisão final local (2026-12-30):** os 14 arquivos do manifesto de
  evidências passaram na verificação dos checksums; os metadados candidatos
  versionados aqui coincidem com os do índice local e apontam ao digest da
  ficha. A referência na fase 1 do Plano 18 foi conferida. A disponibilidade
  remota da referência e dos metadados depende do envio dos commits dos
  respectivos repositórios; a atualização remota do índice não integra esta
  entrega. A integração pelo gestor permanece no aceite seguinte.
- [ ] **Integração no Percival.** O Plano 18 comprova o perfil pelo
  gestor, inclusive leitura pelo agente, escrita sintética, recriação,
  desativação, reativação e retorno com preservação do vault. O
  Plano 19 incorpora o digest ao bundle atestado e verifica que uma
  instalação limpa chega a **Pronto** e mantém o vault e o estado
  desejado ao reaplicar ou trocar a composição. O Plano 20 comprova
  a seleção explícita de um vault existente e a prontidão após o teste
  da configuração efetiva. Registrar o digest e as referências das
  provas gerenciadas na ficha.
