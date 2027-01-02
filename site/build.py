#!/usr/bin/env python3
"""The Wealth Wire static site builder. Python standard library only.

Reads Jekyll-style markdown posts from _posts/ (front matter: title, date,
categories, tags) and writes a complete static site. No dependencies, so a
build of ~18,000 posts finishes in about a minute on GitHub Actions,
versus roughly five hours for the previous Jekyll/Chirpy build.

Permalinks match the old Jekyll config: /posts/<slug>/ where slug is the
filename without its YYYY-MM-DD- prefix. Categories: /categories/<slug>/,
tags: /tags/<slug>/.
"""
import html, json, os, re, shutil, sys, time
from collections import defaultdict
from datetime import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POSTS_DIR = os.path.join(ROOT, "_posts")
CONTENT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "content")
OUT = os.environ.get("OUT_DIR", os.path.join(ROOT, "_site"))
BASE = os.environ.get("BASE_PATH", "/news").rstrip("/")
SITE = "https://wealthandrich.github.io" + BASE
FEATURED_SLUG = "australia-sold-half-its-gold-man-made-gold"
FEATURED_TITLE = "Australia sold half its gold. Does it know something about man-made gold?"

CSS = """
:root{--bg:#050505;--panel:#0d0d0d;--gold:#D4AF37;--gold2:#E5AC57;--text:#f5f0e8;--muted:#b8b0a0;--line:#2a2415}
*{box-sizing:border-box}body{background:var(--bg);color:var(--text);font-family:Inter,system-ui,Arial,sans-serif;margin:0;line-height:1.7}
a{color:var(--gold2);text-decoration:none}a:hover{text-decoration:underline}
.wrap{max-width:1080px;margin:0 auto;padding:0 20px}
header{border-bottom:1px solid var(--line);padding:28px 0 18px;text-align:center}
.masthead{font-family:'Playfair Display',Georgia,serif;font-weight:900;font-size:2.6rem;line-height:1.1;
background:linear-gradient(90deg,#BF953F,#FCF6BA,#B38728,#FBF5B7,#AA771C);-webkit-background-clip:text;background-clip:text;color:transparent}
.series{letter-spacing:.35em;color:#fff;font-weight:700;font-size:.8rem;margin-top:6px}
nav{margin-top:14px;display:flex;gap:18px;justify-content:center;flex-wrap:wrap;font-size:.95rem}
.hero{border:1px solid var(--gold);border-radius:8px;padding:28px;margin:28px 0;background:linear-gradient(180deg,#141005,#0d0d0d)}
.hero h1,.hero h2{font-family:'Playfair Display',Georgia,serif;font-weight:900;font-size:2rem;line-height:1.2;margin:.3em 0}
.kicker{letter-spacing:.18em;color:var(--gold2);font-weight:700;font-size:.8rem}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:16px;margin:20px 0 40px}
.card{border:1px solid var(--line);border-radius:8px;padding:18px;background:var(--panel)}
.card h3{margin:.2em 0 .4em;font-size:1.05rem;line-height:1.4}.meta{color:var(--muted);font-size:.85rem}
.chips{display:flex;gap:8px;flex-wrap:wrap;margin:14px 0}.chip{border:1px solid var(--gold);border-radius:999px;padding:3px 12px;font-size:.85rem}
article{max-width:780px;margin:0 auto;padding:36px 20px 60px}
article h1{font-family:'Playfair Display',Georgia,serif;font-weight:900;font-size:2.3rem;line-height:1.2;color:var(--gold)}
article h2{color:var(--gold);margin-top:2em}article img{max-width:100%}
input[type=search]{width:100%;padding:12px 16px;border-radius:8px;border:1px solid var(--gold);background:#0d0d0d;color:var(--text);font-size:1rem}
ul.results{list-style:none;padding:0}ul.results li{padding:10px 0;border-bottom:1px solid var(--line)}
footer{border-top:1px solid var(--line);text-align:center;padding:28px 0 40px;color:var(--muted)}
"""

def esc(s): return html.escape(str(s), quote=True)
def slugify(s): return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-") or "misc"

def parse_post(path, fname):
    with open(path, encoding="utf-8", errors="replace") as f:
        raw = f.read()
    meta, body = {}, raw
    if raw.startswith("---"):
        end = raw.find("\n---", 3)
        if end > 0:
            fm, body = raw[3:end], raw[end + 4:]
            for line in fm.splitlines():
                m = re.match(r"^(\w+):\s*(.*)$", line.strip())
                if m:
                    k, v = m.group(1), m.group(2).strip().strip('"').strip("'")
                    if v.startswith("[") and v.endswith("]"):
                        v = [x.strip().strip('"').strip("'") for x in v[1:-1].split(",") if x.strip()]
                    meta[k] = v
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})-(.+)\.md$", fname)
    slug = m.group(4) if m else fname[:-3]
    date = str(meta.get("date") or (f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else ""))[:10]
    cats = meta.get("categories") or []
    tags = meta.get("tags") or []
    if isinstance(cats, str): cats = [cats]
    if isinstance(tags, str): tags = [tags]
    return {"slug": slug, "title": str(meta.get("title") or slug.replace("-", " ").title()),
            "date": date, "categories": cats, "tags": tags, "body": body.strip(),
            "url": f"{BASE}/posts/{slug}/"}

