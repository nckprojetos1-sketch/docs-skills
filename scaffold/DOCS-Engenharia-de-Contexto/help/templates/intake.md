# Intake - pedido autonomo

Formato aceito pelo `docs-plan` em modo intake (JSON ou Markdown com os mesmos campos).

```json
{
  "id": "2026-12-01T14-03-22__a1b2",
  "origem": "botao-reportar-problema",
  "usuario": "nome ou id (sem dados sensiveis)",
  "quando": "2026-12-01T14:03:22-03:00",
  "transcricao": "texto do audio, revisado pelo usuario quando possivel",
  "tela": {
    "rota": "/pedidos/123",
    "titulo": "Pedido #123",
    "aba": "Itens",
    "secoes_visiveis": ["cabecalho", "itens"],
    "ultimo_controle": "botao Salvar",
    "extra": {}
  },
  "anexos": ["caminho/para/print.png"]
}
```

Regras:
- `transcricao` e `tela.rota` sao obrigatorios; o resto e opcional.
- O agente nao pergunta nada: o que for ambiguo vira `Suposicao:` registrada no `prd.md`.
- Todo pedido vira um SDDR (compacto quando a correcao e pequena) na branch `sddr/<slug>`;
  o `id` do pedido vai para o `prd.md` (evita processar o mesmo pedido duas vezes).
- Ao terminar, o agente escreve `resultado.md` ao lado do pedido (branch, status, resumo) e, se a
  fila tiver `pendentes/` e `concluidos/`, move o pedido para `concluidos/`.
