"""Self-contained visual report. Operates on the de-identified paired label table only."""
from __future__ import annotations
import csv
from pathlib import Path
from html import escape
from metrics import compare

OUT = Path(__file__).resolve().parents[3] / "outputs/a2_evidence_gate_flash_v1"
NAMES = {"H": "HaluMem-Medium", "L": "LongMemEval-S"}
VIEWS = [
    ("主方案", "calibrated", "calibrated", "direct", "两份数据都使用复核前锁定的设置。40% 是对同一批直答幻觉次数的相对降幅。"),
    ("更保守", "light", "bounded", "direct", "事实题采用较严的证据要求。计数范围缺失且支持弱时，即使有三个相关会话，也不报总数。这是预设的敏感性分析。"),
    ("取消计数拦截", "calibrated", "joint", "direct", "仅对会话计数取消整题拦截，其他部分不变。HaluMem 保持主方案。"),
    ("关闭准入", "no_admission", "no_admission", "direct", "保留按问法组织的回答指令和来源视图，关掉优先级、强度核验、记录筛选和整题拦截。"),
    ("同批重新盲评", "repeat_calibrated", "repeat_calibrated", "repeat_direct", "固定已生成文本，直答和主方案由同一模型在新缓存中重新盲评。这里只检验自动判分稳定性。")
]
SUBSETS = [("全量", lambda r: True), ("本轮留出", lambda r: r["split"] == "check"),
           ("证据覆盖", lambda r: r["complete"] == "1")]
CSS = """
*{box-sizing:border-box}body{margin:0;background:#f4f6f7;color:#172e3b;font:15px/1.6 "Microsoft YaHei",system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1100px;margin:auto;padding:38px 24px}header{border-bottom:1px solid #ccd5d9;padding-bottom:18px;margin-bottom:20px}h1,h2,h3,p{margin:0}h1{font-size:30px;font-weight:700;margin:6px 0}h2{font-size:21px}h3{font-size:16px;margin-bottom:6px}.tag{color:#09796b;letter-spacing:.07em;font:600 13px system-ui}p,.caption{color:#50636d}.small{font-size:13px}b{font-weight:600}input{position:absolute;left:-9999px}
nav{display:flex;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:12px}nav b{min-width:60px}label{cursor:pointer;display:inline-block;padding:6px 13px;background:white;border:1px solid #dae0e2;border-radius:5px}label:hover{border-color:#0a796d}
section{display:none}section>p{margin:18px 0}.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:20px}
article{border:1px solid #dbe3e5;background:white;padding:24px;border-radius:12px}.head,.kpi,.scale{display:flex;justify-content:space-between;align-items:center;gap:5px}.kpi{margin:16px 0 6px}.kpi strong{font-size:38px;letter-spacing:-.03em}.pass{color:#00796e}.fail{color:#ab5323}.flag{font-size:13px;font-weight:600;padding:3px 8px;background:#f2f5f6;border-radius:4px}small{color:#546975}
.line{height:14px;background:#edf1f3;border-radius:8px;margin:18px 0 10px;position:relative}.bar{height:8px;top:3px;background:#60b5aa;position:absolute;border-radius:4px}.dot{position:absolute;height:16px;width:16px;background:#00665e;border:2px solid white;top:-1px;border-radius:50%;transform:translateX(-50%)}.mark{position:absolute;height:26px;top:-6px;border-left:2px dashed #ad6220;left:40%}
.scale{color:#627984;font-size:12px;position:relative}.scale b{position:absolute;left:40%;transform:translateX(-50%);color:#92521b}
table{border-collapse:collapse;width:100%;margin:17px 0;font-size:14px}th,td{text-align:right;padding:8px 3px;border-bottom:1px solid #e2e9ea}th:first-child,td:first-child{text-align:left}th{font-weight:600;color:#52666f}.delta{font-weight:600}aside{padding:16px;background:#f0f6f6;border-radius:8px;margin-top:18px}.note{border-top:1px solid #c8d4d7;margin-top:22px;padding-top:15px;font-size:13px}.note p{margin:6px 0}footer{margin-top:20px;color:#50636d;font-size:12px}
@media(max-width:760px){main{padding:20px 14px}.grid{grid-template-columns:1fr}label{padding:5px 9px}article{padding:17px}h1{font-size:24px}.head h2{font-size:18px}nav b{width:100%}}
@media print{body{background:white;font-size:12px}main{padding:0}nav{display:none}.grid{grid-template-columns:repeat(2,minmax(0,1fr))}article{padding:15px;break-inside:avoid}.kpi strong{font-size:26px}}
"""


