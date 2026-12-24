"""The system writes down its own failures, the moment they happen.

Nobody reports anything. Every run of the SDK goes through `Corrida`, which
notes that it started BEFORE working and how it ended after, so even a run
that is killed leaves a trace. What is stored is what happened (the scene as
it came, the phase, the codes, the measures), never an agent's opinion of it.

When a later run of the same scene no longer has a failure, the change
between both scenes is stored as its cure. Next time that failure shows up,
the message carries what fixed it before.

  crudo/AAAA-MM.jsonl   one line per run, append-only. The source of truth
  abierto/<run>.json    runs under way; if its process is gone, it died
  pendientes/<k>.json   failures not cured yet, per scene and folder
  indice.json           derived from crudo; `rehacer()` builds it again

Private to this computer: outside any repository, folder 0700, files 0600,
nothing is sent anywhere. ISYVG_FALLOS moves it; ISYVG_FALLOS=no turns it off.
"""

from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import os
import re
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .escena import Problema, Rechazo, huella_escena

FASES = ("leer", "resolver", "revisar", "pintar", "medir")
TOPE = 64_000   # bytes of raw scene kept per run


def carpeta() -> Path | None:
    where = os.environ.get("ISYVG_FALLOS", "").strip()
    if where.lower() == "no" or (not where and "PYTEST_CURRENT_TEST" in os.environ):
        return None
    if where:
        return Path(where).expanduser()
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "isyvg/fallos"


def _listo(root: Path):
    for p in (root, root / "crudo", root / "abierto", root / "pendientes"):
        p.mkdir(parents=True, exist_ok=True, mode=0o700)


def _guarda(path: Path, data):
    part = path.with_name(f".{path.name}.{os.getpid()}.part")
    fd = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False)
    os.replace(part, path)


def _lee(path: Path, si_no):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return si_no


@contextlib.contextmanager
def _candado(root):
    fd = os.open(root / ".candado", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def _nacio(pid) -> str | None:
    """Start time of a process, so a reused pid is not mistaken for it."""
    try:
        return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19]
    except (OSError, IndexError):
        return None


def _quien():
    """Who is calling, as the system sees it: names of the parent processes."""
    out, pid = [], os.getppid()
    for _ in range(5):
        try:
            name, rest = Path(f"/proc/{pid}/stat").read_text().split("(", 1)[1].rsplit(")", 1)
        except (OSError, IndexError):
            break
        out.append(name)
        pid = int(rest.split()[1])
        if pid <= 1:
            break
    return {"agente": os.environ.get("ISYVG_AGENTE", "")[:60] or None, "padres": out}


def _ahora():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


# ------------------------------------------------------------- differences
def _corto(v):
    s = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
    return s if len(s) <= 60 else f"{s[:40]}… ({len(s)} letras)"


def _nombradas(raw):
    out = {}
    for n, c in enumerate(raw.get("cosas") or [] if isinstance(raw, dict) else []):
        if isinstance(c, dict):
            k = str(c.get("id") or c.get("pieza"))
            out[k if k not in out else f"{k}_{n + 1}"] = (n, c)
    return out


def cambios(antes, luego):
    """What changed between two versions of a scene: [thing, field, before, after]."""
    if not isinstance(antes, dict) or not isinstance(luego, dict):
        return []
    out = [["escena", k, _corto(antes.get(k)), _corto(luego.get(k))] for k in sorted({*antes, *luego} - {"cosas"}) if antes.get(k) != luego.get(k)]
    a, b = _nombradas(antes), _nombradas(luego)
    # A thing whose piece name was wrong changes name when fixed: match by position.
    lost, new = [k for k in a if k not in b], [k for k in b if k not in a]
    pairs = {k: k for k in a if k in b}
    for k in lost:
        same = next((q for q in new if q not in pairs.values() and b[q][0] == a[k][0]), None)
        if same:
            pairs[k] = same
    for k, q in pairs.items():
        x, y = a[k][1], b[q][1]
        out += [[k, f, _corto(x.get(f)), _corto(y.get(f))] for f in sorted({*x, *y}) if x.get(f) != y.get(f)]
        if a[k][0] != b[q][0]:
            out.append([k, "orden", str(a[k][0] + 1), str(b[q][0] + 1)])
    out += [[k, "quitada", _corto(a[k][1].get("pieza")), "null"] for k in lost if k not in pairs]
    out += [[k, "agregada", "null", _corto(b[k][1].get("pieza"))] for k in new if k not in pairs.values()]
    return out


def _parecidas(a, b):
    x, y = set(_nombradas(a)), set(_nombradas(b))
    return not x or not y or len(x & y) * 2 >= min(len(x), len(y))


