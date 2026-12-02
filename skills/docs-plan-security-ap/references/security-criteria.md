# Criterios de Seguranca

Catalogo canonico dos 20 criterios usados pelo AP de seguranca do DOCS.

Cada criterio tem um ID estavel (`SEC-NN`), um grupo padrao e quatro blocos:

- verificar: o que o subplano 01 deve inspecionar sem alterar o sistema;
- onde olhar: evidencias tipicas em codigo, configuracao, infra e CI;
- testar: como os subplanos de teste e correcao comprovam conformidade;
- corrigir: correcoes tipicas quando o criterio falha.

Um criterio so pode ser `nao-aplicavel` com justificativa baseada no sistema
real (ex.: sistema sem banco relacional para SEC-10). Criterio nunca some do
plano por omissao.

## Mapa padrao de subplanos

| Subplano | Criterios |
|---|---|
| `01-verificacao-geral__sp` | SEC-01 a SEC-20 (somente verificacao) |
| `02-borda-e-transporte__sp` | SEC-01, SEC-02, SEC-03 |
| `03-identidade-e-acesso__sp` | SEC-04, SEC-05, SEC-06, SEC-07, SEC-08 |
| `04-entrada-de-dados__sp` | SEC-09, SEC-10, SEC-11 |
| `05-segredos-criptografia-e-dependencias__sp` | SEC-12, SEC-13, SEC-14 |
| `06-continuidade-e-observabilidade__sp` | SEC-15, SEC-16, SEC-17, SEC-18, SEC-19, SEC-20 |

Racional dos grupos:

- borda e transporte: tudo que protege a fronteira HTTP antes da regra de negocio;
- identidade e acesso: quem e o usuario, por quanto tempo e o que ele pode fazer,
  incluindo privilegios de contas tecnicas;
- entrada de dados: tudo que trata dado nao confiavel vindo do cliente;
- segredos, criptografia e dependencias: protecao de material sensivel e da
  cadeia de suprimentos;
- continuidade e observabilidade: capacidade de mudar, detectar, reverter e
  recuperar o sistema com seguranca.

---

## Grupo: borda e transporte

### SEC-01 - Protocolo HTTPS

- verificar: todo trafego externo usa TLS; HTTP redireciona para HTTPS; HSTS
  presente; cookies com `Secure`; nenhuma URL `http://` para APIs ou assets em
  producao; versao minima de TLS 1.2.
- onde olhar: proxy reverso, load balancer, ingress, config do servidor web,
  middleware de redirect, variaveis de URL base, configuracao de cookies.
- testar: requisicao HTTP retorna 301/308 para HTTPS; resposta contem
  `Strict-Transport-Security`; cookies de sessao com `Secure`; varredura de
  URLs hardcoded `http://`.
- corrigir: forcar redirect, habilitar HSTS, ajustar flags de cookie, trocar
  URLs hardcoded por configuracao.

### SEC-02 - CORS configurado

- verificar: origens permitidas sao lista explicita; nao ha `*` combinado com
  credenciais; metodos e headers permitidos sao minimos; origem nao e refletida
  sem validacao.
- onde olhar: middleware CORS, config do gateway, headers definidos manualmente.
- testar: preflight com origem nao autorizada e rejeitado; origem autorizada
  recebe headers corretos; `Access-Control-Allow-Credentials` so com origem
  explicita.
- corrigir: allowlist por ambiente via configuracao, remover reflexao de origem,
  reduzir metodos e headers.

### SEC-03 - Rate limit nas rotas

- verificar: rotas de login, cadastro, recuperacao de senha, MFA e endpoints
  caros possuem limite; existe limite global; resposta 429 com `Retry-After`.
- onde olhar: middleware de rate limit, gateway/WAF, configuracao por rota,
  storage de contadores (memoria vs. compartilhado entre instancias).
- testar: rajada acima do limite recebe 429; limite por IP e por conta nas
  rotas de autenticacao; limite funciona com mais de uma instancia.
- corrigir: aplicar limite por rota sensivel, usar storage compartilhado,
  adicionar backoff progressivo em autenticacao.

---

## Grupo: identidade e acesso

### SEC-04 - Senhas com hash

- verificar: senhas armazenadas com algoritmo adaptativo (argon2id, bcrypt,
  scrypt) e custo adequado; nunca em texto puro, MD5, SHA-1 ou SHA-256 simples;
  senha nunca aparece em log ou resposta.
- onde olhar: modelo de usuario, servico de autenticacao, migrations da tabela
  de usuarios, seeds, logs de request.
- testar: senha persistida nao e igual ao input e tem prefixo do algoritmo;
  verificacao de senha correta/incorreta; logs nao contem o campo senha.
- corrigir: migrar para argon2id/bcrypt com rehash no proximo login, mascarar
  campos sensiveis em logs.

### SEC-05 - MFA

- verificar: existe segundo fator para contas administrativas e, quando o
  produto exigir, para usuarios; codigos TOTP/OTP tem expiracao e uso unico;
  recuperacao de MFA nao contorna o fator.
