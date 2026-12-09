"""Dosyalar uygulaması için güvenli dosya işlemleri. Her yol ev klasörüne hapsedilir."""
import os
import pathlib
import shutil
import time

from . import config

MAX_READ = 1_000_000


def resolve(p: str | None) -> pathlib.Path:
    base = config.HOME
    raw = pathlib.Path(p) if p else base
    rp = (raw if raw.is_absolute() else base / raw).resolve()
    if rp != base and base not in rp.parents:
        raise PermissionError("Bu yol ev klasörünün dışında")
    return rp


def rel(p: pathlib.Path) -> str:
    return str(p)


def list_dir(path: str | None, show_hidden: bool = False) -> dict:
    d = resolve(path)
    if not d.is_dir():
        raise NotADirectoryError(str(d))
    items = []
    with os.scandir(d) as it:
        for e in it:
            if e.name.startswith(".") and not show_hidden:
                continue
            try:
                st = e.stat(follow_symlinks=False)
                items.append(
                    {
                        "name": e.name,
                        "dir": e.is_dir(follow_symlinks=False),
                        "size": st.st_size,
                        "mtime": int(st.st_mtime),
                    }
                )
            except OSError:
                continue
    items.sort(key=lambda x: (not x["dir"], x["name"].lower()))
    parent = str(d.parent) if d != config.HOME else None
    return {"path": str(d), "parent": parent, "home": str(config.HOME), "items": items}


def read_text(path: str) -> dict:
    f = resolve(path)
    if not f.is_file():
        raise FileNotFoundError(str(f))
    if f.stat().st_size > MAX_READ:
        raise ValueError("Dosya çok büyük (en fazla 1 MB)")
    data = f.read_bytes()
    if b"\x00" in data:
        raise ValueError("İkili dosya, metin olarak açılamaz")
    return {"path": str(f), "text": data.decode("utf-8", errors="replace")}


def write_text(path: str, text: str) -> dict:
    f = resolve(path)
    if f.exists() and not f.is_file():
        raise IsADirectoryError(str(f))
    tmp = f.with_name(f.name + ".nexo-tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, f)
    return {"path": str(f)}


def mkdir(path: str) -> dict:
    d = resolve(path)
    d.mkdir(parents=True, exist_ok=False)
    return {"path": str(d)}


def rename(src: str, dst: str) -> dict:
    a, b = resolve(src), resolve(dst)
    if b.exists():
        raise FileExistsError(str(b))
    a.rename(b)
    return {"path": str(b)}


def trash(path: str) -> dict:
    """Silmek yerine çöp kutusuna taşır. Ev klasörünün kendisi silinemez."""
    f = resolve(path)
    if f == config.HOME:
        raise PermissionError("Ev klasörü silinemez")
    tdir = config.DATA / "trash"
    tdir.mkdir(parents=True, exist_ok=True)
    dest = tdir / f"{int(time.time())}-{f.name}"
    shutil.move(str(f), str(dest))
    return {"trashed": str(dest)}


def search(query: str, limit: int = 30) -> list[str]:
    q = query.lower().strip()
    out: list[str] = []
    if not q:
        return out
    for root, dirs, files in os.walk(config.HOME):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("node_modules", "__pycache__")]
        for n in dirs + files:
            if q in n.lower():
                out.append(os.path.join(root, n))
                if len(out) >= limit:
                    return out
    return out


IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".gif": "image/gif"}
MAX_IMAGE = 20_000_000


def read_image(path: str) -> tuple[bytes, str]:
    """Yalnızca ev klasöründeki raster görseller (SVG yok: içine betik gömülebilir)."""
    f = resolve(path)
    ctype = IMAGE_TYPES.get(f.suffix.lower())
    if not ctype:
        raise ValueError("Yalnızca png, jpg, webp, gif görselleri açılır")
    if not f.is_file():
        raise FileNotFoundError(str(f))
    if f.stat().st_size > MAX_IMAGE:
        raise ValueError("Görsel çok büyük (en fazla 20 MB)")
    return f.read_bytes(), ctype


def images(limit: int = 80) -> list[dict]:
    out: list[dict] = []
    base_depth = len(config.HOME.parts)
    for root, dirs, files in os.walk(config.HOME):
        if len(pathlib.Path(root).parts) - base_depth >= 3:
            dirs[:] = []
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("node_modules", "__pycache__")]
        for n in files:
            if pathlib.Path(n).suffix.lower() in IMAGE_TYPES and not n.startswith("."):
                p = os.path.join(root, n)
                try:
                    if os.path.getsize(p) <= MAX_IMAGE:
                        out.append({"path": p, "name": n})
                except OSError:
                    continue
                if len(out) >= limit:
                    return out
    return out
