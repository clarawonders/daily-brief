#!/usr/bin/env python3
"""把當天的資料檔套進固定版面，產生速覽頁、文字雲頁，並在首頁加上當天。
用法：python3 scripts/lite.py 當天.json [NotebookLM文字雲.json]
在網站根目錄執行；會寫出 YYYY-MM-DD.html、YYYY-MM-DD-wordcloud.html，並更新 index.html。"""
import datetime, html, json, pathlib, re, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
ST = {'查證': 'ok', '修正': 'fix', '待查': 'pd'}


def esc(x):
    return html.escape(str(x if x is not None else ''))


def rd(p):
    t = pathlib.Path(p).read_text(encoding='utf-8-sig')
    i = min([k for k in (t.find('['), t.find('{')) if k >= 0], default=0)
    return json.loads(t[i:max(t.rfind(']'), t.rfind('}')) + 1])


def ln(x):
    """文字轉 HTML，E01 這類編號自動連到事件"""
    return re.sub(r'\b(E\d\d)\b', r'<a href="#\1">\1</a>', esc(x))


def tag(c):
    return f'<i class="tg {ST.get(c, "pd")}">{esc(c)}</i>'


def pct(p):
    return ('+' if p > 0 else '−' if p < 0 else '') + f'{abs(p):.2f}%'


def get(row, i, default=''):
    return row[i] if len(row) > i and row[i] is not None else default