def _receta(fallo, cambio, antes):
    """The part of a change that touched the failure, in words someone can reuse."""
    m = re.match(r"cosas\[(\d+)\](?:\.(\w+))?", fallo["donde"])
    names = {n: k for k, (n, _) in _nombradas(antes).items()}
    mine = [c for c in cambio if c[0] == names.get(int(m[1]))] if m else [c for c in cambio if c[0] == "escena" and c[1] == fallo["donde"].split(".")[0]]
    if m and m[2]:
        mine = [c for c in mine if c[1] in (m[2], "quitada", "pieza")] or mine
    # A place is about two things, so any change may be the one that helped.
    picked = mine or cambio
    say = {"quitada": lambda c: "quitarla", "agregada": lambda c: f"agregar {c[3]}", "orden": lambda c: "cambiar el orden"}
    return "; ".join(say.get(c[1], lambda c: f"quitar {c[1]}" if c[3] == "null" else f"{c[1]} → {c[3]}")(c) for c in picked[:3]), bool(mine)


# ------------------------------------------------------------------- a run
class Corrida:
    """One run. Use as a context manager; `fase` marks progress, `fallos` adds."""

    def __init__(self, que, raw, nombre=None):
        self.que, self.raw = que, raw
        name = nombre or (raw.get("escena") if isinstance(raw, dict) else None)
        self.nombre = name if isinstance(name, str) else None
        self.id = f"{datetime.now():%m%d%H%M%S}-{uuid.uuid4().hex[:8]}"
        self.clave = self.nombre  # what ties a run to the next try of the same scene
        self.vista: list[dict] = []
        self.extra: dict = {}
        self.ms: dict = {}
        self.paso = "leer"
        self.root = None

    def fase(self, name):
        now = time.perf_counter()
        self.ms[self.paso] = round((now - self._t) * 1000)
        self._t, self.paso = now, name

    def fallos(self, problemas, fase=None):
        self.vista += [p.dict() | {"fase": fase or self.paso} for p in problemas]

    def _cruda(self):
        s = json.dumps(self.raw, ensure_ascii=False, default=str)
        return json.loads(s) if len(s) <= TOPE else {"recortada": s[:TOPE]}

    def __enter__(self):
        self._t = time.perf_counter()
        try:
            self.root = carpeta()
            if self.root:
                _listo(self.root)
                _barrer(self.root)
                _guarda(self.root / "abierto" / f"{self.id}.json", {
                    "run": self.id, "t": _ahora(), "que": self.que, "escena": self.nombre, "pid": os.getpid(),
                    "nacio": _nacio(os.getpid()), "quien": _quien(), "lugar": _lugar(), "cruda": self._cruda()})
        except OSError as e:
            self._mudo(e)
        return self

    def _mudo(self, e):
        # A recorder that breaks the work it watches would be worse than none.
        self.root = None
        print(f"isyvg: no pude anotar esta corrida ({e})", file=sys.stderr)

    def __exit__(self, kind, e, _tb):
        self.ms[self.paso] = round((time.perf_counter() - self._t) * 1000)
        fin = "avisos" if self.vista else "bien"
        if isinstance(e, Rechazo):
            fin = "rechazada"
            self.fallos(e.problemas)
        elif isinstance(e, (KeyboardInterrupt, GeneratorExit, SystemExit)):
            fin = "interrumpida"
        elif e is not None:
            fin = "revento"
            code = getattr(e, "codigo", None) or kind.__name__
            tb, last = _tb, ""
            while tb:
                last, tb = f"{Path(tb.tb_frame.f_code.co_filename).name}:{tb.tb_frame.f_code.co_name}", tb.tb_next
            self.fallos([Problema(code, last, str(e)[:1500], f"{code}:{self.paso}" + ("" if hasattr(e, "codigo") else f":{last}"))])
        if self.root:
            try:
                self._cierra(fin)
            except (OSError, ValueError, TypeError, KeyError) as bad:
                self._mudo(bad)
        if isinstance(e, Rechazo):
            e.args = ("\n".join(f"{p.codigo} {p.donde}: {p.dice}" for p in e.problemas),)
        return False

    def _cierra(self, fin):
        rec = {"v": 1, "run": self.id, "t": _ahora(), "que": self.que, "escena": self.nombre, "sha": huella_escena(self.raw) if isinstance(self.raw, dict) else None,
               "fin": fin, "fase": self.paso, "ms": self.ms, "quien": _quien(), "fallos": self.vista, "curas": [], **self.extra}
        with _candado(self.root):
            idx = _lee(self.root / "indice.json", {})
            pend_at = self.root / "pendientes" / f"{hashlib.sha256(f'{_lugar()}|{self.clave}'.encode()).hexdigest()[:20]}.json"
            pend = _lee(pend_at, {}) if self.clave else {}
            now = {f["huella"] for f in self.vista}
            # Only a run that got past that phase can say the failure is gone.
            passed = FASES.index(self.paso) if fin in ("rechazada", "revento", "interrumpida") else FASES.index(self.paso) + 1
            for h, old in list(pend.items()):
                if h in now:
                    old["intentos"] += 1
                elif FASES.index(old["fallo"]["fase"]) < passed and _parecidas(old["cruda"], self.raw):
                    diff = cambios(old["cruda"], self.raw)
                    receta, directa = _receta(old["fallo"], diff, old["cruda"])
                    rec["curas"].append({"huella": h, "desde": old["run"], "intentos": old["intentos"], "cambio": diff, "receta": receta, "directa": directa})
                    del pend[h]
            for f in self.vista:
                # Always against the last scene that failed: the smallest change is the cure.
                n = pend.get(f["huella"], {}).get("intentos", 1)
                if self.clave:
                    pend[f["huella"]] = {"run": self.id, "t": rec["t"], "intentos": n, "fallo": f, "cruda": self._cruda()}
            if self.vista or rec["curas"]:
                rec["cruda"] = self._cruda()
            _suma(idx, rec)
            _anota(self.root, rec)
            _guarda(self.root / "indice.json", idx)
            if pend:
                _guarda(pend_at, pend)
            else:
                pend_at.unlink(missing_ok=True)
        (self.root / "abierto" / f"{self.id}.json").unlink(missing_ok=True)