def md_to_html(md):
    md = re.sub(r"<script.*?</script>", "", md, flags=re.S | re.I)
    out, in_list = [], False
    for block in re.split(r"\n\s*\n", md.strip()):
        b = block.strip()
        if not b: continue
        lines = b.splitlines()
        if all(re.match(r"^\s*[-*]\s+", l) for l in lines):
            items = "".join(f"<li>{inline(re.sub(r'^[-*] ', '', l.strip()))}</li>" for l in lines)
            out.append(f"<ul>{items}</ul>"); continue
        h = re.match(r"^(#{1,4})\s+(.*)$", b)
        if h and len(lines) == 1:
            lvl = len(h.group(1)); out.append(f"<h{lvl}>{inline(h.group(2))}</h{lvl}>"); continue
        if b.startswith(">"):
            out.append(f"<blockquote>{inline(' '.join(l.lstrip('> ') for l in lines))}</blockquote>"); continue
        out.append(f"<p>{inline(' '.join(lines))}</p>")
    return "\n".join(out)

def inline(t):
    t = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", r'<img src="\2" alt="\1" loading="lazy">', t)
    t = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r'<a href="\2" rel="noopener">\1</a>', t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", t)
    return t

def page(title, body, desc="Sourced analysis from Wealth & Rich on citizenship, residency, offshore structuring, gold and global mobility.", canonical=None):
    canon = f'<link rel="canonical" href="{SITE}{canonical}">' if canonical else ""
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} | The Wealth Wire | Wealth &amp; Rich</title>
<meta name="description" content="{esc(desc)}">{canon}
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Playfair+Display:wght@900&family=Inter:wght@400;700&display=swap" rel="stylesheet">
<style>{CSS}</style></head><body>
<header><div class="wrap"><a href="{BASE}/"><div class="masthead">Wealth &amp; Rich</div></a>
<div class="series">WEALTH WIRE</div>
<nav><a href="{BASE}/">Latest</a><a href="{BASE}/archive/">Archive and search</a><a href="{BASE}/categories/">Topics</a><a href="https://wealthandrich.com">wealthandrich.com</a></nav>
</div></header>{body}
<footer><div class="wrap">The Wealth Wire, by Wealth &amp; Rich. Sourced, status-labelled, balanced.<br><a href="https://wealthandrich.com">wealthandrich.com</a></div></footer>
</body></html>"""

def card(p):
    cats = ", ".join(p["categories"])
    return (f'<div class="card"><div class="meta">{esc(p["date"])}{" | " + esc(cats) if cats else ""}</div>'
            f'<h3><a href="{p["url"]}">{esc(p["title"])}</a></h3></div>')

def write(rel, content):
    path = os.path.join(OUT, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f: f.write(content)

def main():
    t0 = time.time()
    if os.path.isdir(OUT): shutil.rmtree(OUT)
    os.makedirs(OUT)
    posts = []
    for fname in os.listdir(POSTS_DIR):
        if fname.endswith(".md"):
            try: posts.append(parse_post(os.path.join(POSTS_DIR, fname), fname))
            except Exception as e: print(f"skip {fname}: {e}", file=sys.stderr)
    posts.sort(key=lambda p: (p["date"], p["slug"]), reverse=True)
    print(f"{len(posts)} posts")

    # Featured analysis article (our own copy, kept in site/content)
    featured_html = ""
    fpath = os.path.join(CONTENT_DIR, FEATURED_SLUG + ".md")
    if os.path.exists(fpath):
        with open(fpath, encoding="utf-8") as f: fmd = f.read()
        fmd = re.sub(r"^# .*\n", "", fmd, count=1)
        body = (f'<article><p class="kicker">THE WEALTH WIRE | ANALYSIS</p><h1>{esc(FEATURED_TITLE)}</h1>'
                + md_to_html(fmd) + "</article>")
        html_doc = page(FEATURED_TITLE, body, canonical=f"/articles/{FEATURED_SLUG}/")
        write(f"articles/{FEATURED_SLUG}/index.html", html_doc)
        write(f"articles/{FEATURED_SLUG}.html", html_doc)  # legacy .html path
        featured_html = (f'<section class="hero"><p class="kicker">FEATURED ANALYSIS</p>'
                         f'<h2><a href="{BASE}/articles/{FEATURED_SLUG}/">{esc(FEATURED_TITLE)}</a></h2>'
                         f'<p>Australia sold 36 tonnes of gold, its first sale since 1997, as man-made gold moves from myth to physics. Confirmed facts, claims and speculation, separated.</p></section>')

    # Post pages, preserving /posts/<slug>/ permalinks
    for p in posts:
        cats = " ".join(f'<a class="chip" href="{BASE}/categories/{slugify(c)}/">{esc(c)}</a>' for c in p["categories"])
        body = (f'<article><p class="kicker">THE WEALTH WIRE</p><h1>{esc(p["title"])}</h1>'
                f'<p class="meta">{esc(p["date"])} | Wealth &amp; Rich</p><div class="chips">{cats}</div>'
                + md_to_html(p["body"]) + "</article>")
        write(f"posts/{p['slug']}/index.html", page(p["title"], body, canonical=f"/posts/{p['slug']}/"))

    # Categories and tags
    for kind in ("categories", "tags"):
        groups = defaultdict(list)
        for p in posts:
            for name in p[kind]: groups[name].append(p)
        chips = "".join(f'<a class="chip" href="{BASE}/{kind}/{slugify(n)}/">{esc(n)} ({len(v)})</a>'
                        for n, v in sorted(groups.items(), key=lambda kv: -len(kv[1])))
        write(f"{kind}/index.html", page(kind.title(), f'<main class="wrap"><h1>{kind.title()}</h1><div class="chips">{chips}</div></main>', canonical=f"/{kind}/"))
        for name, items in groups.items():
            listing = "".join(f'<li><span class="meta">{esc(p["date"])}</span> <a href="{p["url"]}">{esc(p["title"])}</a></li>' for p in items[:500])
            more = f'<p class="meta">Showing latest 500 of {len(items)}. Use archive search for the rest.</p>' if len(items) > 500 else ""
            write(f"{kind}/{slugify(name)}/index.html",
                  page(name, f'<main class="wrap"><h1>{esc(name)}</h1>{more}<ul class="results">{listing}</ul></main>', canonical=f"/{kind}/{slugify(name)}/"))

    # Archive with client-side search over a generated index
    index = [{"t": p["title"], "d": p["date"], "c": ", ".join(p["categories"]), "u": p["url"]} for p in posts]
    write("posts-index.json", json.dumps(index, ensure_ascii=False, separators=(",", ":")))
    archive_js = """
