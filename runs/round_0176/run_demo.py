"""Run the fixed test examples and save the graph, not a benchmark score."""

import json
from copy import deepcopy

from replay import HERE, query, read


def example(num=1):
    r = read("example.json")
    r["items"][1]["parts"][0]["ref"] = f"case-{num}.png"
    return r


def inputs():
    for i, name in enumerate(["原始铭牌", "交换铭牌", "铭牌空白", "重复编号"], 1):
        yield name, example(i)
    for num in (1, 2):
        r = example(num)
        r["items"][0]["parts"][1]["body"] = "P1 中 A17 的机身主色为绿色。"
        yield "保持颜色冲突，" + ("原图" if num == 1 else "交换铭牌"), r
    for num in (1, 2):
        r = example(num)
        r["items"][0]["parts"].pop()
        yield "移除文字中的颜色，" + ("原图" if num == 1 else "交换铭牌"), r
    r = example()
    r["items"][0]["parts"][0]["body"][0]["mass"] = "20000 g"
    yield "换算重量单位", r
    r = example()
    r["items"][0]["parts"][1]["body"] = "P1 中 A17 的出厂涂装为蓝色。"
    yield "属性改为出厂涂装", r
    r = example()
    r["items"][0]["scope"]["event"] = "different-acceptance"
    yield "称重记录属于其他批次", r
    r = example()
    r["items"][0]["parts"][0].update(kind="kv", body={"B08": "12 kg", "A17": "20 kg"})
    yield "键值对", r
    r = example()
    r["items"][0]["parts"][0].update(
        kind="graph",
        body=[
            {"s": "B08", "p": "mass", "o": "12000 g"},
            {"s": "A17", "p": "实测重量", "o": "20 kg"},
        ],
    )
    yield "已有图谱的边列表", r
    r = example()
    r["items"][0]["parts"][0]["body"].append({"id": "A17", "mass": "18 kg"})
    yield "同一称重项出现两个数值", r
    r = example()
    r["items"][1]["parts"][0].update(kind="vector", ref="not-resolved")
    yield "只有图像向量", r


def without_roots(r, roots):
    v = deepcopy(r)
    for itm in v["items"]:
        itm["parts"] = [
            part for part in itm["parts"] if set(part["roots"]).isdisjoint(roots)
        ]
    v["items"] = [it for it in v["items"] if it["parts"]]
    return v


def controls(r):
    # The color description shares the root P1. Remove it together with the image.
    return {
        title: query(without_roots(r, roots))["answer"]
        for title, roots in [
            ("remove_image_and_derivatives", {"P1"}),
            ("remove_scale", {"T1/scale"}),
        ]
    }


def flat_oracle(result):
    """Information-preserving serialization control for the two intact 20 kg cases only."""
    img = result["vision"]
    if img is None or len(img["bodies"]) != 2:
        return None
    rows = [
        (p["label"], b["side"], b["color"])
        for p in img["plates"]
        for b in img["bodies"]
        if p["owner"] == b["region"]
    ]
    ids = [row[0] for row in rows]
    if len(rows) != 2 or len(set(ids)) != 2:
        return None
    mass = [
        v["entity"]
        for v in result["observations"].values()
        if v["key"] == "mass_kg" and v["value"] == 20
    ]
    ok = [{"side": s, "color": c} for k, s, c in rows if k in mass]
    return ok[0] if len(ok) == 1 else None


def replay():
    rows = []
    for name, request in inputs():
        res = query(request)
        summary = dict(
            name=name,
            **{k: res[k] for k in ["answer", "bindings", "conflicts", "missing"]},
        )
        if len(rows) < 4:
            summary["vision"] = res["vision"]
            summary.update(controls(request))
            summary["without_color"] = query(request, use_color=False)["answer"]
        if len(rows) < 2:
            summary["flat_same_bindings"] = flat_oracle(res)
        if not rows:
            save("example_graph.json", res)
        print(name, summary["answer"], len(summary["conflicts"]))
        rows.append(summary)
    save("replay.json", rows)
    template = (HERE / "viewer.html.in").read_text(encoding="utf-8")
    data = json.dumps(rows[:4], ensure_ascii=False).replace("<", r"\u003c")
    (HERE / "demo.html").write_text(
        template.replace("__REPLAY__", data), encoding="utf-8"
    )
    return rows


def save(name, obj):
    (HERE / name).write_text(
        json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    replay()
