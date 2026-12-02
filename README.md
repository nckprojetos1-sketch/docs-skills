# DOCS Skills (v2)

Skills do metodo DOCS para Claude Code e Codex. O DOCS e infraestrutura de contexto escrita para
agentes de IA: cada repositorio ganha uma pasta `DOCS-Engenharia-de-Contexto/` com a fonte de verdade
do sistema (`references/`), material reutilizavel (`utilities/`) e os planos organizados por status
(`plans/<status>/`). O metodo completo esta em
[`scaffold/DOCS-Engenharia-de-Contexto/help/method.md`](scaffold/DOCS-Engenharia-de-Contexto/help/method.md).

## Instalar / atualizar

```powershell
npx --yes github:nckprojetos1-sketch/docs-skills
```

Com o repositorio clonado:

```powershell
python .\scripts\install_docs_skills.py
```

O instalador copia as 6 skills para `~/.claude/skills`, `~/.codex/skills` e `~/.agents/skills`,
embute o scaffold na skill `docs`, valida tudo e tira do caminho as skills da v1 (`docs-init`,
`docs-analyze`, `docs-executor`, `docs-plan-ap`, `docs-plan-sddr`, `docs-reviewer`,
`docs-clean-plan-context`): pastas vao para `~/.docs-skills-backups/<data>/`, links/junctions sao
removidos. Opcoes: `--only claude|codex|agents`, `--target-root <pasta>` (teste), `--keep-legacy`.
Reinicie o Claude Code / Codex depois.

## As 6 skills

| Skill | Papel |
| --- | --- |
| `docs` | Entrada. Cria o DOCS e documenta o sistema (bootstrap), migra layouts antigos, analisa qual plano e dono, revisa a saude do DOCS, lembra branches pendentes e roteia. |
| `docs-plan` | Decide entre sem plano / SDDR / AP, entrevista o usuario (grill com recomendacao) e escreve o plano. Modo intake: transforma um pedido estruturado (botao "reportar problema") em SDDR sem perguntas. |
| `docs-plan-security-ap` | AP de seguranca: subplano 01 so de verificacao contra 20 criterios (gera `report-vulnerabilidades.md`) e ate 5 subplanos de testes e correcoes em paralelo. Criada por Gabriel Cunha, adaptada ao v2. |
| `docs-execute` | Executa: mudanca direta, SDDR, ou AP orquestrado com subagentes em worktrees (pergunta preset de modelos e paralelismo). Fecha o plano e revisa/mergeia branches quando pedido. |
| `docs-recycle` | Depois da execucao: base do planejamento vai para o report, verdades duraveis para `references/`, apaga prd/spec/prompts. |
| `docs-pdf-context` | Transforma um PDF de requisitos em pacote de contexto para planejar. |

## `docs.py`

`skills/docs/scripts/docs.py` faz a parte mecanica e imprime JSON:
`init`, `list`, `check`, `branches`, `new-sddr`, `new-ap`, `new-subplan`, `move`, `recycle`,
`migrate` (dry run por padrao; `--apply` executa). As outras skills chamam esse script.

## Estrutura deste repositorio

```text
scaffold/DOCS-Engenharia-de-Contexto/   fonte unica do metodo (help/method.md, templates, pastas)
skills/<nome>/                          SKILL.md, agents/openai.yaml, references/, scripts/
scripts/install_docs_skills.py          instalador (bin/ so repassa para ele)
tests/                                  pytest do docs.py, docs-plan-security-ap e docs-pdf-context
```

## Desenvolvimento

- Mudou o metodo? Edite `scaffold/.../help/method.md` e os templates, suba a versao em
  `scaffold/.../.docs-version` (repos existentes recebem o help novo no proximo `docs.py init`).
- Instrucoes das skills em ingles; conteudo gerado nos repos (planos, reports, references) em PT-BR.
- Rode `python -m pytest tests -q` e reinstale.
