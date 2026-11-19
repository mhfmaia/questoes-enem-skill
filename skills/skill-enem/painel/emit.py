#!/usr/bin/env python3
"""Manda um evento para o painel "matheusmaia questões" (aparece no Registro do enxame).

    python3 emit.py <pasta da geração> <agente> "<texto>" [--tipo info] [--dados '{"n":3}']

Agentes: matriz, texto-base, figura, comando, alternativas, distratores, gabarito, tri,
revisão-inep, diagramação, export  (pode acrescentar -01, -02…).

Tipos com efeito no painel:
  briefing   dados {"area","tema","n_itens","nivel","publico"}
  item       dados {"n","fase":"escrevendo"|"pronto"}
  parte      dados {"n","parte":"texto-base"|"figura"|"comando"|"alternativas"|"gabarito"}
  export     dados {"tex":true,"docx":true,"pdf":true}
  pronto                                     -> status PRONTO ✓

O painel só observa: este script nunca falha a geração (erros viram aviso e saída 0).
Também registra a pasta em ~/.skill-enem/projetos.json para o painel achar a geração.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path


def registrar(pasta: Path) -> None:
    reg = Path(os.environ.get("SKILL_ENEM_HOME", Path.home() / ".skill-enem")) / "projetos.json"
    reg.parent.mkdir(parents=True, exist_ok=True)
    try:
        lst = json.loads(reg.read_text(encoding="utf-8"))
    except Exception:
        lst = []
    if str(pasta) not in lst:
        lst.append(str(pasta))
        reg.write_text(json.dumps(lst, ensure_ascii=False, indent=1), encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta")
    ap.add_argument("agente")
    ap.add_argument("texto")
    ap.add_argument("--tipo", default="info")
    ap.add_argument("--dados", default=None)
    a = ap.parse_args()

    pasta = Path(a.pasta).expanduser().resolve()
    if pasta.suffix in (".json", ".pdf", ".docx", ".tex"):
        pasta = pasta.parent
    pasta.mkdir(parents=True, exist_ok=True)
    ev = {"t": time.time(), "agente": a.agente, "texto": a.texto, "tipo": a.tipo}
    if a.dados:
        try:
            ev["dados"] = json.loads(a.dados)
        except Exception:
            ev["dados_txt"] = a.dados
    with open(pasta / "painel_eventos.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(ev, ensure_ascii=False) + "\n")
    registrar(pasta)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:  # o painel nunca derruba a geração
        print(f"[painel] aviso: evento não gravado ({e})", file=sys.stderr)
