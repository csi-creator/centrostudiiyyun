#!/usr/bin/env python3
"""Importa i contenuti del vecchio sito WordPress (export WXR) nel sito Astro.

Uso (dalla cartella sito/):
  python3 -I scripts/import_wordpress.py \
      --wxr ../backup/centrostudiiyyun.WordPress.2026-10-28.xml \
      --uploads ../export/raw/centrostudiiyyun.net_Backup_Giornaliero/wp-content/uploads \
      --snapshot ../snapshot/www.centrostudiiyyun.net \
      --out .

Script da usare una volta sola per la migrazione: dopo l'import i file .md
in src/content/ sono la fonte dei contenuti e si modificano a mano.
Richiede pandoc.
"""
import argparse
import html
import json
import re
import shutil
import subprocess
import sys
import urllib.parse
import xml.etree.ElementTree as ET
from pathlib import Path

NS = {
    "wp": "http://wordpress.org/export/1.2/",
    "content": "http://purl.org/rss/1.0/modules/content/",
    "excerpt": "http://wordpress.org/export/1.2/excerpt/",
}
SITE_RE = r"https?://(?:www\.)?centrostudiiyyun\.net"

# PDF originali -> nome pulito (devono corrispondere a src/data/pdf.json)
PDF_NAMES = {
    "37553055-Simboli-Segreti-Dei-Rosacroce-Figure.pdf": "simboli-segreti-dei-rosacroce",
    "I.H. Marshal, A.R. Millard, J.I. Packer, D.J. Wiseman - Dizionario Biblico GBU.pdf": "dizionario-biblico-gbu",
    "dizionario-biblico-A-L.pdf": "dizionario-biblico-a-l",
    "dizionario-biblico-M-Z.pdf": "dizionario-biblico-m-z",
    "La Bibbia di Gerusalemme.pdf": "bibbia-di-gerusalemme",
}
VIDEO_EXT = {".mp4", ".avi", ".mov", ".webm", ".mp3", ".m4a", ".wav"}
# slug usati sul sito live che differiscono da quelli dell'export
SLUG_ALIASES = {"registrazioni-video": "registrazioni-video-e-audio"}


def load_wxr(path):
    s = Path(path).read_text(encoding="utf-8")
    # l'export contiene notice PHP prima di <?xml e dopo </rss>
    s = s[s.index("<?xml"): s.rindex("</rss>") + len("</rss>")]
    return ET.fromstring(s).find("channel")


def meta(it):
    return {
        m.findtext("wp:meta_key", namespaces=NS): m.findtext("wp:meta_value", namespaces=NS)
        for m in it.findall("wp:postmeta", NS)
    }


def f(it, tag):
    return it.findtext(tag, namespaces=NS) or ""


def clean_title(t):
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


def php_pdf_source(serialized):
    m = re.search(r'"pdf_source";s:\d+:"([^"]*)"', serialized or "") or re.search(
        r'"source";s:\d+:"([^"]*)"', serialized or "")
    return urllib.parse.unquote(m.group(1)) if m and m.group(1) else None


def wpautop(text):
    if not text.strip():
        return ""
    paras = re.split(r"\n\s*\n", text.replace("\r\n", "\n"))
    out = []
    for p in paras:
        p = p.strip()
        if not p:
            continue
        if re.match(r"<(p|div|h\d|ul|ol|table|blockquote|figure|pre|hr|iframe|video)\b", p):
            out.append(p)
        else:
            out.append("<p>" + p.replace("\n", "<br>\n") + "</p>")
    return "\n".join(out)


def html_to_md(h):
    r = subprocess.run(
        ["pandoc", "-f", "html", "-t", "gfm+raw_html", "--wrap=none"],
        input=h, capture_output=True, text=True, check=True)
    md = r.stdout
    md = re.sub(r"\n{3,}", "\n\n", md)
    return md.strip() + "\n"