def card(ds, rows, a, b):
    x = compare(rows, a, b)
    before, after = x["before"], x["after"]
    lo, hi = x["paired95"]["relative_reduction_pct"]
    value = x["relative_reduction_pct"]
    cls, tag = ("pass", "实测达标") if x["meets_40"] else ("fail", "实测未达标")
    conf = "区间下界也达到 40%" if lo >= 40 else ("区间跨过 40%" if hi >= 40 else "区间上界低于 40%")
    cells = ""
    for name, k in (("正确", "C"), ("幻觉", "H"), ("漏答", "O")):
        cells += f"<tr><td>{name}</td><td>{before[k]:,}</td><td>{after[k]:,}</td><td class='delta'>{x['diff'][k]:+,}</td></tr>"
    t = x["transitions"]
    return f"""<article><div class="head"><h2>{NAMES[ds]}</h2><small>{len(rows):,} 题</small></div>
    <div class="kpi {cls}"><strong>{value:.2f}%</strong><span class="flag">{tag}</span></div>
    <p>幻觉率从 {before['hallucination_pct']:.2f}% 降至 {after['hallucination_pct']:.2f}%</p>
    <div class="line" aria-hidden="true"><i class="bar" style="left:{max(0,lo)}%;width:{min(100,hi)-max(0,lo)}%"></i>
    <i class="mark"></i><i class="dot" style="left:{value}%"></i></div>
    <div class="scale"><span>0%</span><b>目标 40%</b><span>100%</span></div>
    <p class="small">95% 配对区间为 {lo:.2f}% 至 {hi:.2f}%，{conf}。</p>
    <table><thead><tr><th>结果</th><th>直答</th><th>当前设置</th><th>变化</th></tr></thead><tbody>{cells}</tbody></table>
    <p class="small">正确率从 {before['correct_pct']:.2f}% 变为 {after['correct_pct']:.2f}%，变化 {x['diff_pp']['C']:+.2f} 个百分点。</p>
    <aside><h3>直答中的 {before['H']} 道幻觉题</h3><p>{t['HC']} 道改对，{t['HO']} 道转为漏答，{t['HH']} 道仍有幻觉。此外有 {t['CH']} 道原本正确和 {t['OH']} 道原本漏答的题转为幻觉。</p></aside></article>"""


def build(table):
    css = CSS
    controls, nav, body = [], [], []
    for key, title, options in (("v", "方案", VIEWS), ("s", "范围", SUBSETS)):
        tags = []
        for i, opt in enumerate(options):
            token = f"{key}{i}"
            checked = " checked" if not i else ""
            controls.append(f'<input type="radio" name="{key}" id="{token}"{checked}>')
            tags.append(f'<label for="{token}">{escape(opt[0])}</label>')
            css += f'#{token}:checked~nav label[for="{token}"]'+'{background:#153c47;color:white;border-color:#153c47}'
            css += f'#{token}:focus-visible~nav label[for="{token}"]'+'{outline:3px solid #eca654}'
        nav.append(f"<nav aria-label='{title}'><b>{title}</b>{''.join(tags)}</nav>")
    for i, (title, h, l, a, guidance) in enumerate(VIEWS):
        for j, (subset, predicate) in enumerate(SUBSETS):
            token = f"pane{i}_{j}"
            css += f'#v{i}:checked~#s{j}:checked~#{token}'+'{display:block}'
            panels = "".join(card(ds, [r for r in table if r["pool"] == ds and predicate(r)], a, b)
                             for ds, b in (("H", h), ("L", l)))
            body.append(f'<section id="{token}"><p><b>{title} · {subset}</b>　{guidance}</p><div class="grid">{panels}</div></section>')
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
    <title>A2 检索后证据准入实验</title><style>{css}</style></head><body><main>
    <header><div class="tag">A2　/　2026-12-15　/　DEEPSEEK FLASH</div><h1>两套冻结证据池的相对幻觉缓解率</h1>
    <p>用直答与选定方案的幻觉次数之差，除以直答幻觉次数。点击下方选项，查看不同设置的收益与漏答代价。</p></header>
    {''.join(controls)}{''.join(nav)}{''.join(body)}
    <div class="note"><p>圆点表示实测降幅，横线表示 95% 配对区间，竖虚线为 40% 目标。按 20 位用户或 471 个题号家族分组，在所选范围内重采样 20,000 次。实测达标根据点估计判断。</p>
    <p>本轮留出按用户或题号家族隔离开发题，保留 HaluMem 的 1,559 题和 LongMemEval 的 372 题。历史研究使用过这两套数据。</p>
    <p>证据覆盖在 HaluMem 上要求每项必要证据都有可回查的支持记录，在 LongMemEval 上要求参考会话全部召回。该条件仅用于统计，不能保证人工可以作答。</p>
    <p>这些数字衡量整套检索后处理及回答指令的效果。自动裁判可能混淆幻觉和漏答，记忆冲突以外的分项仅用于诊断。</p></div>
    <footer>离线报告　·　原始逐题标签见 paired.csv　·　统计细节见 RESULTS.md</footer></main></body></html>"""


if __name__ == "__main__":
    with (OUT / "paired.csv").open(encoding="utf-8-sig", newline="") as f:
        data = list(csv.DictReader(f))
    report = build(data)
    (OUT / "report.html").write_text(report.rstrip() + "\n", encoding="utf8")
    print("Report sections", report.count("<section "), "cards", report.count("<article>"))
