# Ficha de origem — Notes 0.1.5

Revisão: 2026-12-30. Evidências de origem para `linux/amd64`. A prova
pelo gestor e a promoção no catálogo permanecem pendentes; a entrega deve
usar os metadados candidatos reconciliados na etapa 4.

| Campo | Valor |
| --- | --- |
| Identidade | `pblabs.percival-notes` · `io.github.p-bean-labs/percival-notes-mcp` · Percival Notes MCP |
| Publicador / licença | Positronic Bean Labs / MIT |
| Origem | [p-bean-labs/percival-notes-mcp](https://github.com/p-bean-labs/percival-notes-mcp), versão `0.1.5`, tag Git `v0.1.5`, commit `41034bd9447ac5a53d1a33cb9b39ea7f5117b107` |
| CI / release | [CI do commit](https://github.com/p-bean-labs/percival-notes-mcp/actions/runs/52813211029) / [release e verificação](https://github.com/p-bean-labs/percival-notes-mcp/actions/runs/52813404599) |
| Imagem e tag | `docker.io/pbeanlabs/percival-notes-mcp:0.1.5` |
| Aquisição | `docker.io/pbeanlabs/percival-notes-mcp:0.1.5@sha256:ed0e0ff2b700254a0764b70e5b2519666417069b9e01de635d05cc1197ef624c` |
| Referência do índice | `docker.io/pbeanlabs/percival-notes-mcp@sha256:ed0e0ff2b700254a0764b70e5b2519666417069b9e01de635d05cc1197ef624c` |
| Manifesto do registry e `linux/amd64` | `sha256:ed0e0ff2b700254a0764b70e5b2519666417069b9e01de635d05cc1197ef624c` |
| ID da configuração na CI | `sha256:fbb3321a6e0e08673c578bd5d12e459cefda551b0e89837a5c2b50f6cb6091e5` |
| Retorno | Primeira release pública; não existe digest anterior homologado no Docker Hub. A imagem local anterior utilizada no ensaio foi `sha256:409b8d76909ab5d0617aba0e633713b976b27c95b029397df2231e5ccfc18aab`. |

## Perfil e contrato

Usar stdio com stdin aberto, stdout exclusivo para JSON-RPC e diagnósticos
em stderr, sem TTY, portas ou healthcheck. O runtime fornece um único init.
Usar `65532:65532`, rede `none`, raiz somente leitura, tmpfs `/tmp` de
64 MiB com `noexec,nosuid,nodev`, `cap_drop: ALL` e
`no-new-privileges`. Não há credenciais nem rede de runtime. Montar um
único bind persistente gravável em `/vault`, existente e acessível à
identidade do contêiner. Arquivos novos são `0600`; backups devem ser
protegidos e restaurações feitas em destino vazio. A [receita direta](2026-12-28-distribuicao-docker-hub-e-catalogo.md#receita-direta-candidata)
contém os comandos.

As 12 ferramentas são: `notes_read`, `notes_read_multiple`, `notes_glob`,
`notes_search`, `notes_list_tags`, `notes_get_backlinks`, `notes_get_stats`
e `notes_get_status` para leitura e diagnóstico; `notes_write` e
`notes_mkdir` para criar ou alterar dados; `notes_rm` e `notes_rmdir` para
remoção. O recurso `notes://guide/okf-v0.2` e os prompts
`notes_create_concept` e `notes_research_and_link` não alteram dados por si
sós. Detalhes, limites e efeitos estão no [contrato](../../README.md#-features--tools).
Os padrões limitam leitura, escrita e arquivo de busca a 1.000.000 bytes,
2.000 resultados de glob, 5.000 arquivos e 1.000 resultados de busca e
20 s por operação.

No digest publicado, startup levou 1,663 s; EOF 0,264 s, código 0;
SIGTERM 0,100 s, código 143. SIGINT não parou em 10 s e exigiu SIGTERM
(0,032 s, código 130): o gestor deve usar SIGTERM com escalonamento. Uma
escrita interrompida preservou a nota completa e a vizinha, sem resíduo.
Os controles efetivos, ausência de credenciais e as recusas de mount foram
verificados na fixture.

O broker atual aplica rede, init, remoção de capabilities e
`no-new-privileges`, mas ainda não aplica raiz somente leitura nem tmpfs
privado `/tmp`. O Plano 18 deve reconciliar esses controles e testar o
perfil efetivo; usar `mounts: []` e um único `app_mounts` gravável em
`/vault` na prova gerenciada.

## Evidência de origem

O job `publish` examinou e publicou a mesma imagem, com manifesto de bases
e locks, SBOM CycloneDX, Trivy 0.76.1 e scans de segredos; o gate
HIGH/CRITICAL incluiu vulnerabilidades sem correção e passou. A versão do
banco Trivy não foi registrada. A atestação do digest foi verificada com
`gh attestation verify` para o repositório de origem e o workflow
compartilhado `p-bean-labs/percival-agentmail-mcp`. O job `verify` fez
pull anônimo e repetiu o smoke: `initialize`, 12 schemas, recurso e prompts,
leitura segura, escrita, busca e persistência após recriação, com o mesmo
ID de configuração examinado no build.

Em fixture Percival Docker-in-Docker Linux 29.10.1, com `overlayfs`,
armazenamento novo, nenhum contêiner ou imagem e `DOCKER_CONFIG` vazio, o
pull anônimo por `tag@digest` para `linux/amd64` baixou as camadas e
confirmou o digest. Neste armazenamento, `docker image inspect` apresenta
o digest do manifesto como `.Id`; o ID da configuração acima é o registrado
no build e confirmado no pull da CI. Smoke, controles efetivos, lifecycle
e recuperação foram repetidos nesse Engine com vaults sintéticos. No novo
ensaio, startup levou 1,516 s, EOF 0,214 s e SIGTERM 0,092 s; SIGINT
continuou exigindo escalonamento. A fixture e seu volume anônimo foram
removidos. Os registros sanitizados, o SBOM, os resultados e seus hashes
estão em [evidências 0.1.5](evidencias/notes-0.1.5/SHA256SUMS).

O ensaio de recuperação nesse Engine usou a imagem publicada em ambas as
posições A e B para testar recriação e restauração; não constitui uma troca
entre versões. O ensaio anterior com duas imagens distintas permanece a
evidência do retorno entre a release e a imagem local anterior.

O ensaio leu nota legada sem reescrita, verificou `type` obrigatório e as
regras de `index.md` e `log.md`; backup e restauração preservaram checksum,
UID/GID e modo e o vault restaurado foi lido e escrito como `65532:65532`.
A troca entre imagem publicada e imagem local anterior preservou as notas
com um processo por vez. Não foi necessária restauração no retorno normal;
a restauração isolada continua disponível para recuperação. Isso não
antecipa a prova de rollback pelo gestor.

Os [metadados candidatos](candidatos/notes-0.1.5/) foram comparados com esta
ficha e validados contra os schemas pinados no índice: `server.json` aponta
ao mesmo nome, versão, origem e digest, em OCI stdio, sem argumentos ou
variáveis; a extensão mantém `linux/amd64`, nenhuma credencial ou rede e o
bind obrigatório e gravável em `/vault`. `lifecycle.observed` preserva os
valores históricos, não os apresenta como prova gerenciada; os resultados
atualizados do perfil direto estão nesta ficha. O estado candidato é
`manifest-approved`, sem `approved_release`.

O checkout local do índice recebeu os metadados reconciliados no commit
`b643578e0c604921888956b8d8ffeb31d228b5a8`. Ambos os arquivos passaram
pelos respectivos schemas e `scripts/catalog.py --check` confirmou o
catálogo vazio. A ficha e a receita estão vinculadas na extensão operacional;
o catálogo continua sem entrada para Notes. As evidências sanitizadas e seus
checksums estão versionados neste repositório, independentes da retenção dos
artefatos de CI. Sua disponibilidade remota, assim como a do vínculo no
índice, depende do envio dos respectivos commits locais. O Plano 18 qualifica
o gestor e entrega o mesmo pin ao Plano 19.