def yaml_str(s):
    return json.dumps(s, ensure_ascii=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--wxr", required=True)
    ap.add_argument("--uploads", required=True)
    ap.add_argument("--snapshot", help="copia wget del sito live, per le immagini più recenti del backup")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    uploads = Path(a.uploads)
    snap_uploads = Path(a.snapshot) / "wp-content/uploads" if a.snapshot else None
    out = Path(a.out)
    pages_dir = out / "src/content/pagine"
    posts_dir = out / "src/content/articoli"
    img_dir = out / "public/img"
    for d in (pages_dir, posts_dir, img_dir, out / "src/data"):
        d.mkdir(parents=True, exist_ok=True)

    ch = load_wxr(a.wxr)
    items = ch.findall("item")
    byid = {f(it, "wp:post_id"): it for it in items}
    published = [it for it in items if f(it, "wp:post_type") in ("page", "post")
                 and f(it, "wp:status") == "publish"]
    page_slugs = {f(it, "wp:post_name") for it in published if f(it, "wp:post_type") == "page"}
    post_slugs = {f(it, "wp:post_name") for it in published if f(it, "wp:post_type") == "post"}

    attach_url = {f(it, "wp:post_id"): f(it, "wp:attachment_url")
                  for it in items if f(it, "wp:post_type") == "attachment"}
    dflip_pdf = {}
    for it in items:
        if f(it, "wp:post_type") in ("dflip", "dearpdf"):
            m = meta(it)
            src = php_pdf_source(m.get("_dflip_data") or m.get("_dearpdf_data"))
            if src:
                dflip_pdf[f(it, "wp:post_id")] = PDF_NAMES.get(Path(src).name)

    missing = set()

    def local_upload(rel):
        """Copia un file di uploads in public/img e restituisce l'URL locale."""
        rel = urllib.parse.unquote(rel)
        for base in (uploads, snap_uploads):
            if base and (base / rel).is_file():
                dst = img_dir / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(base / rel, dst)
                return "/img/" + urllib.parse.quote(rel)
        missing.add(rel)
        return "/img/" + urllib.parse.quote(rel)

    def rewrite_url(u):
        m = re.match(SITE_RE + r"(/.*)?$", u)
        if not m:
            return u
        path = m.group(1) or "/"
        up = re.match(r"/wp-content/uploads/(.+)", path)
        if up:
            rel = urllib.parse.unquote(up.group(1))
            name = Path(rel).name
            if name in PDF_NAMES:
                return f"/pdf/{PDF_NAMES[name]}.pdf"
            if Path(name).suffix.lower() in VIDEO_EXT:
                return f"/media/{urllib.parse.quote(name)}"
            return local_upload(rel)
        segs = [s for s in path.split("/") if s]
        if not segs:
            return "/"
        if segs[0] == "category" and len(segs) > 1:
            return f"/{segs[1]}/" if segs[1] in page_slugs else "/blog/"
        if re.fullmatch(r"\d{4}", segs[0]) and len(segs) >= 4:
            return f"/articoli/{segs[3]}/"
        last = SLUG_ALIASES.get(segs[-1], segs[-1]).removesuffix(".html")
        if last in page_slugs:
            return f"/{last}/"
        if last in post_slugs:
            return f"/articoli/{last}/"
        return path

    def rewrite_html(h):
        h = re.sub(r"(href|src|data-src)=([\"'])(" + SITE_RE + r"[^\"']*)\2",
                   lambda m: f'{m.group(1)}={m.group(2)}{rewrite_url(m.group(3))}{m.group(2)}', h)
        h = re.sub(r'\s(srcset|sizes)="[^"]*"', "", h)
        return h

    # --- menu ---
    nav = [it for it in items if f(it, "wp:post_type") == "nav_menu_item"]
    nodes = {}
    for it in nav:
        m = meta(it)
        obj = byid.get(m.get("_menu_item_object_id"))
        slug = f(obj, "wp:post_name") if obj is not None else ""
        title = clean_title(it.findtext("title") or "") or (clean_title(obj.findtext("title")) if obj is not None else "")
        href = "/" if slug == "home" else (f"/{slug}/" if slug else rewrite_url(m.get("_menu_item_url") or "/"))
        nodes[f(it, "wp:post_id")] = {
            "titolo": title, "url": href, "ordine": int(f(it, "wp:menu_order") or 0),
            "parent": m.get("_menu_item_menu_item_parent") or "0", "figli": []}
    roots = []
    for nid, n in sorted(nodes.items(), key=lambda kv: kv[1]["ordine"]):
        (nodes[n["parent"]]["figli"] if n["parent"] in nodes else roots).append(n)
    def strip(n):
        d = {"titolo": n["titolo"], "url": n["url"]}
        if n["figli"]:
            d["figli"] = [strip(c) for c in n["figli"]]
        return d
    (out / "src/data/menu.json").write_text(
        json.dumps([strip(n) for n in roots], ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # --- pagine e articoli ---
    report = []
    for it in published:
        kind = f(it, "wp:post_type")
        slug = f(it, "wp:post_name")
        if slug == "home":
            continue  # la home è costruita da src/data/home.json
        m = meta(it)
        raw = f(it, "content:encoded")
        pdfs = []
        def sc(mo):
            attrs = mo.group(2)
            if 'books="all"' in attrs:
                pdfs.append("*")
            else:
                idm = re.search(r'id="?(\d+)', attrs)
                if idm and dflip_pdf.get(idm.group(1)):
                    pdfs.append(dflip_pdf[idm.group(1)])
            return ""
        raw = re.sub(r"\[(dflip|dearpdf)([^\]]*)\](?:\s*\[/\1\])?", sc, raw)
        raw = re.sub(r"<!-- /?wp:[^>]*-->", "", raw)
        if "<p" not in raw and "<h" not in raw:
            raw = wpautop(raw)
        body = html_to_md(rewrite_html(raw)) if raw.strip() else ""

        fm = [f"title: {yaml_str(clean_title(it.findtext('title') or ''))}"]
        if kind == "post":
            fm.append(f"date: {f(it, 'wp:post_date')[:10]}")
            cats = [clean_title(c.text or "") for c in it.findall("category") if c.get("domain") == "category"]
            if cats:
                fm.append("categorie: " + yaml_str(cats))
        else:
            parent = byid.get(f(it, "wp:post_parent"))
            if parent is not None:
                fm.append(f"parent: {f(parent, 'wp:post_name')}")
        hid = m.get("_custom_header_image_id")
        if hid and attach_url.get(hid):
            fm.append(f"header: {yaml_str(rewrite_url(attach_url[hid]))}")
        thumb = m.get("_thumbnail_id")
        if thumb and attach_url.get(thumb):
            fm.append(f"immagine: {yaml_str(rewrite_url(attach_url[thumb]))}")
        if pdfs:
            fm.append("pdfs: " + yaml_str(["*"] if "*" in pdfs else list(dict.fromkeys(pdfs))))
        target = (posts_dir if kind == "post" else pages_dir) / f"{slug}.md"
        target.write_text("---\n" + "\n".join(fm) + "\n---\n\n" + body, encoding="utf-8")
        report.append(f"{kind:5} {slug} ({len(body)} caratteri)")

    print("\n".join(report))
    if missing:
        print("\nFILE NON TROVATI (né nel backup né nello snapshot):", file=sys.stderr)
        for x in sorted(missing):
            print("  ", x, file=sys.stderr)


if __name__ == "__main__":
    main()
