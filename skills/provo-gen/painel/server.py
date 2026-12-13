#!/usr/bin/env python3
"""matheusmaia questões — painel ao vivo da provo-gen.

Servidor local (só 127.0.0.1) que acha as gerações de questões da skill, entrega o estado
(painel.json + arquivos .tex/.docx/.pdf + figuras) e os eventos (painel_eventos.jsonl) para o
painel em index.html, e serve os arquivos da geração (figuras e PDF) para o canvas.
Também observa os arquivos e gera eventos sozinho (LaTeX atualizado, figura pronta,
Word e PDF prontos).

Uso:
    python3 server.py              # http://localhost:8789
    python3 server.py --port 9000
"""
from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import os
import re
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

HERE = Path(__file__).resolve().parent
HOME = Path.home()
CFG = Path(os.environ.get("PROVO_GEN_HOME", HOME / ".provo-gen"))
REG = CFG / "projetos.json"
# pastas onde as gerações costumam ficar (cada subpasta com painel.json ou eventos é uma geração)
ROOTS = [HOME / "provo-gen", HOME / "Documents" / "provo-gen", HOME / "Desktop" / "provo-gen",
         HOME / "saida_provo_gen",
         # pastas usadas pelas versões antigas
         HOME / "questoes-enem", HOME / "Documents" / "questoes-enem", HOME / "Desktop" / "questoes-enem",
         HOME / "saida_enem", HOME / "Documents" / "saida_enem", HOME / "Desktop" / "saida_enem"]

LOCK = threading.Lock()
SNAP: dict[str, dict] = {}


def b64(p: str) -> str:
    return base64.urlsafe_b64encode(p.encode()).decode().rstrip("=")


def unb64(s: str) -> str:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4)).decode()


def is_proj(d: Path) -> bool:
    return d.is_dir() and ((d / "painel.json").exists() or (d / "painel_eventos.jsonl").exists())


def registered() -> list[str]:
    try:
        return json.loads(REG.read_text(encoding="utf-8"))
    except Exception:
        return []


def find_projects() -> list[dict]:
    cands, seen, out = [], set(), []
    for r in ROOTS:
        try:
            if r.exists():
                cands.append(r)
                cands += [d for d in r.iterdir() if d.is_dir() and not d.name.startswith(".")]
        except Exception:
            pass
    cands += [Path(p) for p in registered()]
    for d in cands:
        try:
            d = d.resolve()
            if str(d) in seen or not is_proj(d):
                continue
        except Exception:
            continue
        seen.add(str(d))
        mt = 0
        for n in ("painel.json", "painel_eventos.jsonl"):
            if (d / n).exists():
                mt = max(mt, (d / n).stat().st_mtime)
        nome = d.name
        try:
            nome = json.loads((d / "painel.json").read_text(encoding="utf-8")).get("nome") or nome
        except Exception:
            pass
        out.append({"name": nome, "dir": str(d), "id": b64(str(d)), "mtime": mt})
    out.sort(key=lambda x: -x["mtime"])
    return out


def known(d: Path) -> bool:
    return any(p["dir"] == str(d.resolve()) for p in find_projects())


