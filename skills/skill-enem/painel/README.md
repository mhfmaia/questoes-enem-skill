# matheusmaia questões — painel ao vivo

Painel local que mostra a **skill-enem** criando as questões, no estilo de um editor: briefing, Matriz de
Referência acendendo habilidade por habilidade, registro do enxame (11 agentes com cursor e cor), a página do
caderno do ENEM sendo diagramada ao vivo, ficha técnica, distribuição da TRI, grade de gabarito, distratores e
a timeline com as trilhas TEXTO-BASE, FIGURA, COMANDO, ALTERNATIVAS, REVISÃO e EXPORT. Ele não mexe nas
questões: só lê o que a skill escreve.

## Abrir

Dê dois cliques em **`abrir-painel-questoes.command`** (nesta pasta ou na raiz do repositório). Ou rode:

```bash
python3 ~/.claude/skills/skill-enem/painel/server.py      # http://localhost:8789
```

O painel só aceita conexões deste computador (127.0.0.1).

## Modos

- **AO VIVO**: segue sozinho a geração mais recente e anima o que entrou de novo. Lê o `painel.json` e os
  eventos a cada ~1,5 s, mais os eventos automáticos quando o `.tex`, as figuras, o `.docx` ou o PDF mudam.
- **REPLAY**: encena uma geração pronta em ~40 a 60 s a partir do `painel.json` e do PDF final: briefing,
  matriz, cada item escrito parte por parte (texto-base → figura/tabela → comando → alternativas → gabarito),
  distratores, TRI, revisão INEP e diagramação. Termina folheando as páginas do PDF. Bom para gravar a tela.
  Atalhos: `R` ou **▶ RODAR** roda o replay.

O replay anda num relógio próprio movido por `requestAnimationFrame` e pelo tempo decorrido: com a aba em
segundo plano ele pausa e continua de onde parou, sem travar nem pular etapas. Se a geração sumir no meio,
o painel mostra o aviso e não quebra.

Parâmetros de URL:

- `?projeto=<nome>`: abre essa geração (parte do nome da pasta ou do título).
- `?auto=1`: começa o replay sozinho.
- `?vel=1.5`: acelera o replay.
- `?modo=live`: abre direto no AO VIVO.

Exemplo: `http://localhost:8789/?projeto=citologia&auto=1&vel=1.2`

Dica para gravar: tela cheia no navegador (⌃⌘F), `⌘⇧5` para gravar e `?auto=1` na URL.

## Onde ele procura gerações

No registro `~/.skill-enem/projetos.json` (o `emit.py` e o `painel_json.py` registram a pasta sozinhos) e nas
subpastas de `~/questoes-enem`, `~/Documents/questoes-enem`, `~/Desktop/questoes-enem` e `saida_enem/`, desde
que tenham `painel.json` ou `painel_eventos.jsonl`.

## Como a skill alimenta o painel

| arquivo | o que é |
|---|---|
| `emit.py <pasta> <agente> "<texto>" [--tipo] [--dados JSON]` | grava um evento em `<pasta>/painel_eventos.jsonl` (aparece no Registro do enxame) |
| `painel_json.py <pasta> [--area --tema --n-itens --nivel --publico --estado gerando\|pronto --itens JSON --prova prova.json]` | atualiza `<pasta>/painel.json`: briefing e, para cada item, número, competência, habilidade, eixo, dificuldade, b estimado, gabarito, distratores e as partes do item na ordem de criação |
| `server.py` | servidor local (Python 3, sem dependências) e observador de arquivos |
| `index.html` | o painel |

Agentes: `matriz`, `texto-base`, `figura`, `comando`, `alternativas`, `distratores`, `gabarito`, `tri`,
`revisão-inep`, `diagramação` e `export` (pode acrescentar `-01`, `-02`…).

`--itens` aceita o item no formato do JSON da prova (o mesmo do `gerar_prova.py`) ou no formato do painel, e
mescla pelo número: mande um item por vez. `--prova` lê a prova inteira, preenche tudo de uma vez e liga cada
figura ao PNG que o `gerar_prova.py` criou em `<pasta>/figuras/`. Enquanto o PNG não existe, o painel desenha
uma prévia do gráfico a partir dos dados do item. O texto de cada habilidade e competência vem da
`references/matriz-de-referencia.md`.

Sequência típica (a regra completa está na seção "Painel ao vivo" do `SKILL.md`):

```bash
P=~/.claude/skills/skill-enem/painel; G=~/questoes-enem/citologia-5q
python3 $P/painel_json.py $G --area CN --tema "Citologia" --n-itens 5 --estado gerando
python3 $P/emit.py $G matriz "Q01 → CN-H14 · eixo CF"
python3 $P/painel_json.py $G --itens '{"numero":1, "habilidade":"CN-H14", ...}'
# ... um item por vez ...
python3 $P/painel_json.py $G --prova $G/prova.json --estado pronto
python3 $P/emit.py $G export "Word e PDF prontos" --tipo pronto
```

Se algum comando do painel falhar, a geração segue normalmente: o painel nunca muda o LaTeX, o .docx ou o PDF.
As miniaturas das páginas do PDF usam o pdf.js (cdnjs); sem internet, aparecem só os cartões dos arquivos.
