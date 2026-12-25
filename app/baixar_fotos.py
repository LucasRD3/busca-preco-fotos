import argparse
import csv
import ctypes
import html
import io
import json
import math
import os
import re
import struct
import threading
import time
import unicodedata
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests
from PIL import Image, ImageOps

DEFAULT_DEST_DIR = Path(__file__).resolve().parent.parent
DEFAULT_QRP_PATH = DEFAULT_DEST_DIR / "VALOR.QRP"

FOTO_MAX_LADO = 800
FOTO_QUALIDADE = 82

SUPERBOM_BASE = "https://www.redesuperbom.com.br"
ATACADAO_SEARCH = "https://www.atacadao.com.br/api/catalog_system/pub/products/search"
CARREFOUR_FOOD_SEARCH = "https://carrefourbrfood.vtexcommercestable.com.br/api/catalog_system/pub/products/search"
CARREFOUR_BR_SEARCH = "https://carrefourbr.vtexcommercestable.com.br/api/catalog_system/pub/products/search"
PREZUNIC_SEARCH = "https://www.prezunic.com.br/api/catalog_system/pub/products/search"
FLUMINENSE_BASE = "https://www.supermercadosfluminense.com.br"
FLUMINENSE_GQL = "https://www.supermercadosfluminense.com.br/api/new-web/graphql"
VIPCOMMERCE_API = "https://services.vipcommerce.com.br/api-admin/v1"
VIPCOMMERCE_LOJA_KEY = "df072f85df9bf7dd71b6811c34bdbaa4f219d98775b56cff9dfa5f8ca1bf8469"
SUPERPRIX_DOMAIN = "superprix.com.br"
SUPERPRIX_DEFAULT_BUCKET = "https://produto-assets-vipcommerce-com-br.br-se1.magaluobjects.com"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

RE_KIT_NAME = re.compile(r"\b(kit|combo|fardo|pack|atacado|c/\s*\d+\s*un|\d+\s*unidades|caixa\s+com\s+\d+)\b", re.I)

ABREV = {
    "refrig": "refrigerante", "refri": "refrigerante",
    "marg": "margarina", "manteig": "manteiga", "mant": "manteiga",
    "mortad": "mortadela", "mort": "mortadela", "ling": "linguica", "sals": "salsicha",
    "pres": "presunto", "apres": "apresuntado", "hamb": "hamburguer",
    "req": "requeijao", "requeij": "requeijao", "queij": "queijo", "muss": "mussarela",
    "beb": "bebida", "lac": "lactea", "lact": "lactea", "iog": "iogurte", "achoc": "achocolatado",
    "trad": "tradicional", "orig": "original", "nat": "natural",
    "choc": "chocolate", "choco": "chocolate", "baun": "baunilha", "mor": "morango",
    "lar": "laranja", "lim": "limao", "caram": "caramelo", "carame": "caramelo",
    "bisc": "biscoito", "biscoit": "biscoito", "bol": "bolacha", "mac": "macarrao", "esp": "espaguete",
    "rech": "recheado", "capucc": "cappuccino", "capuc": "cappuccino",
    "salg": "salgadinho", "mist": "mistura", "sorv": "sorvete", "sand": "sandalia",
    "tint": "tintura", "lamp": "lampada", "sanit": "sanitario", "perf": "perfumado",
    "trat": "tratamento", "masc": "masculino", "fem": "feminino", "inf": "infantil",
    "inst": "instantaneo", "caps": "capsula", "desc": "descartavel", "alim": "alimento",
    "resf": "resfriado", "cong": "congelado", "prot": "protetor", "int": "integral",
    "frut": "frutas", "hidrat": "hidratante", "glut": "gluten", "ad": "adulto",
    "fgo": "frango", "brinq": "brinquedo", "sard": "sardinha", "extraf": "extraforte",
    "esponj": "esponja", "esc": "escova", "dent": "dental", "ref": "refresco",
    "sab": "sabao", "sabo": "sabonete", "sabon": "sabonete", "det": "detergente", "amac": "amaciante",
    "shamp": "shampoo", "sh": "shampoo", "cond": "condicionador", "desod": "desodorante",
    "aero": "aerossol", "roll": "rollon", "hid": "hidratante", "enx": "enxaguante",
    "desinf": "desinfetante", "alv": "alvejante", "limp": "limpador", "mult": "multiuso",
    "cerv": "cerveja", "agu": "agua", "suc": "suco", "vinh": "vinho", "alc": "alcool",
    "acuc": "acucar", "far": "farinha", "ferm": "fermento", "molh": "molho", "temp": "tempero",
    "azeit": "azeite", "ext": "extra", "virg": "virgem",
    "crem": "cremoso", "cr": "creme", "pent": "pentear", "liq": "liquido", "conc": "concentrado",
    "integr": "integral", "desnat": "desnatado", "semi": "semi",
    "calab": "calabresa", "frang": "frango", "bov": "bovino", "suin": "suino",
    "pap": "papel", "hig": "higienico", "abs": "absorvente", "frald": "fralda",
    "lt": "lata", "gf": "garrafa", "gfa": "garrafa", "vd": "vidro", "pct": "pacote",
    "cx": "caixa", "fd": "fardo", "bdj": "bandeja", "bj": "bandeja", "pt": "pote", "sc": "saco",
    "sch": "sache", "fr": "frasco", "un": "unidade", "und": "unidade", "unid": "unidade", "tp": "tetra",
    "p": "para", "c": "com", "s": "sem", "nutr": "nutricao", "crist": "cristalizada",
    "c/": "com", "s/": "sem", "pet": "pet", "ln": "longneck",
}

STOP = {
    "de", "da", "do", "das", "dos", "e", "em", "com", "sem", "para", "a", "o", "as", "os",
    "na", "no", "cada", "uht", "tipo", "sabor", "unidade", "un", "kg", "pct", "pacote",
    "caixa", "pote", "frasco", "garrafa", "lata", "pet", "vidro", "sache", "bandeja", "saco",
}

RE_TRACKING = re.compile(r'data-tracking="([^"]+)"', re.I)
RE_IMG_IN_CARD = re.compile(
    r'class="item-produto__img-main[^"]*"[^>]*?(?:data-src|src)="https://www\.redesuperbom\.com\.br/media/produtos/[^/]+/([^"\']+)"',
    re.I,
)
RE_TOTAL_PRODS = re.compile(r'(\d[\d.]*)\s*(?:produtos?|itens?)\s+encontrad', re.I)
RE_MAX_PAGE = re.compile(r'[?&]page=(\d+)', re.I)

_tls = threading.local()
_print_lock = threading.Lock()


def log(msg: str):
    with _print_lock:
        print(msg, flush=True)