- onde olhar: fluxo de login, servico de OTP/TOTP, tabelas de fatores,
  endpoints de recuperacao.
- testar: login de conta com MFA sem segundo fator nao gera sessao completa;
  codigo reutilizado ou expirado e rejeitado; tentativas de codigo sao limitadas.
- corrigir: exigir MFA para perfis privilegiados, invalidar codigo apos uso,
  limitar tentativas, proteger fluxo de recuperacao.

### SEC-06 - Expiracao de sessao

- verificar: sessoes e tokens tem expiracao absoluta e por inatividade; logout
  invalida no servidor; refresh token rotaciona; troca de senha encerra sessoes.
- onde olhar: config de sessao, emissao de JWT (`exp`), refresh flow, store de
  sessao, handler de logout.
- testar: token expirado retorna 401; token apos logout e rejeitado; refresh
  reutilizado e rejeitado; sessoes caem apos troca de senha.
- corrigir: definir TTLs, revogacao server-side, rotacao de refresh token.

### SEC-07 - Controle de acesso

- verificar: toda rota protegida checa autenticacao e autorizacao no servidor;
  objetos sao filtrados pelo dono (sem IDOR); rotas admin exigem perfil;
  autorizacao nao depende apenas do frontend.
- onde olhar: middlewares/guards, decorators de rota, queries por ID, politicas
  RBAC/ABAC, inventario de rotas.
- testar: matriz perfil x rota com chamadas sem token, com token de outro
  usuario e com perfil insuficiente; acesso a recurso de outro tenant/usuario
  retorna 403/404.
- corrigir: guard padrao deny-by-default, checagem de ownership na camada de
  dados, centralizar politicas.

### SEC-08 - Principio do menor privilegio

- verificar: usuario do banco da aplicacao nao e superuser/owner; contas de
  servico, tokens de CI e IAM tem apenas permissoes necessarias; containers nao
  rodam como root; perfis de aplicacao nao concedem permissoes amplas por padrao.
- onde olhar: strings de conexao, scripts de provisionamento, IaC, Dockerfile,
  workflows de CI, politicas IAM, seeds de perfis.
- testar: usuario da aplicacao nao consegue executar DDL ou acessar schemas
  alheios; container roda com UID nao root; token de CI nao tem escopo de admin.
- corrigir: separar usuario de migration e usuario de runtime, reduzir escopos,
  `USER` nao root, revisar perfis default.

---

## Grupo: entrada de dados

### SEC-09 - Validacao de dados

- verificar: toda entrada externa (body, query, params, headers, uploads,
  webhooks) e validada no servidor por schema com tipo, tamanho, formato e
  allowlist; campos extras sao rejeitados ou ignorados (sem mass assignment).
- onde olhar: DTOs, schemas (zod, joi, pydantic, class-validator, etc.),
  controllers, handlers de upload.
- testar: payload com tipo errado, tamanho excessivo, campo extra privilegiado
  (ex.: `role`) e arquivo invalido e rejeitado com 400/422.
- corrigir: schema por endpoint, limites de tamanho, allowlist de campos,
  validacao de MIME e tamanho em upload.

### SEC-10 - Protecao contra SQL Injection

- verificar: consultas usam parametros ou ORM; nao ha concatenacao ou
  interpolacao de entrada em SQL; `raw queries` e ordenacao dinamica usam
  allowlist.
- onde olhar: repositorios, uso de `raw`, `query(`, `execute(`, template strings
  com SQL, filtros e ordenacao dinamicos.
- testar: payloads classicos de injecao em filtros, busca e ordenacao nao alteram
  a consulta nem geram erro de SQL exposto; teste de unidade no repositorio.
- corrigir: parametrizar, allowlist para nomes de coluna, remover erros de banco
  das respostas.

### SEC-11 - Sanitizacao de dados

- verificar: saida e codificada conforme contexto (HTML, atributo, URL, JS);
  HTML rico passa por sanitizador; nao ha `innerHTML`/`dangerouslySetInnerHTML`
  com dado do usuario; nomes de arquivo e caminhos sao normalizados; headers CSP
  presentes quando ha frontend.
- onde olhar: templates, componentes de frontend, renderizacao de markdown,
  geracao de arquivos/CSV, manipulacao de caminhos.
- testar: payload XSS armazenado e refletido e renderizado inerte; path
  traversal em nome de arquivo e bloqueado; injecao de formula em CSV
  neutralizada.
- corrigir: escape por contexto, sanitizador com allowlist, CSP, normalizacao
  de caminho.

---

## Grupo: segredos, criptografia e dependencias

### SEC-12 - Secrets fora do codigo

- verificar: nenhuma chave, senha, token ou certificado privado no repositorio
  ou no historico git; `.env` fora do versionamento; secrets vem de variaveis de
  ambiente ou cofre; arquivos de exemplo usam valores ficticios.
- onde olhar: codigo, configs, `docker-compose`, IaC, workflows de CI,
  `.gitignore`, historico git.