def _lugar():
    try:
        return hashlib.sha256(os.getcwd().encode()).hexdigest()[:12]
    except OSError:
        return "?"


def _anota(root, rec):
    line = (json.dumps(rec, ensure_ascii=False) + "\n").encode()
    fd = os.open(root / "crudo" / f"{rec['t'][:7]}.jsonl", os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.write(fd, line)
        os.fsync(fd)
    finally:
        os.close(fd)


def _suma(idx, rec):
    tot = idx.setdefault("_total", {"corridas": 0, "limpias": 0})
    tot["corridas"] += 1
    tot["limpias"] += rec["fin"] == "bien"
    for f in rec["fallos"]:
        e = idx.setdefault(f["huella"], {"codigo": f["codigo"], "fase": f["fase"], "veces": 0, "primera": rec["t"], "ejemplo": rec["run"], "curas": {}})
        e["veces"] += 1
        e["ultima"] = rec["t"]
    for c in rec["curas"]:
        if c["huella"] in idx and c["directa"] and (say := _sirve(c["receta"])):
            curas = idx[c["huella"]]["curas"]
            curas[say] = curas.get(say, 0) + 1


def _sirve(receta):
    """The part of a recipe that works in another scene. The log keeps it whole.

    A title or a drawing only fits where it was written, and a thing's name or
    a spot on the table says which field to change but not what to put.
    """
    out = []
    for step in receta.split("; "):
        campo, flecha, _ = step.partition(" → ")
        if flecha and campo in ("escena", "dibujo", "id"):
            continue
        out.append(f"cambiar {campo}" if flecha and campo in ("sobre", "dentro", "junto_a", "en_cm", "foco") else step)
    return "; ".join(out)


def _barrer(root):
    """Runs that started and never ended, and whose process is gone: they died."""
    for p in (root / "abierto").glob("*.json"):
        o = _lee(p, None)
        if not o or _nacio(o["pid"]) == o["nacio"]:
            continue
        with _candado(root):
            if not p.exists():
                continue
            rec = {"v": 1, "run": o["run"], "t": _ahora(), "empezo": o["t"], "que": o["que"], "escena": o["escena"], "sha": None, "fin": "murio", "fase": "leer",
                   "ms": {}, "quien": o["quien"], "curas": [], "cruda": o["cruda"],
                   "fallos": [{"codigo": "MURIO", "donde": "", "dice": "La corrida empezó y su proceso desapareció sin terminar", "huella": f"MURIO:{o['que']}", "fase": "leer"}]}
            idx = _lee(root / "indice.json", {})
            _suma(idx, rec)
            _anota(root, rec)
            _guarda(root / "indice.json", idx)
            p.unlink(missing_ok=True)


# ----------------------------------------------------------------- reading
def crudo(root=None):
    root = root or carpeta()
    for p in sorted((root / "crudo").glob("*.jsonl")) if root else ():
        with p.open(encoding="utf-8") as fh:
            for line in fh:
                with contextlib.suppress(ValueError):
                    yield json.loads(line)


def indice(root=None):
    root = root or carpeta()
    return _lee(root / "indice.json", {}) if root else {}


def rehacer(root=None):
    root = root or carpeta()
    with _candado(root):
        idx = {}
        for rec in crudo(root):
            _suma(idx, rec)
        _guarda(root / "indice.json", idx)
    return idx


def recuerdo(huella, idx=None):
    """What fixed this before, or an empty string."""
    e = (indice() if idx is None else idx).get(huella)
    if not e or not e["curas"]:
        return ""
    receta, n = max(e["curas"].items(), key=lambda kv: kv[1])
    return f"Ya pasó {e['veces']} veces; antes se arregló con: {receta}" + (f" ({n} veces)" if n > 1 else "")