def build(D, words):
    d = D['d']
    day = datetime.date.fromisoformat(d)
    w = '週' + '一二三四五六日'[day.weekday()]
    we = day.weekday() > 4
    title = '週末整理' if we else '盤前決策儀表板'
    ev = D['ev']
    for i, e in enumerate(ev, 1):
        e['id'] = f'E{i:02d}'
        if e.get('c') not in ST:
            sys.exit(f"{e['id']} 的 c 必須是 查證／修正／待查")
        if e['c'] != '待查' and not e.get('src'):
            sys.exit(f"{e['id']} 標「{e['c']}」但沒有附來源 src；沒查過的請標 待查")
    n = {c: sum(e['c'] == c for e in ev) for c in ST}
    has = lambda k: bool(D.get(k))
    secs = []

    def sec(name, small, body):
        k = len(secs) + 1
        secs.append((name, f'<section id="s{k}"><h2><span><b>{k}</b> {name}</span><small>{esc(small)}</small></h2>\n{body}</section>'))

    # 催化事件
    b = ''
    for e in ev:
        b += f'<details class="ev" id="{e["id"]}"><summary><b>{e["id"]}</b><span>{esc(e["t"])}<small>{esc(e.get("s"))}</small></span>{tag(e["c"])}</summary><div class="body">'
        if e.get('f'):
            b += f'<p><span class="lb">{"原文" if e["c"] == "待查" else "事實"}</span>{ln(e["f"])}</p>'
        if e.get('v'):
            b += f'<p><span class="lb v">觀點</span>{ln(e["v"])}</p>'
        b += f'<p class="ck">查核：{ln(e.get("n") or "本次未查證，內容為原文說法。")}</p>'
        b += ''.join(f'<span class="chip k">{esc(z)}</span>' for z in e.get('st', [])) + '</div></details>\n'
    sec('催化事件', '點開看原因與查核', b)

    # 隔夜行情
    b = ''
    if has('us'):
        mx = max(abs(r[2]) for r in D['us']) or 1
        b += '<div class="gl"><span>◀ 下跌</span><span>0</span><span>上漲 ▶</span></div>'
        for r in D['us']:
            p = r[2]
            b += (f'<div class="tv {"p" if p >= 0 else "n"}"><i>·</i><span><b>{esc(r[0])}</b><small>{esc(r[1])}</small></span>'
                  f'<s><u style="width:{abs(p) / mx * 48:.1f}%"></u></s><b class="{"u" if p >= 0 else "g"}">{pct(p)}</b><em></em>'
                  + (f'<p>{ln(r[3])}</p>' if get(r, 3) else '') + '</div>\n')
    if has('tw'):
        b += '<h3>台股回顧</h3>' + ''.join(f'<div class="rk"><b>{esc(r[0])}</b>{ln(r[1])}</div>' for r in D['tw'])
    if b:
        sec('隔夜行情', D.get('usNote', ''), b)

    # X 風向
    if has('x'):
        mx = max(r[1] for r in D['x']) or 1
        b = ('<div class="x2"><div><h3>熱度與多空（提及帳號數）</h3><div class="lgd"><span><i style="background:var(--up)"></i>偏多</span>'
             '<span><i style="background:var(--mu)"></i>中性</span><span><i style="background:var(--dn)"></i>偏空</span></div>')
        for r in D['x']:
            b += (f'<div class="xh"><span>{esc(r[0])} <small>{ln(get(r, 5))}</small></span><span class="cnt"><b>{r[1]}</b>多 {r[2]}・中 {r[3]}・空 {r[4]}</span>'
                  f'<div class="sp" style="width:{r[1] / mx * 100:.0f}%"><i class="a" style="flex:{r[2]}"></i><i class="m" style="flex:{r[3]}"></i><i class="b" style="flex:{r[4]}"></i></div></div>\n')
        b += '</div><div><h3>X 上的說法 vs 本站查核</h3>'
        b += ''.join(f'<div class="xv"><span>{esc(r[0])}</span>{tag(r[1])}<p>{ln(get(r, 2))}</p></div>' for r in D.get('xq', [])) or '<p class="pad d">今天沒有另外對照，X 說法一律視為待查。</p>'
        sec('X 風向', 'Grok 整理｜反映熱度，不是查核', b + '</div></div>')

    # 個股
    if has('stk'):
        b = '<div class="fcs">' + ''.join(
            f'<div class="fc"><div class="hd"><b>{esc(r[0])}</b><code>{esc(r[1])}</code><small>{ln(get(r, 4))}</small></div>'
            f'<p><span class="cat">催化</span>　{ln(r[2])}</p>' + (f'<p class="ck">{ln(r[3])}</p>' if get(r, 3) else '') + '</div>\n' for r in D['stk']) + '</div>'
        sec('個股', f'{len(D["stk"])} 檔附催化劑', b)

    # 風險與意涵
    if has('risk') or has('imp'):
        b = '<div class="rs">'
        for r in D.get('risk', []):
            hi = r[1] == '高'
            b += (f'<div class="rc" style="--c:var(--{"up" if hi else "rose"})"><div class="hd"><b>{esc(r[0])}</b><i class="tg {"hi" if hi else "md"}">{esc(r[1])}</i></div>'
                  f'<div class="lv"><u style="width:{85 if hi else 60}%"></u></div><dl><dt>內容</dt><dd>{ln(r[2])}</dd>'
                  + (f'<dt>觸發</dt><dd>{ln(r[3])}</dd>' if get(r, 3) else '') + (f'<dt>影響</dt><dd>{ln(r[4])}</dd>' if get(r, 4) else '') + '</dl></div>\n')
        b += '</div>'
        if has('imp'):
            hd = [('有事實支撐', '當日已查證', 'sd'), ('原文推論的延伸', '沒有當日事實，或待查', 'mu'), ('風險較高', '急漲或說法被修正', 'rd')]
            b += '<h3>投資意涵（依證據強弱整理）</h3><div class="imp">' + ''.join(
                f'<div class="im" style="--c:var(--{c})"><h4>{t}<small>{s}</small></h4><ul>' + ''.join(f'<li>{ln(x)}</li>' for x in xs) + '</ul></div>'
                for (t, s, c), xs in zip(hd, D['imp']) if xs) + '</div>'
        sec('風險與意涵', '意涵整理自原文觀點，非建議', b)

    # 日程與查核
    col = {'查證': 'ac', '修正': 'rose', '待查': 'mu'}
    b = '<div class="q">' + ''.join(f'<span style="flex:{n[c]};background:var(--{col[c]})"></span>' for c in ST if n[c]) + '</div><div class="ql">'
    for c in ST:
        ids = '・'.join(e['id'] for e in ev if e['c'] == c)
        b += f'<span><b class="{ST[c]}">■</b> {c} {n[c]}{f"（{ids}）" if ids else ""}</span>'
    b += '</div>'
    if has('cal'):
        b += '<div class="tl">' + ''.join(f'<div{" class=hot" if get(r, 2) else ""}><b>{esc(r[0])}</b>{ln(r[1])}</div>' for r in D['cal']) + '</div>'
    sec('日程／查核', '', b)

    kpi = ''
    for r in D.get('kpi', []):
        p, v = get(r, 2, None), get(r, 1)
        cl = '' if p is None else 'u' if p >= 0 else 'g'
        kpi += f'<div><small>{esc(r[0])}</small><b class="{cl}">{esc(v or pct(p))}</b><em class="{cl}">{esc(get(r, 3))} {pct(p) if v and p is not None else ""}</em></div>'
    kpi += f'<div><small>查證／修正／待查</small><b>{n["查證"]}／{n["修正"]}／{n["待查"]}</b></div>'
    top = ('<div class="wk"><b>週末整理</b>台股、美股週末休市，本頁為下一個交易日開盤做準備。</div>' if we else '')
    top += (f'<div class="pad d" style="padding:0 4px">內容日期 {d.replace("-", "/")}（{w}）。{len(ev)} 則事件：查證 {n["查證"]}、修正 {n["修正"]}、待查 {n["待查"]}；'
            f'待查的沒有另外查證，內容為原文說法。{esc(D.get("note"))}</div>\n')
    top += f'<div class="thesis"><div class="ey">今日一句話（原文）</div><q>{esc(D["one"])}</q><ol>' + ''.join(f'<li>{ln(x)}</li>' for x in D.get('pts', [])) + '</ol></div>\n'
    top += f'<div class="kpi">{kpi}</div>\n'
    h = [x[1] for x in secs]
    main = top + (f'<div class="r1">{h[0]}\n{h[1]}</div>\n' + '\n'.join(h[2:]) if secs[1][0] == '隔夜行情' else '\n'.join(h))
    nav = ''.join(f'<a href="#s{i}"><b>{i}</b> {x[0]}</a>' for i, x in enumerate(secs, 1))
    if words is not None:
        nav += f'<a href="{d}-wordcloud.html"><b>＋</b> 文字雲 ↗</a>'
    src = [s for e in ev for s in e.get('src', []) if re.match(r'https?://', s[1])]
    srch = f'<details><summary>資料來源（{len(src)}）</summary><ul>' + ''.join(f'<li><a href="{esc(u)}" target="_blank" rel="noopener">{esc(t)}</a></li>' for t, u in src) + '</ul></details>' if src else ''
    summary = D.get('summary') or D['one']
    rep = dict(title=title, ds=d.replace('-', '/'), d=d, summary=esc(summary), nav=nav, main=main, src=srch)
    page = re.sub(r'\{\{(\w+)\}\}', lambda m: rep[m[1]], (ROOT / 'lite/brief.html').read_text(encoding='utf-8'))
    (ROOT / f'{d}.html').write_text(page, encoding='utf-8')
    out = [f'{d}.html']

    js = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c').replace('\u2028', '').replace('\u2029', '')
    if words is not None:
        words = words if isinstance(words, list) else words.get('words') or words.get('keywords') or words.get('data')
        words = [x for x in words if x.get('category') != 'X 熱議'] + [
            {'text': r[0], 'weight': min(87, 3 + 12 * r[1]), 'category': 'X 熱議', 'summary': f'X 上 {r[1]} 個帳號提到（多 {r[2]}・中 {r[3]}・空 {r[4]}），說法未查證。', 'source': 'Grok 整理'} for r in D.get('x', [])[:8]]
        note = dict(D.get('wc', {}))
        for r in D.get('x', [])[:8]:
            m = re.search(r'E\d\d', str(get(r, 5)))
            if m:
                note.setdefault(r[0], [m[0], '待查'])
        P = js({'d': d, 'words': words, 'ev': {e['id']: e['c'] for e in ev}, 'note': note})
        t = (ROOT / 'wordcloud.html').read_text(encoding='utf-8')
        t, k = re.subn(r'/\*PRE\*/null/\*END\*/', lambda m: P, t)
        assert k == 1, 'wordcloud.html 版面檔不對'
        t = t.replace('全球財經熱詞雲</title>', f'全球財經熱詞雲 · {d.replace("-", "/")}</title>')
        (ROOT / f'{d}-wordcloud.html').write_text(t, encoding='utf-8')
        out.append(f'{d}-wordcloud.html')

    # 首頁：只動當天這一筆
    ix = ROOT / 'index.html'
    t = ix.read_text(encoding='utf-8')
    mkt = []
    for r in D.get('kpi', [])[:5]:
        m = {'n': r[0]}
        if get(r, 1): m['v'] = r[1]
        if get(r, 2, None) is not None: m['p'] = r[2]
        if get(r, 3): m['x'] = r[3]
        mkt.append(m)
    E = dict(d=d, w=w, title='盤前決策儀表板', url=f'{d}.html', mkt=mkt, mktNote=D.get('usNote', ''), top=D.get('top') or [e['id'] for e in ev[:3]],
             extra=[{'t': '📊 全球財經熱詞雲', 'u': f'{d}-wordcloud.html'}] if words is not None else [], summary=summary,
             groups=[{'n': g[0], 's': g[1]} for g in D.get('groups', [])], focus=D.get('focus') or [f'{r[0]} {r[1]}' for r in D.get('stk', [])[:6]],
             events=[{'id': e['id'], 't': e.get('h') or e['t'], 'k': e.get('k') or e['id'], 'c': e['c']} for e in ev])
    i = t.index('const DAYS=[') + len('const DAYS=[')
    j = t.index('\n];', i)
    block = re.sub(r"\n\{\"?d\"?:['\"]" + d + r"['\"].*?(?=\n\{\"?d\"?:|\Z)", '', t[i:j], flags=re.S)
    ix.write_text(t[:i] + '\n' + js(E) + ',' + block.rstrip(',') + t[j:], encoding='utf-8')
    return out + ['index.html']


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    print('要上傳：', '、'.join(build(rd(sys.argv[1]), rd(sys.argv[2]) if len(sys.argv) > 2 else None)))