- testar: varredura com ferramenta de secret scanning no working tree e no
  historico; build falha se `.env` for versionado.
- corrigir: mover para cofre/variaveis, rotacionar todo segredo que ja foi
  versionado, adicionar scanning ao CI.

### SEC-13 - Criptografia de dados sensiveis

- verificar: dados sensiveis (documentos, dados pessoais, tokens de terceiros,
  dados financeiros) sao identificados; criptografados em repouso quando
  exigido; chaves fora do banco e com rotacao; backups tambem cifrados.
- onde olhar: modelos e colunas sensiveis, config do storage/banco, servico de
  KMS, politica de backup.
- testar: valor persistido de campo sensivel nao e legivel em texto puro;
  descriptografia funciona com a chave correta e falha sem ela.
- corrigir: criptografia em nivel de campo ou storage, KMS, plano de rotacao de
  chave, migracao de dados existentes.

### SEC-14 - Dependencias atualizadas

- verificar: existe lockfile; nenhuma dependencia com CVE critica/alta conhecida
  sem mitigacao; runtime e imagem base suportados; atualizacao automatica ou
  rotina definida.
- onde olhar: manifests e lockfiles, Dockerfile, CI, bots de atualizacao.
- testar: auditoria de dependencias da stack (ex.: `npm audit`, `pip-audit`,
  `composer audit`, `dotnet list package --vulnerable`, `govulncheck`) sem
  vulnerabilidades criticas/altas abertas; suite de testes passa apos upgrade.
- corrigir: atualizar pacotes, fixar versoes, habilitar bot de atualizacao,
  registrar risco aceito quando nao houver correcao.

---

## Grupo: continuidade e observabilidade

### SEC-15 - Migrations

- verificar: schema do banco e versionado por migrations; migrations rodam em
  pipeline e nao manualmente; nao ha alteracao de schema fora delas; migrations
  destrutivas sao revisadas.
- onde olhar: pasta de migrations, scripts de deploy, CI, historico de schema.
- testar: banco vazio sobe ate a versao atual so com migrations; estado das
  migrations em ambiente de teste corresponde ao codigo.
- corrigir: criar baseline, mover alteracoes manuais para migrations, gate de
  revisao para migrations destrutivas.

### SEC-16 - Rollback

- verificar: cada migration tem down ou estrategia documentada; deploy da
  aplicacao pode voltar a versao anterior; mudancas de schema sao compativeis
  com a versao anterior durante a transicao.
- onde olhar: migrations, pipeline de deploy, estrategia de release, feature
  flags.
- testar: em ambiente isolado, aplicar e reverter a ultima migration sem perda
  inesperada; reimplantar versao anterior e validar smoke test.
- corrigir: escrever downs, adotar expand/contract, documentar procedimento de
  rollback.

### SEC-17 - Backup automatico

- verificar: backups automaticos com frequencia definida; retencao definida;
  copia fora do ambiente principal; backups cifrados; restauracao testada
  periodicamente.
- onde olhar: config do provedor de banco/storage, jobs agendados, IaC,
  documentacao operacional.
- testar: existe backup recente; restauracao em ambiente isolado gera base
  integra.
- corrigir: agendar backup, definir retencao e copia externa, cifrar, agendar
  teste de restauracao.

### SEC-18 - Plano de recuperacao

- verificar: existe plano de recuperacao de desastres com RPO e RTO, papeis,
  contatos e passos; plano cobre perda de banco, vazamento de segredo e
  indisponibilidade do provedor.
- onde olhar: documentacao operacional, runbooks, `references/build-documentation/` e `references/execution-references/` do DOCS.
- testar: exercicio de mesa ou simulacao em ambiente isolado mede tempo real de
  recuperacao contra RTO/RPO.
- corrigir: escrever runbook, definir RPO/RTO, agendar exercicios.

### SEC-19 - Logs de seguranca

- verificar: eventos de seguranca sao registrados (login ok/falha, MFA, troca de
  senha, mudanca de permissao, acesso negado, acoes admin); logs tem timestamp,
  ator, origem e correlacao; logs nao contem senhas, tokens ou dados sensiveis;
  logs sao centralizados e protegidos contra alteracao.
- onde olhar: logger, middlewares de auditoria, config de destino dos logs,
  politica de retencao.
- testar: cada evento de seguranca gera registro estruturado; campos sensiveis
  aparecem mascarados.
- corrigir: logger de auditoria estruturado, mascaramento, envio centralizado,
  retencao.

### SEC-20 - Monitoramento de alertas

- verificar: existem alertas para picos de falha de login, 401/403/429/5xx,
  indisponibilidade, uso anomalo e falha de backup; alertas tem destino e
  responsavel.
- onde olhar: ferramenta de monitoramento/APM, regras de alerta, health checks,
  configuracao de on-call.
- testar: disparo controlado em ambiente de teste gera alerta no canal certo.
- corrigir: definir regras e limiares, health checks, canal e responsavel.
