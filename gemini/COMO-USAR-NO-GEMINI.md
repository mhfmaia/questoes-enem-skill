# Como usar a provo-gen no Gemini

O Gemini tem dois caminhos. O **Gemini CLI** (terminal) roda a skill completa, com os mesmos arquivos do Claude.
O **Gem** (gemini.google.com) funciona no navegador e no celular, sem instalar nada, com um layout mais simples.

| | Gemini CLI (terminal) | Gem (site e app) |
|---|---|---|
| Instalação | um comando | criar o Gem e enviar os arquivos |
| Word e PDF | layout de caderno (duas colunas, faixa preta, letras em círculo) | gerados pelo próprio Gemini, layout simples |
| Gráficos e figuras | desenhados em código, iguais aos do Claude | tabelas e gráficos quando o Gemini conseguir |
| Painel ao vivo | sim | não |

## Opção A — Gemini CLI (recomendada para o layout completo)

Precisa de: [Node.js 20+](https://nodejs.org), `git`, Python 3 e o
[Gemini CLI](https://github.com/google-gemini/gemini-cli) atualizado (`npm install -g @google/gemini-cli@latest`).

1. Instale a provo-gen como **extensão** (traz a skill e o comando `/provo-gen`):

   ```bash
   gemini extensions install https://github.com/mhfmaia/questoes-enem-skill
   ```

   Rode o comando no terminal, fora do Gemini CLI. O Gemini mostra um aviso de segurança sobre extensões de terceiros:
   leia e confirme para continuar. Para atualizar depois: `gemini extensions update provo-gen`.

2. Instale as bibliotecas Python (uma vez):

   ```bash
   pip install python-docx matplotlib reportlab pymupdf
   ```

3. Abra o Gemini CLI (`gemini`) e digite, por exemplo:

   ```
   /provo-gen 5 questões de Biologia sobre vacinas, nível médio
   ```

   Na primeira vez, o Gemini pede permissão para ativar a skill e para rodar os scripts: aceite.
   Sem o comando, você também pode pedir "use a provo-gen para criar…".

**Outras formas de instalar no Gemini CLI**
- Só a skill, sem o comando `/provo-gen`:
  `gemini skills install https://github.com/mhfmaia/questoes-enem-skill --path skills/provo-gen`
- Pelo instalador do projeto (copia a skill para `~/.gemini/skills` e o comando para `~/.gemini/commands`):
  `curl -fsSL https://raw.githubusercontent.com/mhfmaia/questoes-enem-skill/main/install/install.sh | bash -s -- --gemini --deps`
  (no Windows: baixe o `install.ps1` e rode `.\install.ps1 -Gemini -Deps`).
- Para conferir: dentro do Gemini CLI, `/skills list` deve mostrar `provo-gen`.

## Opção B — Gem no site ou no app do Gemini

1. Baixe `provo-gen-gemini.zip` na página **Releases** do repositório e descompacte.
2. Em [gemini.google.com](https://gemini.google.com), abra **Gems → Novo Gem** (ou **Explorar Gems → Criar**).
3. **Nome:** `provo-gen — Questões e provas`.
   **Descrição:** `Cria questões inéditas de qualquer disciplina com Word e PDF prontos para imprimir. Por @matheusmaiabio.`
4. **Instruções:** cole todo o conteúdo de `LEIA-instrucoes-para-colar-no-Gem.md`.
5. **Conhecimento:** envie os arquivos da pasta `conhecimento/` (são 7 arquivos .md).
6. Salve e converse com o Gem: `/provo-gen 10 questões de fotossíntese para AULA PARTICULAR`.
7. Para compartilhar com outros professores, use o botão de compartilhar do Gem.

**Sobre os arquivos no Gem:** o Word e o PDF são criados pelo recurso de criação de arquivos do Gemini, que pode
não estar disponível em todas as contas. Quando não estiver, use **Exportar para o Documentos Google** e baixe como
Word ou PDF. Para o layout de caderno em duas colunas, peça ao Gem "me dê o JSON da prova" e gere os arquivos no
computador com `python skills/provo-gen/scripts/gerar_prova.py prova.json --saida saida`.

## Observações
- Os recursos do Gemini mudam com frequência. Se algum nome de menu estiver diferente, procure por "Gems" e por
  "Extensões" na ajuda do Gemini.
- Revise sempre as questões antes de aplicar: a IA pode errar conceitos ou cálculos.
