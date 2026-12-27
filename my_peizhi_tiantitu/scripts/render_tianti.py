#!/usr/bin/env python3
"""配置天梯图渲染器：JSON -> 单页海报 HTML -> PNG

用法：
    python3 render_tianti.py data.json -o tianti.png
    python3 render_tianti.py data.json -o tianti.png --html tianti.html
    python3 render_tianti.py data.json -o tianti.png --scale 3

画布 1080x1527（1:1.414，A4 竖版比例）固定不缩放，默认 2 倍导出。
版式基准：蔚来官方「一图看懂 全版本配置差异」海报；坐标见 references/style-spec.md。
"""
import argparse
import base64
import json
import mimetypes
import os
import sys
from pathlib import Path

W, H = 1080, 1527
BASE_DIR = Path(".")
PAD = 36
GAP = 11

FONT = "'Microsoft YaHei','PingFang SC','Noto Sans CJK SC','Source Han Sans SC',sans-serif"
RED = "#C8161D"


def data_uri(path: str) -> str:
    if not path:
        return ""
    cands = [Path(path).expanduser()]
    if not Path(path).is_absolute():
        # 图片路径以数据文件所在目录、或技能根目录（references 的上一级）为基准
        cands = [BASE_DIR / path, BASE_DIR.parent / path]
    p = next((c for c in cands if c.exists()), None)
    if p is None:
        raise FileNotFoundError(f"图片不存在：{path}（已尝试 {[str(c) for c in cands]}）")
    mime = mimetypes.guess_type(str(p))[0] or "image/png"
    return f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode()


def wan(v):
    if isinstance(v, str):
        return v
    s = f"{float(v):.2f}".rstrip("0").rstrip(".")
    return s


def line_html(item):
    if isinstance(item, dict):
        text = item.get("text", "")
        tag = item.get("tag")
        badge = f'<span class="tag">{tag}</span>' if tag else ""
        return f"<div class=\"ln\">{text}{badge}</div>"
    return f'<div class="ln">{item}</div>'


