#!/usr/bin/env python3
"""Grava/atualiza o painel.json de uma geração (lido pelo painel "matheusmaia questões").

    python3 painel_json.py <pasta da geração>
        [--area CN] [--tema "Citologia"] [--n-itens 5] [--nivel misto] [--publico "3º ano EM"]
        [--itens '<JSON: lista de itens>'] [--prova prova.json] [--estado gerando|pronto] [--nome "..."]

Cada item (em --itens) pode vir no formato do painel ou no formato do JSON da prova
(o mesmo que vai para scripts/gerar_prova.py). Os itens são mesclados pelo número: mande
um item por vez, à medida que ele fica pronto.

Formato do painel, por item:
  {"n": 1, "area": "CN", "competencia": 4, "habilidade": "CN-H14", "eixo": "CF",
   "objeto": "...", "dificuldade": "médio", "b": 580, "gabarito": "C",
   "partes": [ {"tipo": "texto-base", "forma": "texto", "texto": "..."},
               {"tipo": "figura", "src": "figuras/fig01.png", "descricao": "..."},
               {"tipo": "tabela", "cabecalho": [...], "linhas": [[...]]},
               {"tipo": "referencia", "texto": "Texto elaborado para fins didáticos."},
               {"tipo": "comando", "texto": "..."},
               {"tipo": "alternativas", "itens": {"A": "...", "B": "...", ...}},
               {"tipo": "gabarito", "letra": "C"} ],
   "distratores": [{"letra": "A", "erro": "..."}], "justificativa": "..."}

--prova lê o JSON inteiro da prova e preenche briefing e itens de uma vez (bom para
recuperar uma geração que saiu sem alimentar o painel). Também liga cada figura ao PNG
que o gerar_prova.py criou em <pasta>/figuras/ (fig01.png, fig02_tikz.png…).

O painel só observa: este script nunca falha a geração (erros viram aviso e saída 0).
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MATRIZ_MD = HERE.parent / "references" / "matriz-de-referencia.md"
LETRAS = "ABCDE"
AREAS = {"LC": "LINGUAGENS, CÓDIGOS E SUAS TECNOLOGIAS", "CH": "CIÊNCIAS HUMANAS E SUAS TECNOLOGIAS",
         "CN": "CIÊNCIAS DA NATUREZA E SUAS TECNOLOGIAS", "MT": "MATEMÁTICA E SUAS TECNOLOGIAS"}
TIPOS_FIG = ("figura", "grafico", "tikz", "imagem", "descricao", "desenho")


# ------------------------------------------------------------------ matriz de referência
def ler_matriz() -> tuple[dict, dict]:
    """{"CN": [{"c":1,"texto":..., "h":[{"n":1,"texto":...}]}]}, {"CF": "Compreender fenômenos"}"""
    areas, eixos = {}, {}
    try:
        linhas = MATRIZ_MD.read_text(encoding="utf-8").splitlines()
    except Exception:
        return areas, eixos
    comp = None
    for i, l in enumerate(linhas):
        m = re.match(r"\|\s*(DL|CF|SP|CA|EP)\s*\|\s*([^|]+)\|", l)
        if m:
            eixos[m.group(1)] = m.group(2).strip()
            continue
        m = re.match(r"###\s+(LC|MT|CN|CH)\s+·\s+Competência de área\s+(\d+)", l)
        if m:
            texto = next((x.strip() for x in linhas[i + 1:i + 4] if x.strip() and not x.startswith("-")), "")
            comp = {"c": int(m.group(2)), "texto": texto, "h": []}
            areas.setdefault(m.group(1), []).append(comp)
            continue
        m = re.match(r"-\s+\*\*(LC|MT|CN|CH)-H(\d+)\*\*\s+—\s+(.+)", l)
        if m and comp is not None:
            comp["h"].append({"n": int(m.group(2)), "texto": m.group(3).strip()})
    return areas, eixos


def achar_habilidade(matriz: dict, sigla: str):
    m = re.match(r"(LC|MT|CN|CH)-H(\d+)", sigla or "")
    if not m:
        return None, None
    for comp in matriz.get(m.group(1), []):
        for h in comp["h"]:
            if h["n"] == int(m.group(2)):
                return comp, h
    return None, None


# ------------------------------------------------------------------ figuras do gerar_prova.py
class SemFiguras:
    """Item avulso (--itens): a numeração figNN só é confiável com a prova inteira (--prova)."""

    def src(self, fig: dict):
        return None


class ContaFiguras:
    """Reproduz a numeração do gerar_prova.py (figNN na ordem do documento, sem repetir figura igual)."""

    def __init__(self, pasta: Path):
        self.dir = pasta / "figuras"
        self.cont, self.cache = 0, {}

    def src(self, fig: dict):
        key = json.dumps(fig, sort_keys=True, ensure_ascii=False)
        if key not in self.cache:
            self.cont += 1
            nome = f"fig{self.cont:02d}"
            achado = None
            for cand in (f"{nome}_tikz.png", f"{nome}.png", f"{nome}_alt.png", f"{nome}.jpg", f"{nome}.jpeg"):
                if (self.dir / cand).exists():
                    achado = f"figuras/{cand}"
                    break
            self.cache[key] = achado
        return self.cache[key]


def blocos_do_item(item: dict) -> list:
    if item.get("blocos"):
        return item["blocos"]
    blocos = []
    tb = item.get("texto_base")
    if isinstance(tb, str) and tb.strip():
        blocos.append({"tipo": "texto", "conteudo": tb})
    elif isinstance(tb, list):
        blocos += [t if isinstance(t, dict) else {"tipo": "texto", "conteudo": t} for t in tb]
    for f in item.get("figuras", []) or []:
        blocos.append({"tipo": "figura", **f})
    if item.get("referencia"):
        blocos.append({"tipo": "referencia", "conteudo": item["referencia"]})
    return blocos


def do_formato_prova(item: dict, n: int, figs: ContaFiguras) -> dict:
    partes = []
    for b in blocos_do_item(item):
        if isinstance(b, str):
            b = {"tipo": "texto", "conteudo": b}
        t = b.get("tipo", "texto")
        if t in ("texto", "destaque", "verso", "poema", "rotulo"):
            partes.append({"tipo": "texto-base", "forma": "verso" if t == "poema" else t, "texto": b.get("conteudo", "")})
            if b.get("referencia"):
                partes.append({"tipo": "referencia", "texto": b["referencia"]})
        elif t == "referencia":
            partes.append({"tipo": "referencia", "texto": b.get("conteudo", "")})
        elif t == "tabela":
            partes.append({"tipo": "tabela", "titulo": b.get("titulo", ""), "cabecalho": b.get("cabecalho", []),
                           "linhas": b.get("linhas", [])})
        elif t in TIPOS_FIG:
            g = b.get("grafico") if isinstance(b.get("grafico"), dict) else {}
            espec = ("gráfico de " + g.get("tipo_grafico", "barras")) if g else (
                "desenho geométrico" if "desenho" in b or "elementos" in b else "TikZ" if "tikz" in b else
                "imagem" if "arquivo" in b else "descrição")
            parte = {"tipo": "figura", "src": figs.src(b), "descricao": b.get("descricao", ""),
                     "legenda": b.get("legenda") or b.get("titulo_figura") or "", "espec": espec}
            if g:
                parte["grafico"] = g  # o painel desenha uma prévia enquanto o PNG não existe
            partes.append(parte)
        else:
            partes.append({"tipo": "texto-base", "forma": "texto", "texto": str(b.get("conteudo", ""))})
    partes.append({"tipo": "comando", "texto": item.get("enunciado", "")})
    alts = item.get("alternativas", {})
    if isinstance(alts, list):
        alts = dict(zip(LETRAS, alts))
    alts_txt = {}
    for L in LETRAS:
        a = alts.get(L, "")
        if isinstance(a, dict):
            if a.get("figura"):
                figs.src(a["figura"])
            a = a.get("texto", "") or "[figura]"
        alts_txt[L] = a
    partes.append({"tipo": "alternativas", "itens": alts_txt})
    gab = (item.get("gabarito") or "").upper()
    partes.append({"tipo": "gabarito", "letra": gab})
    just = item.get("justificativas") or {}
    return {
        "n": item.get("numero", n), "area": item.get("area", ""), "competencia": item.get("competencia"),
        "habilidade": item.get("habilidade", ""), "eixo": item.get("eixo", ""), "objeto": item.get("objeto", ""),
        "dificuldade": item.get("dificuldade", ""), "b": item.get("b_estimado") or item.get("b"),
        "tempo_min": item.get("tempo_min"), "gabarito": gab, "partes": partes,
        "distratores": [{"letra": L, "erro": just.get(L, "")} for L in LETRAS if L != gab],
        "justificativa": just.get(gab, ""),
    }


def normaliza(item: dict, n: int, figs: ContaFiguras, matriz: dict, eixos: dict) -> dict:
    it = dict(item) if "partes" in item else do_formato_prova(item, n, figs)
    it.setdefault("n", n)
    it["n"] = int(it["n"])
    if not it.get("area") and re.match(r"(LC|MT|CN|CH)-", it.get("habilidade", "")):
        it["area"] = it["habilidade"][:2]
    comp, h = achar_habilidade(matriz, it.get("habilidade", ""))
    if comp:
        it.setdefault("competencia", comp["c"])
        it["competencia"] = it["competencia"] or comp["c"]
        it["competencia_texto"] = comp["texto"]
        it["habilidade_texto"] = h["texto"]
    if it.get("eixo") in eixos:
        it["eixo_nome"] = eixos[it["eixo"]]
    if not it.get("gabarito"):
        g = next((p.get("letra") for p in it.get("partes", []) if p.get("tipo") == "gabarito"), "")
        it["gabarito"] = g
    return it


def achar_prova(pasta: Path):
    for p in sorted(pasta.glob("*.json"), key=lambda x: -x.stat().st_mtime):
        if p.name == "painel.json":
            continue
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(d, dict) and isinstance(d.get("itens"), list):
                return p, d
        except Exception:
            pass
    return None, None


def registrar(pasta: Path) -> None:
    reg = Path(os.environ.get("PROVO_GEN_HOME", Path.home() / ".provo-gen")) / "projetos.json"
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
    ap.add_argument("--area"); ap.add_argument("--tema"); ap.add_argument("--n-itens", type=int)
    ap.add_argument("--nivel"); ap.add_argument("--publico"); ap.add_argument("--nome")
    ap.add_argument("--itens"); ap.add_argument("--prova"); ap.add_argument("--estado", choices=["gerando", "pronto"])
    a = ap.parse_args()

    pasta = Path(a.pasta).expanduser().resolve()
    if pasta.suffix in (".json", ".pdf", ".docx", ".tex"):
        pasta = pasta.parent
    pasta.mkdir(parents=True, exist_ok=True)
    pj_path = pasta / "painel.json"
    try:
        pj = json.loads(pj_path.read_text(encoding="utf-8"))
    except Exception:
        pj = {}
    matriz, eixos = ler_matriz()
    figs = ContaFiguras(pasta)
    b = pj.setdefault("briefing", {})
    pj.setdefault("nome", a.nome or pasta.name)
    if a.nome:
        pj["nome"] = a.nome

    prova = None
    if a.prova:
        pp = Path(a.prova).expanduser()
        if not pp.is_absolute() and not pp.exists():
            pp = pasta / pp
        prova = json.loads(pp.read_text(encoding="utf-8"))
    elif not pj.get("itens") and not a.itens:
        _, prova = achar_prova(pasta)

    itens = {it["n"]: it for it in pj.get("itens", [])}
    if prova:
        n0 = int(prova.get("numero_inicial", 1))
        figs = ContaFiguras(pasta)
        itens = {}
        for k, it in enumerate(prova["itens"]):
            x = normaliza(it, n0 + k, figs, matriz, eixos)
            itens[x["n"]] = x
        cab = prova.get("cabecalho", {})
        pj["caderno"] = {"modo": prova.get("modo", "enem"), "titulo": prova.get("titulo", ""), "subtitulo": prova.get("subtitulo", ""),
                         "area": cab.get("area", ""), "direita": " | ".join(x for x in [cab.get("dia", ""), cab.get("caderno", ""), cab.get("cor", "")] if x)}
        b.setdefault("n_itens", len(itens))
    if a.itens:
        figs = SemFiguras()
        novos = json.loads(a.itens)
        if isinstance(novos, dict):
            novos = [novos]
        base = max(itens, default=0)
        for k, it in enumerate(novos):
            x = normaliza(it, it.get("n") or it.get("numero") or base + k + 1, figs, matriz, eixos)
            itens[x["n"]] = x

    pj["itens"] = [itens[k] for k in sorted(itens)]
    for campo, val in (("area", a.area), ("tema", a.tema), ("n_itens", a.n_itens), ("nivel", a.nivel), ("publico", a.publico)):
        if val is not None:
            b[campo] = val.upper() if campo == "area" else val
    areas_usadas = sorted({it.get("area") for it in pj["itens"] if it.get("area") in AREAS} | ({b["area"]} if b.get("area") in AREAS else set()))
    if not b.get("area") and len(areas_usadas) == 1:
        b["area"] = areas_usadas[0]
    if not b.get("n_itens") and pj["itens"]:
        b["n_itens"] = len(pj["itens"])
    pj["matriz"] = {ar: matriz[ar] for ar in areas_usadas if ar in matriz}
    pj["eixos"] = eixos
    pj.setdefault("caderno", {})
    if not pj["caderno"].get("area"):
        pj["caderno"]["area"] = AREAS.get(b.get("area", ""), "SIMULADO MULTIDISCIPLINAR")
    if a.estado:
        pj["estado"] = a.estado
    pj.setdefault("estado", "gerando")
    pj_path.write_text(json.dumps(pj, ensure_ascii=False, indent=1), encoding="utf-8")
    registrar(pasta)
    print(pj_path)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception as e:  # o painel nunca derruba a geração
        print(f"[painel] aviso: painel.json não atualizado ({e})", file=sys.stderr)
