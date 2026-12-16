"""銘柄辞書を見るための簡易静的サイトを dist/ に生成する。

    pip install -r site/requirements.txt
    python3 site/build.py           # → dist/index.html, dist/items/<code>/index.html
    python3 site/build.py --check   # スキーマ検証だけ(サイトは作らない)

読み込むのは items/ 以下だけで、リポジトリのファイル形式(item.yaml / snapshots/*.md)はそのまま使う。
"""

from __future__ import annotations

import datetime as dt
import html
import json
import re
import shutil
import sys
from pathlib import Path

import jsonschema
import markdown
import yaml

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "dist"
REPO_URL = "https://github.com/shinji0214/japan-stock-dictionary"
SITE_TITLE = "日本株 銘柄辞書"

e = html.escape


def load_snapshot(path: Path) -> tuple[dict, str]:
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if not m:
        sys.exit(f"フロントマターが読めません: {path.relative_to(ROOT)}")
    # 日付は文字列にそろえる(スキーマは format: date の文字列)
    fm = json.loads(json.dumps(yaml.safe_load(m.group(1)), default=str))
    return fm, m.group(2)


def load_items() -> list[dict]:
    item_schema = json.loads((ROOT / "schema/item.schema.json").read_text(encoding="utf-8"))
    snap_schema = json.loads((ROOT / "schema/snapshot.schema.json").read_text(encoding="utf-8"))
    items = []
    for item_file in sorted(ROOT.glob("items/*/item.yaml")):
        item = yaml.safe_load(item_file.read_text(encoding="utf-8"))
        try:
            jsonschema.validate(item, item_schema)
        except jsonschema.ValidationError as err:
            sys.exit(f"スキーマ違反: {item_file.relative_to(ROOT)}: {err.message}")
        if item["code"] != item_file.parent.name:
            sys.exit(f"ディレクトリ名と code が違います: {item_file.relative_to(ROOT)}")
        snaps = []
        for p in sorted(item_file.parent.glob("snapshots/*.md")):
            fm, body = load_snapshot(p)
            try:
                jsonschema.validate(fm, snap_schema)
            except jsonschema.ValidationError as err:
                sys.exit(f"スキーマ違反: {p.relative_to(ROOT)}: {err.message}")
            if str(fm["as_of"]) != p.stem:
                sys.exit(f"ファイル名と as_of が違います: {p.relative_to(ROOT)}")
            snaps.append({"id": p.stem, "fm": fm, "body": body, "path": p.relative_to(ROOT).as_posix()})
        if not snaps:
            sys.exit(f"スナップショットがありません: {item_file.parent.relative_to(ROOT)}")
        item["snapshots"] = snaps
        items.append(item)
    return items


def page(title: str, body: str, *, depth: int) -> str:
    base = "../" * depth
    built = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).strftime("%Y-%m-%d %H:%M")
    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>{e(title)}</title>
<link rel="stylesheet" href="{base}style.css">
</head>
<body>
<header class="site"><a href="{base}">{e(SITE_TITLE)}</a></header>
<main>
{body}
</main>
<footer class="site">公開資料をもとにした事実情報の整理です。投資助言ではありません。株価や売買の判断は載せていません。
 · 生成 {built} JST · <a href="{REPO_URL}">GitHub</a></footer>
</body>
</html>
"""


def tags_html(fm: dict, *, link: bool) -> str:
    tags = fm.get("tags", {})
    words = [tags.get("sector", "")] + list(tags.get("themes", []))
    out = []
    for i, w in enumerate(x for x in words if x):
        cls = "tag cloud" if i == 0 else "tag"
        if link:
            out.append(f'<button type="button" class="{cls}" data-tag="{e(w)}">{e(w)}</button>')
        else:
            out.append(f'<span class="{cls}">{e(w)}</span>')
    return f'<div class="tags">{"".join(out)}</div>'


def build_index(items: list[dict]) -> str:
    rows = []
    for it in items:
        latest = it["snapshots"][-1]
        fm = latest["fm"]
        words = [fm["tags"].get("sector", "")] + list(fm["tags"].get("themes", []))
        search = " ".join([it["code"], it["name"], it.get("name_en", ""), *words])
        rows.append(
            f'<tr data-search="{e(search.lower())}" data-tags="{e("|".join(words))}">'
            f'<td>{e(it["code"])}</td>'
            f'<td><a href="items/{e(it["code"])}/">{e(it["name"])}</a></td>'
            f'<td>{e(it["sector"])}</td>'
            f'<td>{e(fm["period"])}</td>'
            f'<td>{e(fm["accounting_standard"])}</td>'
            f'<td>{e(fm["confidence"])}</td>'
            f'<td>{tags_html(fm, link=True)}</td></tr>'
        )
    body = f"""<h1>{e(SITE_TITLE)}</h1>