def build_html(d: dict) -> str:
    m = d["meta"]
    dims = d.get("dimensions", {})
    tagline = " ".join(m.get("tagline", []))
    hero = data_uri(m["hero_image"]) if m.get("hero_image") else ""
    hero_color = m.get("hero_color", "")
    hero_new = '<span class="new">NEW</span>' if m.get("hero_is_new") else ""

    colors = d.get("colors", [])
    color_cells = []
    for c in colors:
        thumb = data_uri(c["thumb"]) if c.get("thumb") else ""
        if thumb:
            img = f'<img class="thumb" src="{thumb}">'
        else:
            hx = c.get("hex", "#B9B4AC")
            img = f'<div class="thumb blank" style="background:linear-gradient(150deg,{hx} 0%,{hx} 55%,rgba(0,0,0,.10) 100%)"></div>'
        badge = '<span class="new">NEW</span>' if c.get("is_new") else ""
        color_cells.append(
            f'<div class="color">{img}<div class="cname"><i style="background:{c.get("hex","#ccc")}"></i>'
            f'{c["name"]}{badge}</div></div>'
        )

    dim_groups = []
    for key, label in (("length", "车长"), ("width", "车宽"), ("height", "车高"), ("wheelbase", "轴距")):
        if dims.get(key):
            dim_groups.append(f'<div class="dim"><b>{dims[key]}</b><span>{label}</span></div>')
    dims_html = "".join(dim_groups)

    cols = []
    for v in d["versions"]:
        blocks = []
        for b in v.get("blocks", []):
            kind = b.get("kind", "core")
            lines = "".join(line_html(x) for x in b.get("lines", []))
            blocks.append(f'<div class="blk {kind}">{lines}</div>')
        price = wan(v["price"])
        baas = wan(v.get("baas", "")) if v.get("baas") not in (None, "") else ""
        second = (
            f'<div class="pv"><div class="pn"><b>{baas}</b><i>万</i></div>'
            f'<div class="pl">{v.get("baas_label","电池租用版")}</div></div>'
        ) if baas else ""
        split = '<div class="split"></div>' if second else ""
        cols.append(f"""
      <div class="col">
        <div class="prices">
          <div class="pv"><div class="pn"><b>{price}</b><i>万</i></div><div class="pl">{v.get("price_label","整车购买版")}</div></div>
          {split}{second}
        </div>
        <div class="vname">{v["name"]}</div>
        <div class="card">{''.join(blocks)}</div>
      </div>""")

    note = f'<div class="note">{m["note"]}</div>' if m.get("note") else ""
    footer = m.get("footer", "")
    foot = f'<div class="foot">＊{footer}</div>' if footer else ""

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>{m['brand']} {m['model']} 配置天梯图</title>
<style>
  * {{ margin:0; padding:0; box-sizing:border-box; -webkit-font-smoothing:antialiased; }}
  html,body {{ width:{W}px; background:#F7F6F4; font-family:{FONT}; color:#141414; }}
  .page {{ position:relative; width:{W}px; height:{H}px; overflow:hidden;
           padding:0 {PAD}px;
           display:flex; flex-direction:column;
           background:radial-gradient(120% 60% at 78% 8%, #FFFFFF 0%, #F7F6F4 62%); }}
  .hero {{ position:absolute; right:22px; top:18px; width:576px; opacity:.98; }}
  .hero img {{ width:100%; display:block; }}
  .herocolor {{ position:absolute; right:96px; top:146px; font-size:13px; color:#5C5751; display:flex; align-items:center; gap:7px; }}
  .herocolor i {{ width:13px; height:13px; border-radius:50%; background:linear-gradient(145deg,#E7C9A8,#B98F63); display:inline-block; }}
  .new {{ color:{RED}; font-size:11px; letter-spacing:.12em; margin-left:5px; font-weight:700; }}
  .headline {{ font-size:76px; font-weight:800; letter-spacing:.40em; margin-top:68px; line-height:1.0; }}
  .tagline {{ font-size:42px; font-weight:600; letter-spacing:.24em; margin-top:19px; color:#1A1A1A; line-height:1.1; }}
  .model {{ font-size:78px; font-weight:800; letter-spacing:.01em; margin-top:10px; line-height:1.0; }}
  .model small {{ font-size:28px; font-weight:700; letter-spacing:.08em; margin:0 6px; }}
  .rule {{ width:425px; height:5px; margin-top:18px; background:linear-gradient(90deg,#141414 0 74%,{RED} 74% 100%); }}
  .subrow {{ display:flex; align-items:flex-end; justify-content:space-between; margin-top:9px; }}
  .subhead {{ font-size:52px; font-weight:800; letter-spacing:.14em; line-height:1.05; }}
  .dims {{ display:flex; align-items:flex-end; gap:19px; }}
  .dims .bar {{ width:8px; height:42px; background:{RED}; margin-right:2px; }}
  .dim {{ text-align:left; }}
  .dim b {{ font-size:36px; font-weight:700; letter-spacing:.01em; line-height:1.05; }}
  .dim span {{ display:block; font-size:17px; color:#6E6963; margin-top:2px; letter-spacing:.06em; }}
  .unit {{ font-size:16px; color:#6E6963; margin-left:2px; }}
  .colorswrap {{ margin-top:28px; margin-left:-6px; width:448px; }}
  .colors {{ display:grid; grid-template-columns:repeat(3, 1fr); gap:6px 12px; }}
  .color {{ display:flex; flex-direction:column; }}
  .thumb {{ width:100%; height:60px; object-fit:contain; }}
  .thumb.blank {{ border-radius:9px; box-shadow:inset 0 0 0 1px rgba(0,0,0,.06); }}
  .cname {{ font-size:16px; color:#3B3833; display:flex; align-items:center; gap:6px; margin-top:3px; }}
  .cname i {{ width:9px; height:9px; border-radius:50%; border:1px solid rgba(0,0,0,.12); }}
  .note {{ font-size:18.5px; color:#2E2B27; margin-top:12px; letter-spacing:.01em; white-space:nowrap; }}
  .versions {{ position:absolute; left:16px; right:25px; bottom:17px; display:flex; align-items:flex-end; gap:11px; }}
  .col {{ flex:1; display:flex; flex-direction:column; min-width:0; }}
  .prices {{ display:flex; align-items:center; justify-content:center; gap:16px; }}
  .pv {{ text-align:center; }}
  .pn b {{ font-size:50px; font-weight:800; letter-spacing:-.01em; line-height:1.0; }}
  .pn {{ white-space:nowrap; }}
  .pn i {{ font-size:21px; font-weight:700; font-style:normal; margin-left:4px; }}
  .pl {{ font-size:23px; color:#5B5650; margin-top:4px; letter-spacing:.04em; }}
  .split {{ width:1px; height:56px; background:#C7C2BB; }}
  .vname {{ text-align:center; font-size:30px; font-weight:800; letter-spacing:.03em; margin:6px 0 10px; }}
  .card {{ border-radius:20px; overflow:hidden; display:flex; flex-direction:column; gap:3px; background:#1B1512;
           box-shadow:0 6px 18px rgba(30,22,16,.10); }}
  .blk {{ text-align:center; padding:15px 6px; letter-spacing:.01em; }}
  .blk.exclusive {{ background:linear-gradient(180deg,#FCE6D2,#F7D3B2); color:#3A2718; font-size:15.6px; font-weight:600; line-height:1.6; }}
  .blk.drive {{ background:linear-gradient(180deg,#F0A055,#DD7C2A); color:#2C1806; font-size:18px; font-weight:800; line-height:1.54; }}
  .blk.core {{ background:linear-gradient(180deg,#714B44,#4A3733); color:#fff; font-size:17px; line-height:1.58; }}
  .blk.core .ln:first-child {{ font-weight:700; }}
  .blk.comfort {{ background:linear-gradient(180deg,#262524,#121212); color:#FAF8F5; font-size:17px; line-height:1.58; }}
  .ln {{ white-space:nowrap; overflow:hidden; text-overflow:clip; }}
  .tag {{ display:inline-block; background:#F2A33F; color:#3B2405; font-size:12.5px; font-weight:700;
          border-radius:10px; padding:0 7px; margin-left:5px; vertical-align:2px; letter-spacing:.04em; }}
  .foot {{ position:absolute; left:0; right:0; bottom:2px; text-align:center; font-size:14px; color:#8A857F; letter-spacing:.03em; }}
</style></head>
<body><div class="page">
  <div class="hero">{('<img src="' + hero + '">') if hero else ''}</div>
  {('<div class="herocolor"><i></i>' + hero_color + hero_new + '</div>') if (hero_color and m.get('hero_color_overlay', False)) else ''}
  <div class="headline">{m.get('headline','一图看懂')}</div>
  <div class="tagline">{tagline}</div>
  <div class="model">{m['brand']}<small>{m.get('model_prefix','全新')}</small>{m['model'].replace('全新','').strip()}</div>
  <div class="rule"></div>
  <div class="subrow">
    <div class="subhead">{m.get('subhead','全版本 配置差异')}</div>
    <div class="dims"><div class="bar"></div>{dims_html}<span class="unit">(mm)</span></div>
  </div>
  <div class="colorswrap">
    <div class="colors">{''.join(color_cells)}</div>
  </div>
  {note}
  <div class="versions">{''.join(cols)}</div>
  {foot}
</div></body></html>"""


def render_png(html_path: str, png_path: str, scale: int = 2):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        kwargs = {"viewport": {"width": W, "height": H}, "device_scale_factor": scale}
        try:
            browser = p.chromium.launch(executable_path="/usr/local/bin/chromium", args=["--no-sandbox"])
        except Exception:
            browser = p.chromium.launch(args=["--no-sandbox"])
        page = browser.new_page(**kwargs)
        page.goto("file://" + os.path.abspath(html_path))
        page.wait_for_timeout(400)
        info = page.evaluate(
            """() => {
              // 同色段等高：同一颜色(kind)在三个版型里取自然高度最大值，统一段高并垂直居中
              for (const kind of ['exclusive', 'drive', 'core', 'comfort']) {
                const els = [...document.querySelectorAll('.blk.' + kind)];
                if (els.length < 2) continue;
                els.forEach(e => { e.style.height = ''; e.style.display = ''; e.style.justifyContent = ''; });
                const hmax = Math.ceil(Math.max(...els.map(e => e.getBoundingClientRect().height)));
                els.forEach(e => { e.style.height = hmax + 'px'; e.style.display = 'flex';
                                   e.style.flexDirection = 'column'; e.style.justifyContent = 'center'; });
              }
              const rect = e => { const b = e.getBoundingClientRect();
                return {l:Math.round(b.left), t:Math.round(b.top), r:Math.round(b.right), b:Math.round(b.bottom)}; };
              const q = s => { const e = document.querySelector(s); return e ? rect(e) : null; };
              const cols = [...document.querySelectorAll('.versions .col')].map(c => {
                const card = c.querySelector('.card').getBoundingClientRect();
                return {col: rect(c), card: [Math.round(card.top), Math.round(card.bottom)]};
              });
              const tr = e => { const range = document.createRange(); range.selectNodeContents(e);
                const bs = [...range.getClientRects()]; if (!bs.length) return rect(e);
                return {l:Math.round(Math.min(...bs.map(b=>b.left))), t:Math.round(Math.min(...bs.map(b=>b.top))),
                        r:Math.round(Math.max(...bs.map(b=>b.right))), b:Math.round(Math.max(...bs.map(b=>b.bottom)))}; };
              const tq = s => { const e = document.querySelector(s); return e ? tr(e) : null; };
              const zones = {hero:'.hero img', subrow:'.subrow', colors:'.colorswrap', note:'.note'};
              const hits = [];
              for (const c of cols) for (const [k, sel] of Object.entries(zones)) {
                const r = (sel === '.note') ? tq(sel) : q(sel); if (!r) continue;
                const v = c.col;
                if (r.l < v.r && r.r > v.l && r.t < v.b && r.b > v.t) hits.push(k + '×col');
              }
              const over = [...document.querySelectorAll('.ln')].filter(e => e.scrollWidth > e.clientWidth + 1)
                            .map(e => e.textContent.slice(0, 24));
              return {cols, hits, over};
            }"""
        )
        page.wait_for_timeout(120)
        page.screenshot(path=png_path)
        browser.close()
    for i, c in enumerate(info["cols"], 1):
        print(f"col{i} card_top={c['card'][0]} card_bottom={c['card'][1]} col_top={c['col']['t']}")
    if info.get("hits"):
        print(f"WARN: 配置区与 {info['hits']} 重叠，请缩短上半部分或减少配置条目", file=sys.stderr)
    if info.get("over"):
        print(f"WARN: {len(info['over'])} 行文字溢出被裁: {info['over'][:5]}", file=sys.stderr)
    return png_path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data")
    ap.add_argument("-o", "--out", required=True, help="输出 PNG 路径")
    ap.add_argument("--html", help="同时保存 HTML 路径")
    ap.add_argument("--scale", type=int, default=2)
    a = ap.parse_args()

    data_path = Path(a.data).resolve()
    d = json.loads(data_path.read_text(encoding="utf-8"))
    global BASE_DIR
    BASE_DIR = data_path.parent  # 图片路径以数据文件所在目录或其上一级（技能根目录）为基准

    html = build_html(d)
    html_path = a.html or str(Path(a.out).with_suffix(".html"))
    Path(html_path).write_text(html, encoding="utf-8")
    png = render_png(html_path, a.out, a.scale)
    print(f"OK {png}")


if __name__ == "__main__":
    main()