def disable_windows_quick_edit():
    if os.name != "nt":
        return
    try:
        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-10)
        mode = ctypes.c_uint32()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            kernel32.SetConsoleMode(handle, (mode.value & ~0x0040) | 0x0080)
    except Exception:
        pass


def get_session(pool_size: int = 48):
    s = getattr(_tls, "session", None)
    if s is None:
        s = requests.Session()
        s.headers.update({
            "User-Agent": UA,
            "Accept": "application/json, text/html, */*;q=0.8",
            "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
        })
        adapter = requests.adapters.HTTPAdapter(pool_connections=pool_size, pool_maxsize=pool_size)
        s.mount("https://", adapter)
        s.mount("http://", adapter)
        _tls.session = s
    return s


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def parse_price_br(s: str):
    try:
        v = float(s.replace(".", "").replace(",", ".").strip())
        return v if v > 0 else None
    except Exception:
        return None


def extract_measures(text: str):
    t = strip_accents(text.lower()).replace(",", ".")
    t = re.sub(r"(?<!\d)\.|\.(?!\d)", " ", t)
    t = re.sub(r"(\d+)-(\d+)(l|kg|g|ml)\b", r"\1.\2\3", t)
    measures = set()
    for val, unit in re.findall(r"\b(\d+(?:\.\d+)?)\s*(kg|g|gr|mg|ml|l|lt|lts|litros?)\b", t):
        try:
            v = float(val)
        except ValueError:
            continue
        if unit == "kg":
            measures.add(("g", round(v * 1000)))
        elif unit in ("g", "gr"):
            measures.add(("g", round(v)))
        elif unit == "mg":
            measures.add(("mg", round(v)))
        elif unit in ("l", "lt", "lts", "litro", "litros"):
            measures.add(("ml", round(v * 1000)))
        elif unit == "ml":
            measures.add(("ml", round(v)))
    return measures


def tokenize(text: str):
    t = strip_accents(text.lower())
    t = re.sub(r"\bc/", " com ", t)
    t = re.sub(r"\bs/", " sem ", t)
    t = re.sub(r"\bp/", " para ", t)
    t = re.sub(r"\bcd\b", " creme dental ", t)
    t = re.sub(r"roll[\s\-]*on", " rollon ", t)
    t = re.sub(r"(\d+)-(\d+)(l|kg|g|ml)\b", r"\1.\2\3", t)
    t = re.sub(r"(\d+),(\d+)", r"\1.\2", t)
    t = re.sub(r"(?<!\d)\.|\.(?!\d)", " ", t)
    t = re.sub(r"([a-z]{3,})(\d+)", r"\1 \2", t)
    t = re.sub(r"[^a-z0-9.]+", " ", t)
    tokens = []
    for w in t.split():
        w = w.strip(".")
        if not w:
            continue
        m = re.fullmatch(r"(\d+(?:\.\d+)?)(kg|g|gr|ml|l|lt|lts)", w)
        if m:
            v, u = float(m.group(1)), m.group(2)
            if u == "kg":
                w = f"{round(v * 1000)}g"
            elif u in ("g", "gr"):
                w = f"{round(v)}g"
            elif u in ("l", "lt", "lts"):
                w = f"{round(v * 1000)}ml"
            elif u == "ml":
                w = f"{round(v)}ml"
            tokens.append(w)
            continue
        w = ABREV.get(w, w)
        if w in STOP or len(w) == 1:
            continue
        tokens.append(w)
    return tokens


def parse_qrp_items(qrp_path: Path, min_digits: int = 8):
    data = qrp_path.read_bytes()
    emf_starts = []
    pos = 0
    while True:
        idx = data.find(b" EMF", pos)
        if idx == -1:
            break
        start = idx - 40
        if start >= 0 and struct.unpack_from("<I", data, start)[0] == 1:
            nbytes = struct.unpack_from("<I", data, start + 48)[0]
            emf_starts.append((start, nbytes))
        pos = idx + 4

    items = []
    seen = set()
    for st, nb in emf_starts:
        buf = data[st : st + nb]
        by_y = defaultdict(dict)
        off = 0
        n = len(buf)
        while off + 8 <= n:
            rtype, rsize = struct.unpack_from("<II", buf, off)
            if rsize < 8 or off + rsize > n:
                break
            if rtype == 84 and rsize >= 76:
                x, y, nchars, off_str = struct.unpack_from("<iiII", buf, off + 36)
                if 0 < nchars < 1000 and off_str >= 56 and off_str + nchars * 2 <= rsize:
                    s = buf[off + off_str : off + off_str + nchars * 2].decode("utf-16le", errors="replace").strip()
                    if s:
                        by_y[y][x] = s
            elif rtype == 14:
                break
            off += rsize

        x_cod, x_ean, x_desc, x_un, x_venda = 89, 95, 191, 466, 542
        for y in sorted(by_y.keys()):
            cols = by_y[y]
            for cx, val in cols.items():
                if val == "Cód.Barras":
                    x_ean = cx
                elif val == "Código":
                    x_cod = cx
                elif val == "Descrição":
                    x_desc = cx
                elif val == "Un.":
                    x_un = cx
                elif val == "Venda":
                    x_venda = cx

        for y in sorted(by_y.keys()):
            cols = by_y[y]
            cod = cols.get(x_cod, "")
            if not cod or not cod.isdigit():
                continue
            ean = re.sub(r"\D+", "", cols.get(x_ean, ""))
            if len(ean) < min_digits or ean in seen:
                continue
            desc = cols.get(x_desc, "").strip()
            if not desc:
                continue
            seen.add(ean)
            items.append({
                "ean": ean,
                "desc": desc,
                "un": cols.get(x_un, "").strip(),
                "preco": parse_price_br(cols.get(x_venda, "")),
                "tokens": set(tokenize(desc)),
                "measures": extract_measures(desc),
            })

    return items


def fetch_tabela_items(tabela_url: str, chave: str, min_digits: int = 8):
    """Produtos da tabela publicada no Gestor (GET /api/tabela). Linha: [codigo, ean, descricao, unidade, centavos, promocao]."""
    url = tabela_url.strip().rstrip("/") + "/api/tabela"
    erro = ""
    for attempt in range(4):
        if attempt:
            time.sleep(3.0 * attempt)
        try:
            r = requests.get(url, headers={"x-chave": chave.strip()}, timeout=(10, 60))
        except requests.RequestException as e:
            erro = type(e).__name__
            continue
        if r.status_code == 200:
            break
        erro = f"HTTP {r.status_code}"
        if r.status_code in (401, 403):
            raise RuntimeError(f"a API recusou a chave ({erro}): confira a CHAVE_TERMINAL")
    else:
        raise RuntimeError(f"nao foi possivel baixar a tabela ({erro})")

    items = []
    seen = set()
    for linha in r.json().get("itens") or []:
        ean, desc = linha[1], linha[2].strip()
        if not re.fullmatch(r"[0-9]+", ean) or len(ean) < min_digits or ean in seen or not desc:
            continue
        seen.add(ean)
        items.append({
            "ean": ean,
            "desc": desc,
            "un": linha[3].strip(),
            "preco": linha[4] / 100 if linha[4] > 0 else None,
            "tokens": set(tokenize(desc)),
            "measures": extract_measures(desc),
        })
    return items