def emit(pasta: Path, agente: str, texto: str, tipo: str = "auto", dados: dict | None = None) -> None:
    ev = {"t": time.time(), "agente": agente, "texto": texto, "tipo": tipo}
    if dados:
        ev["dados"] = dados
    try:
        with LOCK, open(pasta / "painel_eventos.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(ev, ensure_ascii=False) + "\n")
    except Exception:
        pass


def newest(pasta: Path, ext: str) -> list[str]:
    fs = [p for p in pasta.glob(f"*{ext}") if p.is_file()]
    fs.sort(key=lambda p: (p.stem.endswith("_gabarito"), -p.stat().st_mtime))
    return [p.name for p in fs]


def build_state(pasta: Path) -> dict:
    pj = {}
    try:
        pj = json.loads((pasta / "painel.json").read_text(encoding="utf-8"))
    except Exception:
        pass
    files = {}
    for p in [pasta / "painel.json", *pasta.glob("*.tex"), *pasta.glob("*.pdf"), *pasta.glob("*.docx"),
              *((pasta / "figuras").glob("fig*.png") if (pasta / "figuras").exists() else [])]:
        try:
            if p.exists():
                files[str(p.relative_to(pasta))] = p.stat().st_mtime
        except Exception:
            pass
    pdfs, docx, tex = newest(pasta, ".pdf"), newest(pasta, ".docx"), newest(pasta, ".tex")
    return {
        "name": pj.get("nome") or pasta.name, "dir": str(pasta), "id": b64(str(pasta)), "painel": pj,
        "pdf": pdfs[0] if pdfs else None, "docx": docx[0] if docx else None, "tex": tex[0] if tex else None,
        "pdfs": pdfs, "docxs": docx, "texs": tex,
        "pdf_mtime": max((files[k] for k in files if k.endswith(".pdf")), default=0),
        "files": files,
    }


RULES = [
    (r"^painel\.json$", "diagramação", lambda m: "painel.json atualizado"),
    (r"^figuras/(fig\d+)(?:_tikz|_alt)?\.png$", "figura", lambda m: f"figura {m.group(1)} pronta"),
    (r"^(.+)\.tex$", "diagramação", lambda m: f"LaTeX atualizado · {m.group(1)}.tex"),
    (r"^(.+)\.docx$", "export", lambda m: f"Word pronto ✓ {m.group(1)}.docx"),
    (r"^(.+)\.pdf$", "export", lambda m: f"PDF pronto ✓ {m.group(1)}.pdf"),
]


def watch(pasta: Path, files: dict) -> None:
    key = str(pasta)
    old = SNAP.get(key)
    SNAP[key] = dict(files)
    if old is None:
        return
    for rel, mt in files.items():
        if old.get(rel) == mt:
            continue
        for pat, ag, fmt in RULES:
            m = re.match(pat, rel)
            if m:
                emit(pasta, ag, fmt(m))
                break


def read_events(pasta: Path, since: int) -> tuple[list, int]:
    f = pasta / "painel_eventos.jsonl"
    if not f.exists():
        return [], 0
    lines = f.read_text(encoding="utf-8", errors="ignore").splitlines()
    evs = []
    for l in lines[since:]:
        try:
            evs.append(json.loads(l))
        except Exception:
            pass
    return evs, len(lines)


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _file(self, p: Path, ctype: str | None = None, download: bool = False):
        if not p.is_file():
            return self.send_error(404)
        body = p.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype or mimetypes.guess_type(str(p))[0] or "application/octet-stream")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if download:
            self.send_header("Content-Disposition", f'attachment; filename="{p.name}"')
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _proj(self, q) -> Path | None:
        try:
            d = Path(unquote(q["dir"])).resolve()
        except Exception:
            return None
        return d if known(d) else None

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        try:
            if u.path in ("/", "/index.html"):
                return self._file(HERE / "index.html", "text/html; charset=utf-8")
            if u.path == "/api/projects":
                return self._json(find_projects())
            if u.path == "/api/state":
                d = self._proj(q)
                if not d:
                    return self._json({"error": "geração desconhecida"}, 400)
                st = build_state(d)
                watch(d, st.pop("files"))
                return self._json(st)
            if u.path == "/api/events":
                d = self._proj(q)
                if not d:
                    return self._json({"error": "geração desconhecida"}, 400)
                evs, n = read_events(d, int(q.get("since", 0) or 0))
                return self._json({"events": evs, "next": n})
            m = re.match(r"^/d/([A-Za-z0-9_-]+)/(.*)$", u.path)
            if m:  # arquivos da geração: /d/<id>/figuras/fig01.png, /d/<id>/prova.pdf
                try:
                    d = Path(unb64(m.group(1))).resolve()
                except Exception:
                    return self.send_error(404)
                if not known(d):
                    return self.send_error(403)
                f = (d / unquote(m.group(2))).resolve()
                if not str(f).startswith(str(d) + os.sep):
                    return self.send_error(403)
                return self._file(f, download=q.get("baixar") == "1")
            self.send_error(404)
        except Exception as e:  # o painel nunca cai por causa de um projeto que sumiu
            try:
                self._json({"error": str(e)}, 500)
            except Exception:
                pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8789)
    a = ap.parse_args()
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), H)
    print(f"matheusmaia questões → http://localhost:{a.port}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