<p class="meta">収録 {len(items)} 銘柄。各社の決算短信・有価証券報告書などの公開資料を出典つきでまとめています。</p>
<form class="search" onsubmit="return false">
  <label class="q">証券コード・社名・タグで絞り込み<input id="q" type="search" placeholder="例: 7203、ソニー、半導体"></label>
  <button type="button" id="clear">条件をクリア</button>
</form>
<table id="list">
<thead><tr><th>コード</th><th>社名</th><th>業種</th><th>最新の時点</th><th>会計基準</th><th>確度</th><th>タグ</th></tr></thead>
<tbody>
{"".join(rows)}
</tbody>
</table>
<p id="empty" class="note" hidden>条件に合う銘柄はありません。</p>
<script>
const q = document.getElementById("q");
const rows = [...document.querySelectorAll("#list tbody tr")];
function apply() {{
  const words = q.value.toLowerCase().split(/\\s+/).filter(Boolean);
  let shown = 0;
  for (const r of rows) {{
    const ok = words.every(w => r.dataset.search.includes(w));
    r.hidden = !ok; if (ok) shown++;
  }}
  document.getElementById("empty").hidden = shown > 0;
}}
q.addEventListener("input", apply);
document.getElementById("clear").onclick = () => {{ q.value = ""; apply(); }};
document.querySelectorAll("button.tag").forEach(b => b.onclick = () => {{ q.value = b.dataset.tag; apply(); }});
</script>
"""
    return page(SITE_TITLE, body, depth=0)


def build_item(it: dict) -> str:
    kv = [
        ("証券コード", it["code"]),
        ("社名", it["name"]),
        ("英文社名", it.get("name_en", "不明")),
        ("市場区分", it["market"]),
        ("業種(東証33業種)", it["sector"]),
        ("決算月", it["fiscal_year_end"]),
    ]
    ir = it.get("ir_url", "不明")
    ir_html = f'<a href="{e(ir)}">{e(ir)}</a>' if ir.startswith("http") else e(ir)
    kv_rows = "".join(f"<tr><th>{e(k)}</th><td>{e(str(v))}</td></tr>" for k, v in kv)
    kv_rows += f"<tr><th>IRページ</th><td>{ir_html}</td></tr>"
    if it.get("notes"):
        kv_rows += f"<tr><th>備考</th><td>{e(it['notes'])}</td></tr>"

    snaps = list(reversed(it["snapshots"]))  # 新しい順
    nav = " ".join(f'<a href="#s-{e(s["id"])}">{e(s["fm"]["period"])}</a>' for s in snaps)
    sections = []
    for s in snaps:
        fm = s["fm"]
        src = "".join(
            f'<li><a href="{e(x["url"])}">{e(x["title"])}</a> <span class="meta">(公開 {e(str(x["published"]))})</span></li>'
            for x in fm["sources"]
        )
        body_html = markdown.markdown(s["body"], extensions=["tables", "fenced_code"])
        sections.append(
            f'<section class="snapshot" id="s-{e(s["id"])}">'
            f'<h2><span class="year">{e(s["id"])}</span>{e(fm["period"])}</h2>'
            f'<p class="meta">会計基準 {e(fm["accounting_standard"])} · 確度 {e(fm["confidence"])} · '
            f'<a href="{REPO_URL}/blob/main/{e(s["path"])}">元の Markdown</a></p>'
            f'{tags_html(fm, link=False)}'
            f"<details open><summary>出典</summary><ul>{src}</ul></details>"
            f"{body_html}</section>"
        )
    body = f"""<p class="crumb"><a href="../../">一覧</a> › {e(it["code"])}</p>
<h1>{e(it["name"])}({e(it["code"])})</h1>
<table class="kv">{kv_rows}</table>
<nav class="years">時点: {nav}</nav>
{"".join(sections)}
"""
    return page(f"{it['name']}({it['code']}) | {SITE_TITLE}", body, depth=2)


def main() -> None:
    items = load_items()
    if "--check" in sys.argv:
        print(f"ok: {len(items)} 銘柄")
        return
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "items").mkdir(parents=True)
    shutil.copy(ROOT / "site/style.css", OUT / "style.css")
    (OUT / "index.html").write_text(build_index(items), encoding="utf-8")
    for it in items:
        d = OUT / "items" / it["code"]
        d.mkdir(parents=True)
        (d / "index.html").write_text(build_item(it), encoding="utf-8")
    print(f"dist/ に {len(items)} 銘柄のページを生成しました")


if __name__ == "__main__":
    main()