<input type="search" id="q" placeholder="Search %d stories: try Hungary, golden visa, gold, Cayman">
<p class="meta" id="count"></p><ul class="results" id="r"></ul>
<script>
let data=[];const q=document.getElementById('q'),r=document.getElementById('r'),c=document.getElementById('count');
fetch('%s/posts-index.json').then(x=>x.json()).then(d=>{data=d;render('')});
function render(s){const hits=data.filter(p=>!s||(p.t+' '+p.c).toLowerCase().includes(s)).slice(0,200);
c.textContent=hits.length+' shown';r.innerHTML=hits.map(p=>'<li><span class="meta">'+p.d+'</span> <a href="'+p.u+'">'+p.t.replace(/</g,'&lt;')+'</a> <span class="meta">'+p.c+'</span></li>').join('')}
q.addEventListener('input',()=>render(q.value.trim().toLowerCase()));
</script>""" % (len(posts), BASE)
    write("archive/index.html", page("Archive and search", f'<main class="wrap"><h1>Archive</h1>{archive_js}</main>', canonical="/archive/"))

    # Homepage
    top_cats = defaultdict(int)
    for p in posts:
        for c in p["categories"]: top_cats[c] += 1
    chips = "".join(f'<a class="chip" href="{BASE}/categories/{slugify(n)}/">{esc(n)}</a>'
                    for n, _ in sorted(top_cats.items(), key=lambda kv: -kv[1])[:12])
    latest = "".join(card(p) for p in posts[:30])
    home = (f'<main class="wrap">{featured_html}'
            f'<p class="kicker">LATEST</p><div class="chips">{chips}</div>'
            f'<div class="grid">{latest}</div>'
            f'<p><a href="{BASE}/archive/">Search the full archive of {len(posts):,} stories</a></p></main>')
    write("index.html", page("Latest news", home, canonical="/"))
    write("404.html", page("Not found", f'<main class="wrap"><h1>Not found</h1><p><a href="{BASE}/">Back to The Wealth Wire</a></p></main>'))
    print(f"built {len(posts)} posts in {time.time()-t0:.1f}s -> {OUT}")

if __name__ == "__main__":
    main()