# =====================================================================
# MOTOR DE DOWNLOAD STREAMING (BAIXA ENQUANTO AS APIS AINDA CONSULTAM!)
# =====================================================================
def to_webp(data: bytes) -> bytes:
    """Converte para WebP, com no maximo FOTO_MAX_LADO px no maior lado e mantendo a transparencia se houver."""
    with Image.open(io.BytesIO(data)) as im:
        im = ImageOps.exif_transpose(im)
        im = im.convert("RGBA" if im.has_transparency_data else "RGB")
        im.thumbnail((FOTO_MAX_LADO, FOTO_MAX_LADO), Image.Resampling.LANCZOS)  # so diminui, nunca aumenta
        out = io.BytesIO()
        im.save(out, "WEBP", quality=FOTO_QUALIDADE)
    return out.getvalue()


def is_valid_image(data: bytes) -> bool:
    if len(data) < 500:
        return False
    return (
        data.startswith(b"\x89PNG")
        or data.startswith(b"\xff\xd8")
        or (len(data) > 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP")
    )


def download_one(rec: dict, target_dir: Path, label: str):
    ean = rec["ean"]
    sess = get_session(64)
    for url in rec["urls"]:
        for attempt in range(3):
            try:
                r = sess.get(url, timeout=(6, 15))
                if r.status_code == 200 and is_valid_image(r.content):
                    try:
                        webp = to_webp(r.content)
                    except Exception:
                        break  # imagem estragada: tenta a proxima URL
                    out_name = f"{ean}.webp"
                    # Grava a parte e troca: interromper no meio nao deixa foto pela metade (que seria pulada depois).
                    tmp = target_dir / f"{ean}.tmp"
                    tmp.write_bytes(webp)
                    os.replace(tmp, target_dir / out_name)
                    return label, "ok", rec, out_name, url
                if r.status_code == 404:
                    break
                if r.status_code == 429:
                    time.sleep(1.0 * (attempt + 1))
                    continue
                if r.status_code >= 500:
                    time.sleep(0.6 * (attempt + 1))
                    continue
                break
            except Exception:
                time.sleep(0.5 * (attempt + 1))
    return label, "erro_download", rec, "", rec["urls"][0] if rec["urls"] else ""


class Andamento:
    """Da noticias da busca para a API (POST /api/foto) a cada poucos segundos; o Gestor mostra. Falha aqui nunca atrapalha."""

    INTERVALO = 3.0

    def __init__(self, api_url: str, chave: str):
        self.url = api_url.strip().rstrip("/") + "/api/foto"
        self.headers = {"x-chave": chave.strip()}
        self.dados = {"estado": "consultando", "total": 0, "semFoto": 0, "achadas": 0, "baixadas": 0}
        self.lock = threading.Lock()
        self.fim = threading.Event()
        self.thread = threading.Thread(target=self._loop, daemon=True)

    def iniciar(self, total: int, sem_foto: int):
        self.dados.update(total=total, semFoto=sem_foto)
        self.thread.start()

    def achou(self, quantas: int):
        with self.lock:
            self.dados["achadas"] += quantas
            self.dados["estado"] = "baixando"

    def baixou(self):
        with self.lock:
            self.dados["baixadas"] += 1

    def _enviar(self):
        with self.lock:
            corpo = dict(self.dados)
        try:
            requests.post(self.url, json=corpo, headers=self.headers, timeout=(5, 10))
        except requests.RequestException:
            pass
        return corpo

    def _loop(self):
        ultimo = None
        while True:
            if self.dados != ultimo:
                ultimo = self._enviar()
            if self.fim.wait(self.INTERVALO):
                return

    def terminar(self):
        """Baixou tudo; quem avisa "pronta" e o workflow, depois de publicar as fotos."""
        self.fim.set()
        self.thread.join()
        with self.lock:
            self.dados["estado"] = "publicando"
        self._enviar()


class StreamingDownloader:
    """Enfileira downloads em tempo real enquanto as redes ainda estao consultando."""

    def __init__(self, dest_dir: Path, conferir_dir: Path, max_workers: int = 40, andamento: Andamento = None):
        self.dest_dir = dest_dir
        self.conferir_dir = conferir_dir
        self.andamento = andamento
        self.dest_dir.mkdir(parents=True, exist_ok=True)
        self.pool = ThreadPoolExecutor(max_workers=max_workers)
        self.lock = threading.Lock()
        self.futures = []
        self.submitted = 0
        self.conferir_created = False

    def submit_batch(self, records: list, label: str = "ALTA"):
        if not records:
            return
        target_dir = self.dest_dir if label == "ALTA" else self.conferir_dir
        contar = self.andamento is not None and label == "ALTA"
        if contar:
            self.andamento.achou(len(records))
        with self.lock:
            if label != "ALTA" and not self.conferir_created:
                self.conferir_dir.mkdir(parents=True, exist_ok=True)
                self.conferir_created = True
            for rec in records:
                fut = self.pool.submit(download_one, rec, target_dir, label)
                if contar:
                    fut.add_done_callback(self._contar_baixada)
                self.futures.append(fut)
                self.submitted += 1

    def _contar_baixada(self, fut):
        if fut.result()[1] == "ok":
            self.andamento.baixou()

    def finish(self):
        t0 = time.time()
        total = len(self.futures)
        results = []
        done = ok_a = err_a = ok_c = err_c = 0
        for fut in as_completed(self.futures):
            label, st, rec, fname, url = fut.result()
            results.append((label, st, rec, fname, url))
            done += 1
            if label == "ALTA":
                if st == "ok":
                    ok_a += 1
                else:
                    err_a += 1
            else:
                if st == "ok":
                    ok_c += 1
                else:
                    err_c += 1
            if done % 1000 == 0 or done == total:
                dt = time.time() - t0
                log(f"  [CDN] Downloads concluindo: {done}/{total} (ALTA ok={ok_a} err={err_a} | CONFERIR ok={ok_c}) | {dt:.1f}s")
        self.pool.shutdown(wait=True)
        return results, ok_a, err_a, ok_c, err_c


# =====================================================================
# BUSCADOR VTEX EM LOTE POR EAN EXATO (ATACADAO / CARREFOUR / PREZUNIC)
# =====================================================================
def fetch_vtex_batch(
    search_url: str,
    fonte_name: str,
    batch_eans: list,
    target_set: set,
    qrp_desc_by_ean: dict,
    avoid_kits: bool = False,
    max_pages: int = 2,
):
    fq = "&".join(f"fq=alternateIds_Ean:{e}" for e in batch_eans)
    found = {}
    sess = get_session(32)

    for page_idx in range(max_pages):
        offset = page_idx * 50
        url = f"{search_url}?{fq}&_from={offset}&_to={offset + 49}"
        prods = None
        for attempt in range(5):
            try:
                r = sess.get(url, timeout=(6, 15))
                if r.status_code in (200, 206):
                    prods = r.json()
                    break
                if r.status_code == 429:
                    time.sleep(0.8 * (attempt + 1))
                    continue
                if r.status_code >= 500:
                    time.sleep(0.5 * (attempt + 1))
                    continue
                break
            except Exception:
                time.sleep(0.5 * (attempt + 1))
        if not prods or not isinstance(prods, list):
            break

        for p in prods:
            pname = (p.get("productName") or "").strip()
            brand = (p.get("brand") or "").strip()
            for it in p.get("items") or []:
                ean = str(it.get("ean") or "").strip()
                if ean not in target_set:
                    continue
                imgs = it.get("images") or []
                img_url = ""
                for im in imgs:
                    u = (im.get("imageUrl") or "").strip()
                    if u:
                        img_url = u
                        break
                if not img_url:
                    continue

                full_name = (it.get("nameComplete") or pname).strip()
                is_kit = False
                if avoid_kits:
                    qrp_desc = qrp_desc_by_ean.get(ean, "")
                    if RE_KIT_NAME.search(full_name) and not RE_KIT_NAME.search(qrp_desc):
                        is_kit = True

                prev = found.get(ean)
                if prev is not None:
                    prev_is_kit, _ = prev
                    if not prev_is_kit or is_kit:
                        continue

                price = None
                try:
                    sellers = it.get("sellers") or []
                    if sellers:
                        pv = sellers[0].get("commertialOffer", {}).get("Price")
                        if pv and float(pv) > 0:
                            price = float(pv)
                except Exception:
                    pass

                found[ean] = (
                    is_kit,
                    {
                        "ean": ean,
                        "nome_site": full_name,
                        "marca_site": brand,
                        "preco_site": price,
                        "urls": [img_url],
                        "fonte": fonte_name,
                        "score": 0.95 if is_kit else 1.0,
                    },
                )
        if len(prods) < 50:
            break

    return {ean: info for ean, (_, info) in found.items()}


def search_vtex_source(
    source_title: str,
    fonte_name: str,
    search_url: str,
    qrp_items: list,
    batch_size: int = 45,
    workers: int = 14,
    avoid_kits: bool = False,
    max_pages: int = 2,
    stream_dl: StreamingDownloader = None,
):
    if not qrp_items:
        return {}, set()
    t0 = time.time()
    eans = [x["ean"] for x in qrp_items]
    by_ean_qrp = {x["ean"]: x for x in qrp_items}
    qrp_desc_by_ean = {x["ean"]: x["desc"] for x in qrp_items}
    target_set = set(eans)
    batches = [eans[i : i + batch_size] for i in range(0, len(eans), batch_size)]

    all_records = {}
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [
            ex.submit(
                fetch_vtex_batch,
                search_url,
                fonte_name,
                b,
                target_set,
                qrp_desc_by_ean,
                avoid_kits,
                max_pages,
            )
            for b in batches
        ]
        for fut in as_completed(futs):
            res = fut.result()
            new_recs = []
            for ean, info in res.items():
                if ean in all_records:
                    continue
                qi = by_ean_qrp[ean]
                rec = {
                    "ean": ean,
                    "desc_qrp": qi["desc"],
                    "preco_qrp": qi["preco"],
                    "nome_site": info["nome_site"],
                    "marca_site": info["marca_site"],
                    "preco_site": info["preco_site"],
                    "score": info["score"],
                    "fonte": fonte_name,
                    "urls": info["urls"],
                }
                all_records[ean] = rec
                new_recs.append(rec)
            if stream_dl and new_recs:
                stream_dl.submit_batch(new_recs, "ALTA")

    log(f"  [OK] {source_title:18s}: {len(all_records):4d} EANs exatos em {time.time() - t0:4.1f}s ({len(batches)} lotes)")
    return all_records, set(all_records.keys())


# =====================================================================
# SUPERPRIX (VIPCOMMERCE - CATALOGO COMPLETO COM EAN EXATO)
# =====================================================================
def superprix_auth_and_config():
    sess = get_session(16)
    r_dom = sess.get(f"{VIPCOMMERCE_API}/organizacoes/filiais/dominio/{SUPERPRIX_DOMAIN}", timeout=(6, 12))
    r_dom.raise_for_status()
    dom_data = r_dom.json()["data"]
    vip_filial_id = dom_data["id"]
    org_id = dom_data["organizacao"]["id"]
    domain_key = dom_data["organizacao"]["enderecoServidor"]

    base_hdrs = {
        "OrganizationId": str(org_id),
        "DomainKey": domain_key,
        "Content-Type": "application/json",
        "User-Agent": UA,
    }
    tok = None
    for attempt in range(3):
        r_auth = sess.post(
            f"{VIPCOMMERCE_API}/org/{org_id}/auth/loja/login",
            headers=base_hdrs,
            json={"domain": domain_key, "username": "loja", "key": VIPCOMMERCE_LOJA_KEY},
            timeout=(6, 12),
        )
        if r_auth.status_code == 200 and r_auth.text.strip():
            tok = r_auth.json().get("data")
            if tok:
                break
        time.sleep(1.0 * (attempt + 1))
    if not tok:
        raise RuntimeError("Falha ao autenticar Superprix")

    hdrs = {**base_hdrs, "Authorization": f"Bearer {tok}"}
    bucket_url = SUPERPRIX_DEFAULT_BUCKET
    cd_id = 1
    try:
        r_omni = sess.get(f"{VIPCOMMERCE_API}/org/{org_id}/loja/omnichannel/{vip_filial_id}", headers=hdrs, timeout=(6, 12))
        if r_omni.status_code == 200:
            odata = r_omni.json().get("data") or {}
            fil = odata.get("filial") or {}
            if fil.get("centro_distribuicao_padrao_id"):
                cd_id = int(fil["centro_distribuicao_padrao_id"])
            for b in odata.get("localizacaoArquivos") or []:
                if str(b.get("model", "")).lower() in ("produto", "produtos") and b.get("localizacao"):
                    bucket_url = b["localizacao"].rstrip("/")
                    break
    except Exception:
        pass
    return org_id, 1, cd_id, bucket_url, hdrs


def fetch_superprix_dept_page(org_id: int, filial_id: int, cd_id: int, dept_id: int, page: int, hdrs: dict):
    url = (
        f"{VIPCOMMERCE_API}/org/{org_id}/filial/{filial_id}/centro_distribuicao/{cd_id}"
        f"/loja/classificacoes_mercadologicas/departamentos/{dept_id}/produtos?page={page}&limit=100"
    )
    sess = get_session(24)
    for attempt in range(4):
        try:
            r = sess.get(url, headers=hdrs, timeout=(6, 15))
            if r.status_code == 200 and r.text.strip():
                j = r.json()
                return j.get("data") or [], j.get("paginator") or {}
            if r.status_code == 429:
                time.sleep(1.0 * (attempt + 1))
                continue
            if r.status_code >= 500:
                time.sleep(0.6 * (attempt + 1))
                continue
            break
        except Exception:
            time.sleep(0.5 * (attempt + 1))
    return [], {}


def collect_superprix_catalog(cache_path: Path, workers: int = 10, use_cache: bool = False):
    if use_cache and cache_path.exists():
        data = json.loads(cache_path.read_text(encoding="utf-8"))
        log(f"  [OK] Superprix (cache) : {len(data.get('by_ean', {})):4d} EANs")
        return data

    t0 = time.time()
    org_id, filial_id, cd_id, bucket_url, hdrs = superprix_auth_and_config()
    sess = get_session(24)
    r_tree = sess.get(
        f"{VIPCOMMERCE_API}/org/{org_id}/filial/{filial_id}/centro_distribuicao/{cd_id}"
        f"/loja/classificacoes_mercadologicas/departamentos/arvore",
        headers=hdrs,
        timeout=(6, 12),
    )
    r_tree.raise_for_status()
    deps = r_tree.json().get("data") or []
    dept_ids = [d.get("classificacao_mercadologica_id") for d in deps if d.get("classificacao_mercadologica_id")]

    by_ean = {}

    def ingest(prods):
        for p in prods:
            ean = re.sub(r"\D+", "", str(p.get("codigo_barras") or ""))
            img = (p.get("imagem") or "").strip()
            if len(ean) < 8 or not img or ean in by_ean:
                continue
            price = None
            try:
                if p.get("preco"):
                    price = float(str(p["preco"]).replace(",", "."))
            except Exception:
                pass
            by_ean[ean] = {
                "ean": ean,
                "name": (p.get("descricao") or "").strip(),
                "price": price,
                "imagem": img,
            }

    tasks = []
    with ThreadPoolExecutor(max_workers=min(workers, max(1, len(dept_ids)))) as ex:
        futs = {ex.submit(fetch_superprix_dept_page, org_id, filial_id, cd_id, did, 1, hdrs): did for did in dept_ids}
        for fut in as_completed(futs):
            did = futs[fut]
            prods, pag = fut.result()
            ingest(prods)
            total_pages = int(pag.get("total_pages") or 1)
            for pg in range(2, total_pages + 1):
                tasks.append((did, pg))

    if tasks:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            for prods, _ in ex.map(lambda tp: fetch_superprix_dept_page(org_id, filial_id, cd_id, tp[0], tp[1], hdrs), tasks):
                ingest(prods)

    payload = {"bucket": bucket_url, "by_ean": by_ean}
    cache_path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    log(f"  [OK] Superprix catalogo: {len(by_ean):4d} EANs coletados em {time.time() - t0:4.1f}s")
    return payload


# =====================================================================
# SUPERMERCADOS FLUMINENSE (MERCAFACIL GRAPHQL - REGIONAL)
# =====================================================================
def fetch_fluminense_dept(dept_id: str):
    sess = get_session(24)
    hdrs = {
        "User-Agent": UA,
        "Content-Type": "application/json",
        "Origin": FLUMINENSE_BASE,
        "Referer": f"{FLUMINENSE_BASE}/itaperuna/",
    }
    query = """query($storeId: String!, $departmentId: String, $pageSize: Int!, $page: Int!) {
      ecommerceProducts(storeId: $storeId, departmentId: $departmentId, pageSize: $pageSize, page: $page) {
        products { id name brand image price }
      }
    }"""
    collected = []
    page = 1
    while page <= 25:
        prods = None
        for attempt in range(3):
            try:
                r = sess.post(
                    FLUMINENSE_GQL,
                    headers=hdrs,
                    json={"query": query, "variables": {"storeId": "1", "departmentId": str(dept_id), "pageSize": 100, "page": page}},
                    timeout=(8, 18),
                )
                if r.status_code == 200 and r.text.strip():
                    j = r.json()
                    prods = ((j.get("data") or {}).get("ecommerceProducts") or {}).get("products") or []
                    break
                if r.status_code == 429:
                    time.sleep(1.2 * (attempt + 1))
                    continue
                time.sleep(0.6 * (attempt + 1))
            except Exception:
                time.sleep(0.6 * (attempt + 1))
        if not prods:
            break
        for p in prods:
            img = (p.get("image") or "").strip()
            name = (p.get("name") or "").strip()
            pid = str(p.get("id") or "").strip()
            if not pid or not name or not img or not img.startswith("http"):
                continue
            low = img.lower()
            if "placeholder" in low or "sem-foto" in low or "no-image" in low:
                continue
            collected.append({
                "id": f"flu_{pid}",
                "name": name,
                "brand": (p.get("brand") or "").strip(),
                "price": p.get("price"),
                "urls": [img],
                "fonte": "FLUMINENSE",
            })
        if len(prods) < 100:
            break
        page += 1
    return collected


def collect_fluminense_catalog(cache_path: Path, workers: int = 10, use_cache: bool = False):
    if use_cache and cache_path.exists():
        prods = json.loads(cache_path.read_text(encoding="utf-8"))
        log(f"  [OK] Fluminense (cache): {len(prods):4d} produtos")
        return prods

    t0 = time.time()
    sess = get_session(24)
    rc = sess.get(f"{FLUMINENSE_BASE}/itaperuna/categorias", headers={"User-Agent": UA}, timeout=(8, 18)).text.replace('\\"', '"')
    roots = list(dict.fromkeys(re.findall(r'"__typename":"StoreDepartment","id":"(\d+)","name":"([^"]+)"', rc)))
    dept_ids = [did for did, _ in roots if did != "99999"]
    if not dept_ids:
        return []

    by_id = {}
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for prods in ex.map(fetch_fluminense_dept, dept_ids):
            for p in prods:
                by_id[p["id"]] = p

    all_prods = list(by_id.values())
    cache_path.write_text(json.dumps(all_prods, ensure_ascii=False), encoding="utf-8")
    log(f"  [OK] Fluminense cat.   : {len(all_prods):4d} produtos coletados em {time.time() - t0:4.1f}s")
    return all_prods


# =====================================================================
# REDE SUPERBOM (CATALOGO COMPLETO 60/PAG)
# =====================================================================
def fetch_superbom_page(page: int, limit: int = 60):
    url = f"{SUPERBOM_BASE}/produtos/?limit={limit}&page={page}"
    sess = get_session(24)
    for attempt in range(4):
        try:
            r = sess.get(url, timeout=(8, 18))
            if r.status_code == 429:
                time.sleep(1.5 * (attempt + 1))
                continue
            if r.status_code >= 500:
                time.sleep(0.8 * (attempt + 1))
                continue
            if r.status_code != 200:
                return page, r.status_code, [], 0

            text = r.text
            prods = []
            for block in text.split('<div class="item-produto"')[1:]:
                if "/media/produtos/" not in block:
                    continue
                mt = RE_TRACKING.search(block)
                mi = RE_IMG_IN_CARD.search(block)
                if not mt or not mi:
                    continue
                img_fname = mi.group(1)
                try:
                    trk = json.loads(html.unescape(mt.group(1)))
                except Exception:
                    continue
                pid = str(trk.get("id", "")).strip()
                if not pid or not img_fname.startswith(pid + "_"):
                    continue
                prods.append({
                    "id": pid,
                    "name": (trk.get("name") or "").strip(),
                    "brand": (trk.get("brand") or "").strip(),
                    "price": trk.get("price"),
                    "img_fname": img_fname,
                })
            max_pg = 0
            if page == 1:
                mt = RE_TOTAL_PRODS.search(text)
                if mt:
                    max_pg = math.ceil(int(mt.group(1).replace(".", "")) / limit)
                if max_pg == 0:
                    pages_found = [int(x) for x in RE_MAX_PAGE.findall(text)]
                    if pages_found:
                        max_pg = max(pages_found)
            return page, 200, prods, max_pg
        except Exception:
            time.sleep(0.6 * (attempt + 1))
    return page, -1, [], 0


def collect_superbom_catalog(cache_path: Path, workers: int = 8, use_cache: bool = False):
    if use_cache and cache_path.exists():
        prods = json.loads(cache_path.read_text(encoding="utf-8"))
        log(f"  [OK] Superbom (cache)  : {len(prods):4d} produtos")
        return prods

    t0 = time.time()
    _, st1, p1, est_pages = fetch_superbom_page(1, limit=60)
    if st1 != 200 or not p1:
        return []
    if est_pages < 2:
        est_pages = 165

    by_id = {p["id"]: p for p in p1 if p["id"]}
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for _, st, prods, _ in ex.map(lambda pg: fetch_superbom_page(pg, 60), range(2, est_pages + 1)):
            if st == 200 and prods:
                for p in prods:
                    if p["id"]:
                        by_id[p["id"]] = p

    extra_pg = est_pages + 1
    while True:
        _, st, prods, _ = fetch_superbom_page(extra_pg, limit=60)
        if st != 200 or not prods:
            break
        before = len(by_id)
        for p in prods:
            if p["id"]:
                by_id[p["id"]] = p
        if len(by_id) == before:
            break
        extra_pg += 1

    all_prods = list(by_id.values())
    cache_path.write_text(json.dumps(all_prods, ensure_ascii=False), encoding="utf-8")
    log(f"  [OK] Superbom catalogo : {len(all_prods):4d} produtos coletados em {time.time() - t0:4.1f}s")
    return all_prods


# =====================================================================
# CASAMENTO REGIONAL OFFLINE (SUPERBOM + FLUMINENSE)
# =====================================================================
def match_regional_catalogs(qrp_remaining: list, superbom_prods: list, fluminense_prods: list):
    t0 = time.time()
    site_items = []

    for p in superbom_prods:
        name = p.get("name", "")
        brand = p.get("brand", "")
        fname = p.get("img_fname", "")
        if not name or not fname:
            continue
        full_text = f"{name} {brand}" if brand and brand.lower() not in name.lower() else name
        toks = set(tokenize(full_text))
        if not toks:
            continue
        price_val = None
        try:
            if p.get("price") is not None:
                price_val = float(p["price"])
        except Exception:
            pass
        site_items.append({
            "name": name,
            "brand": brand,
            "brand_toks": set(tokenize(brand)) if brand else set(),
            "price": price_val,
            "fonte": "SUPERBOM",
            "urls": [
                f"{SUPERBOM_BASE}/uploads/produtos/{fname}",
                f"{SUPERBOM_BASE}/media/produtos/536x536/{fname}",
                f"{SUPERBOM_BASE}/media/produtos/150x150/{fname}",
            ],
            "tokens": toks,
            "measures": extract_measures(name),
        })

    for p in fluminense_prods:
        name = p.get("name", "")
        brand = p.get("brand", "")
        urls = p.get("urls") or []
        if not name or not urls:
            continue
        full_text = f"{name} {brand}" if brand and brand.lower() not in name.lower() else name
        toks = set(tokenize(full_text))
        if not toks:
            continue
        price_val = None
        try:
            if p.get("price") is not None:
                price_val = float(p["price"])
        except Exception:
            pass
        site_items.append({
            "name": name,
            "brand": brand,
            "brand_toks": set(tokenize(brand)) if brand else set(),
            "price": price_val,
            "fonte": "FLUMINENSE",
            "urls": urls,
            "tokens": toks,
            "measures": extract_measures(name),
        })

    if not site_items or not qrp_remaining:
        return [], []

    doc_freq = Counter()
    for x in qrp_remaining:
        for tk in x["tokens"]:
            doc_freq[tk] += 1
    for x in site_items:
        for tk in x["tokens"]:
            doc_freq[tk] += 1
    n_docs = len(qrp_remaining) + len(site_items)
    idf = {tk: math.log((n_docs + 1) / (df + 1)) + 1.0 for tk, df in doc_freq.items()}

    inv_site = defaultdict(list)
    for idx, si in enumerate(site_items):
        for tk in si["tokens"]:
            inv_site[tk].append(idx)

    site_weights = [sum(idf.get(tk, 1.0) for tk in si["tokens"]) for si in site_items]

    alta = []
    conferir = []
    for qi in qrp_remaining:
        q_toks = qi["tokens"]
        if not q_toks:
            continue
        cands = Counter()
        for tk in q_toks:
            for s_idx in inv_site.get(tk, ()):
                cands[s_idx] += idf.get(tk, 1.0)
        if not cands:
            continue

        q_w = sum(idf.get(tk, 1.0) for tk in q_toks)
        q_meas = qi["measures"]
        best = None

        for s_idx, inter_w in cands.most_common(30):
            si = site_items[s_idx]
            s_meas = si["measures"]
            if q_meas and s_meas:
                common_dims = {d for d, _ in q_meas} & {d for d, _ in s_meas}
                if common_dims and not any((d, v) in s_meas for d, v in q_meas if d in common_dims):
                    continue

            s_w = site_weights[s_idx]
            union_w = q_w + s_w - inter_w
            jac = inter_w / union_w if union_w > 0 else 0.0
            cov_q = inter_w / q_w if q_w > 0 else 0.0
            cov_s = inter_w / s_w if s_w > 0 else 0.0

            score = 0.45 * jac + 0.35 * cov_q + 0.20 * cov_s
            if q_meas and s_meas and (q_meas & s_meas):
                score += 0.06

            b_toks = si["brand_toks"]
            if b_toks:
                if b_toks.issubset(q_toks):
                    score += 0.05
                elif not (b_toks & q_toks):
                    score -= 0.14

            if si["price"] and qi["preco"]:
                ratio = abs(si["price"] - qi["preco"]) / max(si["price"], qi["preco"])
                if ratio <= 0.25:
                    score += 0.04
                elif ratio >= 0.70:
                    score -= 0.08

            if best is None or score > best[0]:
                best = (score, si)

        if not best:
            continue
        score, si = best
        rec = {
            "ean": qi["ean"],
            "desc_qrp": qi["desc"],
            "preco_qrp": qi["preco"],
            "nome_site": si["name"],
            "marca_site": si["brand"],
            "preco_site": si["price"],
            "score": round(score, 4),
            "fonte": si["fonte"],
            "urls": si["urls"],
        }
        if score >= 0.74:
            alta.append(rec)
        elif score >= 0.58:
            conferir.append(rec)

    a_sb = sum(1 for r in alta if r["fonte"] == "SUPERBOM")
    a_fl = sum(1 for r in alta if r["fonte"] == "FLUMINENSE")
    log(f"  [OK] Regionais match   : +{len(alta)} ALTA ({a_sb} Superbom + {a_fl} Fluminense) | +{len(conferir)} _CONFERIR em {time.time() - t0:.1f}s")
    return alta, conferir


def main():
    disable_windows_quick_edit()
    parser = argparse.ArgumentParser(description="Coletor ULTRA-RAPIDO (Pipeline Paralelo + Streaming) - 6 Redes")
    parser.add_argument("--qrp", type=str, default=str(DEFAULT_QRP_PATH), help="Arquivo .QRP de origem")
    parser.add_argument("--tabela-url", type=str, default="", help="Endereco da API: usa a tabela publicada no Gestor em vez do .QRP")
    parser.add_argument("--chave", type=str, default="", help="CHAVE_TERMINAL da API (com --tabela-url)")
    parser.add_argument("--dest", type=str, default=str(DEFAULT_DEST_DIR), help="Pasta base da pasta 'fotos' (as fotos que ja existem sao puladas)")
    parser.add_argument("--vtex-workers", type=int, default=14, help="Threads por rede VTEX (padrao: 14)")
    parser.add_argument("--cat-workers", type=int, default=8, help="Threads para catalogos Superbom/Fluminense (padrao: 8)")
    parser.add_argument("--dl-workers", type=int, default=40, help="Threads paralelas de download CDN (padrao: 40)")
    parser.add_argument("--usar-cache", action="store_true", help="Reutiliza caches locais de Superprix/Superbom/Fluminense")
    parser.add_argument("--sem-conferir", action="store_true", help="Baixa somente ALTA CONFIANCA (pula _CONFERIR)")
    parser.add_argument("--andamento", action="store_true", help="Informa o andamento a API, para o Gestor mostrar (usado pelo GitHub Actions)")
    args = parser.parse_args()
    if args.tabela_url and not args.chave:
        parser.error("--tabela-url precisa de --chave")
    if args.andamento and not args.tabela_url:
        parser.error("--andamento precisa de --tabela-url")

    t_total = time.time()
    qrp_path = Path(args.qrp)
    if not args.tabela_url and not qrp_path.exists():
        log(f"ERRO: Arquivo QRP nao encontrado em: {qrp_path}")
        raise SystemExit(1)

    base_dir = Path(args.dest)
    dest_dir = base_dir / "fotos"
    dest_dir.mkdir(parents=True, exist_ok=True)
    conferir_dir = dest_dir / "_CONFERIR"
    cache_dir = Path(__file__).resolve().parent / "cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_superbom = cache_dir / "catalogo_superbom.json"
    cache_superprix = cache_dir / "catalogo_superprix.json"
    cache_fluminense = cache_dir / "catalogo_fluminense.json"
    report_path = dest_dir / "_relatorio_fotos.csv"

    log(f"Pasta de saida : {dest_dir}")
    if args.tabela_url:
        try:
            qrp_items = fetch_tabela_items(args.tabela_url, args.chave)
        except RuntimeError as e:
            log(f"ERRO: {e}")
            raise SystemExit(1)
    else:
        qrp_items = parse_qrp_items(qrp_path, min_digits=8)
    total_itens = len(qrp_items)
    qrp_items = [x for x in qrp_items if not (dest_dir / f"{x['ean']}.webp").exists()]
    log(f"Produtos       : {total_itens} codigos de barras validos, {len(qrp_items)} ainda sem foto ({time.time() - t_total:.2f}s)")
    andamento = None
    if args.andamento:
        andamento = Andamento(args.tabela_url, args.chave)
        andamento.iniciar(total_itens, len(qrp_items))
    if not qrp_items:
        if andamento:
            andamento.terminar()
        log("Nada a baixar: todos os produtos ja tem foto.")
        return
    log("\n[FASE 1] Disparando Atacadao + Superprix + Superbom + Fluminense + Downloads CDN em paralelo...")

    # Pool de downloads em streaming ja ativo desde o segundo 0!
    streamer = StreamingDownloader(dest_dir, conferir_dir, max_workers=args.dl_workers, andamento=andamento)

    # Dispara os 3 catalogos independentes em background DESDE O SEGUNDO 0!
    bg_pool = ThreadPoolExecutor(max_workers=3)
    fut_superprix = bg_pool.submit(collect_superprix_catalog, cache_superprix, 10, args.usar_cache)
    fut_superbom = bg_pool.submit(collect_superbom_catalog, cache_superbom, args.cat_workers, args.usar_cache)
    fut_fluminense = bg_pool.submit(collect_fluminense_catalog, cache_fluminense, max(args.cat_workers, 10), args.usar_cache)

    # 1. Atacadao roda na frente (10 workers calibrados para 0 perdas) e ja vai baixando em streaming!
    _, found_eans = search_vtex_source(
        "Atacadao", "ATACADAO_EAN", ATACADAO_SEARCH,
        qrp_items, batch_size=45, workers=min(args.vtex_workers, 10), avoid_kits=False, max_pages=2,
        stream_dl=streamer,
    )

    # 2. Superprix (ja deve estar pronto nos ~4s!) - aplica imediatamente antes da Onda 2
    try:
        sp_data = fut_superprix.result()
        bucket = (sp_data.get("bucket") or SUPERPRIX_DEFAULT_BUCKET).rstrip("/")
        sp_by_ean = sp_data.get("by_ean") or {}
        sp_recs = []
        for qi in qrp_items:
            e = qi["ean"]
            if e in found_eans:
                continue
            sp = sp_by_ean.get(e)
            if not sp:
                continue
            img = sp["imagem"]
            urls = [img] if img.startswith("http") else [f"{bucket}/{img}", f"{bucket}/500x500/{img}", f"{bucket}/250x250/{img}"]
            sp_recs.append({
                "ean": e,
                "desc_qrp": qi["desc"],
                "preco_qrp": qi["preco"],
                "nome_site": sp["name"],
                "marca_site": "",
                "preco_site": sp["price"],
                "score": 1.0,
                "fonte": "SUPERPRIX_EAN",
                "urls": urls,
            })
            found_eans.add(e)
        if sp_recs:
            streamer.submit_batch(sp_recs, "ALTA")
        log(f"  [OK] Superprix EAN     : +{len(sp_recs):4d} EANs exatos (enfileirados para download)")
    except Exception as e:
        log(f"  [AVISO] Superprix falhou ({e}). Continuando...")

    # FASE 2: Carrefour Mercado + Prezunic + Carrefour Brasil EM PARALELO nos EANs restantes!
    rem_wave2 = [x for x in qrp_items if x["ean"] not in found_eans]
    log(f"\n[FASE 2] Consultando Carrefour Mercado + Prezunic + Carrefour BR em paralelo ({len(rem_wave2)} EANs)...")

    with ThreadPoolExecutor(max_workers=3) as w2_pool:
        fut_cf_food = w2_pool.submit(
            search_vtex_source, "Carrefour Mercado", "CARREFOUR_MERCADO_EAN", CARREFOUR_FOOD_SEARCH,
            rem_wave2, 45, args.vtex_workers, False, 2, None,
        )
        fut_prezunic = w2_pool.submit(
            search_vtex_source, "Prezunic", "PREZUNIC_EAN", PREZUNIC_SEARCH,
            rem_wave2, 45, args.vtex_workers, False, 2, None,
        )
        fut_cf_br = w2_pool.submit(
            search_vtex_source, "Carrefour Brasil", "CARREFOUR_BR_EAN", CARREFOUR_BR_SEARCH,
            rem_wave2, 26, max(args.vtex_workers, 20), True, 2, None,
        )

        # Aplica prioridade exata conforme cada um termina (Carrefour Mercado > Prezunic > Carrefour BR)
        cf_food_map, _ = fut_cf_food.result()
        cf_food_new = [r for e, r in cf_food_map.items() if e not in found_eans]
        found_eans.update(r["ean"] for r in cf_food_new)
        streamer.submit_batch(cf_food_new, "ALTA")

        pz_map, _ = fut_prezunic.result()
        pz_new = [r for e, r in pz_map.items() if e not in found_eans]
        found_eans.update(r["ean"] for r in pz_new)
        streamer.submit_batch(pz_new, "ALTA")

        cf_br_map, _ = fut_cf_br.result()
        cf_br_new = [r for e, r in cf_br_map.items() if e not in found_eans]
        found_eans.update(r["ean"] for r in cf_br_new)
        streamer.submit_batch(cf_br_new, "ALTA")

    # FASE 3: Regionais (Superbom + Fluminense ja terminaram em background!)
    log(f"\n[FASE 3] Casando {len(qrp_items) - len(found_eans)} EANs restantes nos catalogos regionais...")
    try:
        sb_catalog = fut_superbom.result()
    except Exception as e:
        log(f"  [AVISO] Superbom falhou ({e}).")
        sb_catalog = []
    try:
        flu_catalog = fut_fluminense.result()
    except Exception as e:
        log(f"  [AVISO] Fluminense falhou ({e}).")
        flu_catalog = []
    bg_pool.shutdown(wait=False)

    rem_wave3 = [x for x in qrp_items if x["ean"] not in found_eans]
    reg_alta, reg_conferir = match_regional_catalogs(rem_wave3, sb_catalog, flu_catalog)
    streamer.submit_batch(reg_alta, "ALTA")
    if not args.sem_conferir and reg_conferir:
        streamer.submit_batch(reg_conferir, "CONFERIR")

    # Finaliza downloads pendentes (a maioria ja baixou durante as fases 1 e 2!)
    log(f"\n[FINAL] Concluindo downloads restantes ({streamer.submitted} enfileirados ao todo)...")
    all_res, ok_a, err_a, ok_c, err_c = streamer.finish()
    if andamento:
        andamento.terminar()

    # Grava relatorio CSV
    with open(report_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["EAN", "Fonte", "Pasta", "Situacao", "Score", "Descricao_QRP", "Nome_Site", "Marca", "Preco_QRP", "Preco_Site", "Arquivo", "URL_Imagem"])
        for label, st, rec, fname, url in sorted(all_res, key=lambda x: (x[0], x[2]["fonte"], -x[2]["score"])):
            w.writerow([
                f'="{rec["ean"]}"', rec["fonte"], label, st, rec["score"],
                rec["desc_qrp"], rec["nome_site"], rec["marca_site"],
                rec["preco_qrp"] or "", rec["preco_site"] or "",
                fname, url,
            ])

    by_src = Counter(r["fonte"] for l, st, r, _, _ in all_res if l == "ALTA" and st == "ok")
    elapsed = time.time() - t_total
    log(
        f"\n============================================================\n"
        f"CONCLUIDO EM {elapsed:.1f} SEGUNDOS!\n"
        f"  Pasta de saida    : {dest_dir}\n"
        f"  ALTA CONFIANCA    : {ok_a} fotos (err={err_a})\n"
        f"    - Atacadao      : {by_src['ATACADAO_EAN']} (EAN exato)\n"
        f"    - Superprix     : {by_src['SUPERPRIX_EAN']} (EAN exato)\n"
        f"    - Carrefour Merc: {by_src['CARREFOUR_MERCADO_EAN']} (EAN exato)\n"
        f"    - Prezunic      : {by_src['PREZUNIC_EAN']} (EAN exato)\n"
        f"    - Carrefour BR  : {by_src['CARREFOUR_BR_EAN']} (EAN exato)\n"
        f"    - Rede Superbom : {by_src['SUPERBOM']}\n"
        f"    - Fluminense    : {by_src['FLUMINENSE']}\n"
        f"  _CONFERIR         : {ok_c} fotos em '{conferir_dir}' (err={err_c})\n"
        f"  TOTAL GERAL       : {ok_a + ok_c} fotos baixadas\n"
        f"  Relatorio         : {report_path}\n"
        f"============================================================"
    )


if __name__ == "__main__":
    main()
