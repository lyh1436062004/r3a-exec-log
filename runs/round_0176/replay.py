"""A small, read-only graph replay for the single illustrated question."""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from decimal import Decimal
from itertools import combinations
from pathlib import Path

import networkx as nx
from jsonschema import Draft202012Validator, FormatChecker

from vision import inspect_image

HERE = Path(__file__).resolve().parent


def read(name):
    return json.loads((HERE / name).read_text(encoding="utf-8"))


validator = Draft202012Validator(
    read("input.schema.json"), format_checker=FormatChecker()
)
mass_re = re.compile(r"([0-9]+(?:\.[0-9]+)?)\s*(kg|g|千克|克)", re.IGNORECASE)
color_re = re.compile(
    r"([A-Za-z0-9]+) 中 ([A-Z]\d{2}) 的(机身主色|出厂涂装)为(红色|蓝色|绿色)。?"
)
id_re = re.compile(r"[A-Z]\d{2}")
Q = re.compile(
    r"验收照中，重\s*(\d+(?:\.\d+)?)\s*(kg|g|千克|克)\s*的机器人在哪一侧，机身呈什么颜色？",
    re.IGNORECASE,
)


def kg(raw):
    m = mass_re.fullmatch(str(raw).strip())
    if not m:
        raise ValueError("Mass with an explicit unit required")
    return Decimal(m[1]) / (1000 if m[2].lower() in ("g", "克") else 1)


def exactly_one(values):
    values = list(values)
    return values[0] if len(values) == 1 else None


def unique_value(values):
    values = list(values)
    return (
        values[0] if values and None not in values and len(set(values)) == 1 else None
    )


def graph_of(request, *, use_color=True):
    validator.validate(request)
    g = nx.DiGraph()
    bundle = {}
    q = request["scope"]

    def claim(origin, entity, key, value, selector, direct, **extras):
        i = f"obs{len(bundle) + 1}"
        data = dict(
            origin=origin,
            entity=entity,
            key=key,
            value=value,
            selector=selector,
            direct=direct,
            **extras,
        )
        bundle[i] = data
        g.add_node(i, kind="observation", selector=selector, direct=direct)
        for role, target in [
            ("source", origin),
            ("subject", "entity/" + entity),
            ("property", "attribute/" + key),
            ("value", "value/" + key + "/" + str(value)),
            ("event", "event/" + q["event"]),
        ]:
            if target not in g:
                g.add_node(target, kind=role)
            g.add_edge(i, target, role=role)
        if key in ("photo_color", "side"):
            g.add_edge(i, "asset/" + q["asset"], role="context")
        return i

    media, unresolved, seen = [], [], set()
    if any(q.get(k) for k in ("context", "valid_from", "valid_to")):
        raise ValueError("This replay only handles single-event scopes")
    for it in request["items"]:
        nid = (it["source"], it["id"])
        if nid in seen:
            raise ValueError("Duplicate source and record ID")
        seen.add(nid)
        for part in it["parts"]:
            # A JSON tuple keeps source IDs separate even when they contain slashes.
            src = json.dumps(
                [*nid, part["id"]], ensure_ascii=False, separators=(",", ":")
            )
            if src in g:
                raise ValueError("Duplicate part ID")
            scope = part.get("scope", it["scope"])
            kind = part["kind"]
            g.add_node(src, kind="part", format=kind, scope=scope, ref=part.get("ref"))
            for root in part["roots"]:
                g.add_node("root/" + root, kind="provenance")
                g.add_edge(src, "root/" + root, role="derived_from")
            if (
                not q.get("event")
                or not q.get("asset")
                or any(scope.get(k) != q[k] for k in ("namespace", "event"))
            ):
                unresolved.append([src, "批次或编号范围不匹配，或适用事件缺失"])
                continue
            # This replay has event IDs, not an arbitrary temporal reasoner.
            if any(
                scope.get(k) or q.get(k) for k in ("valid_from", "valid_to", "context")
            ):
                unresolved.append([src, "示例不推理额外的时间区间或情境"])
                continue
            if scope.get("asset") not in (None, q["asset"]):
                unresolved.append([src, "照片标识不符"])
                continue
            body = part.get("body")
            if kind in ("table", "kv", "graph") and body is not None:
                if kind == "table" and isinstance(body, list):
                    rows = [
                        (r.get("id"), r.get("mass"), f"/{j}/mass")
                        for j, r in enumerate(body)
                        if isinstance(r, dict)
                    ]
                elif kind == "kv" and isinstance(body, dict):
                    rows = [(k, v, "/" + str(k)) for k, v in body.items()]
                elif kind == "graph" and isinstance(body, list):
                    rows = [
                        (r.get("s"), r.get("o"), f"/{j}/o")
                        for j, r in enumerate(body)
                        if isinstance(r, dict) and r.get("p") in ("mass", "实测重量")
                    ]
                else:
                    rows = []
                if not rows:
                    unresolved.append([src, "没有支持的字段"])
                for e, v, path in rows:
                    try:
                        if not isinstance(e, str) or not id_re.fullmatch(e):
                            raise ValueError("Unknown identifier")
                        claim(
                            src,
                            e,
                            "mass_kg",
                            float(kg(v)),
                            {"path": path},
                            True,
                            raw=v,
                        )
                    except (ValueError, TypeError):
                        unresolved.append([src, "不支持的编号或重量单位"])
            elif kind in ("text", "caption", "summary") and isinstance(body, str):
                match = color_re.fullmatch(body.strip())
                if (
                    match
                    and match[1] == q["asset"]
                    and scope.get("asset") == q["asset"]
                ):
                    key = "photo_color" if match[3] == "机身主色" else "factory_color"
                    claim(
                        src,
                        match[2],
                        key,
                        match[4],
                        {
                            "span": [
                                body.index(match[4]),
                                body.index(match[4]) + len(match[4]),
                            ]
                        },
                        False,
                    )
                else:
                    unresolved.append([src, "描述无法对齐到本图或超出示例语法"])
            elif (
                kind == "image" and scope.get("asset") == q["asset"] and part.get("ref")
            ):
                try:
                    media.append((src, inspect_image(part["ref"], use_color=use_color)))
                except (ValueError, FileNotFoundError):
                    unresolved.append([src, "无可读的已授权原图"])
            else:
                unresolved.append([src, "缺少原件或本示例未实现该适配器"])

    raw = exactly_one(media)
    if raw is not None:
        src, image = raw
        owners = Counter(plate["owner"] for plate in image["plates"] if plate["owner"])
        labels = Counter(plate["label"] for plate in image["plates"])
        for b in image["bodies"]:
            r = "region/" + b["region"]
            g.add_node(r, kind="region", xywh=b["xywh"])
            g.add_edge(r, src, role="part_of")
        for j, plate in enumerate(image["plates"]):
            node = "plate/" + str(j)
            ident = plate["label"]
            g.add_node(node, kind="mention", **plate)
            g.add_edge(node, src, role="part_of")
            if not plate["owner"] or labels[ident] != 1 or owners[plate["owner"]] != 1:
                unresolved.append([src, "铭牌归属或编号不唯一"])
                continue
            b = next(b for b in image["bodies"] if b["region"] == plate["owner"])
            r = "region/" + b["region"]
            g.add_edge(node, r, role="on_body")
            g.add_edge(r, "entity/" + ident, role="depicts", via=node)
            for attr, value in [("photo_color", b["color"]), ("side", b["side"])]:
                if value is not None:
                    tag = claim(src, ident, attr, value, {"xywh": b["xywh"]}, True)
                    g.add_edge(tag, r, role="observed_in")
                else:
                    unresolved.append([r, "缺少原图属性读数 " + attr])
        if not image["plates"]:
            unresolved.append([src, "没有可读的铭牌编号"])
    elif media:
        unresolved.append(["image", "本示例要求恰好一张指定验收照"])
    # Preserve the competing statements even if one cannot answer this query.
    for x, y in combinations(bundle, 2):
        a, b = bundle[x], bundle[y]
        if (a["entity"], a["key"]) != (b["entity"], b["key"]):
            continue
        if a["value"] != b["value"]:
            g.add_edge(x, y, role="conflicts_with")
        else:
            g.add_edge(x, y, role="agrees_with")
    for n in g:
        if "kind" not in g.nodes[n]:
            g.nodes[n]["kind"] = {"entity": "subject", "asset": "context"}[
                n.split("/")[0]
            ]
    return g, bundle, raw, unresolved


def query(request, *, use_color=True):
    m = Q.fullmatch(request["question"].strip())
    if not m:
        raise ValueError("Only the illustrated question is supported")
    target = float(kg("".join(m.groups())))
    g, records, raw, gaps = graph_of(request, use_color=use_color)

    def related(node, rel):
        return [t for _, t, d in g.out_edges(node, data=True) if d["role"] == rel]

    # Query the graph using shared entity and region variables. See README for scope.
    def incoming(node, role):
        return [s for s, _, d in g.in_edges(node, data=True) if d["role"] == role]

    # Determine eligibility before matching the query, and annotate conflict edges.
    # For this query, a rechecked region can establish photographed appearance.
    # There is deliberately no tie-break by retrieval rank or incoming order.
    allowed = {i for i, row in records.items() if row["direct"]}
    conflicts = []
    for u, v, d in g.edges(data=True):
        if d["role"] != "conflicts_with":
            continue
        candidates_for_photo = [
            i
            for i in (u, v)
            if records[i]["direct"]
            and records[i]["key"] == "photo_color"
            and related(i, "observed_in")
        ]
        accepted = exactly_one(candidates_for_photo)
        for i in (u, v):
            if i != accepted:
                allowed.discard(i)
        d["accepted_for_photo"] = accepted
        conflicts.append(
            {"pair": [u, v], "key": records[u]["key"], "accepted_for_photo": accepted}
        )
    for i in records:
        g.nodes[i]["eligible_for_query"] = i in allowed

    weights = defaultdict(list)
    for n in g:
        if n.startswith("entity/"):
            for obs in incoming(n, "subject"):
                if (
                    related(obs, "property") == ["attribute/mass_kg"]
                    and records[obs]["direct"]
                ):
                    weights[n].append(obs)
    candidates = [
        n for n, ids in weights.items() if target in {records[i]["value"] for i in ids}
    ]
    bindings = []
    for n in candidates:
        ids = weights[n]
        if (
            not set(ids).issubset(allowed)
            or unique_value(records[i]["value"] for i in ids) is None
        ):
            gaps.append([n, "同批次称重值存在未决分歧"])
            bindings.append(
                {"entity": n, "region": None, "side": None, "color": None, "proof": []}
            )
            continue
        regions = incoming(n, "depicts")
        r = exactly_one(regions)
        if not r:
            gaps.append([n, "不能唯一对应到照片中的机身"])
        record_ids = incoming(r, "observed_in") if r else []
        proof = [ids[0]]
        fields = {}
        for label, key in [("side", "side"), ("color", "photo_color")]:
            values = [
                i
                for i in record_ids
                if i in incoming(n, "subject")
                and records[i]["key"] == key
                and i in allowed
            ]
            fields[label] = unique_value(records[i]["value"] for i in values)
            if fields[label] is not None:
                proof.append(values[0])
        bindings.append(dict(entity=n, region=r, proof=proof, **fields))
    # An unresolved conflict involving the target blocks conclusions that depend on it.
    # For this exercise exactly two robots are in frame. Unknown entities block uniqueness.
    all_numbered = (
        raw
        and len(raw[1]["bodies"]) == 2
        and all(related("region/" + b["region"], "depicts") for b in raw[1]["bodies"])
    )
    all_weighed = all_numbered and all(
        n in weights for n in g if n.startswith("entity/") and incoming(n, "depicts")
    )
    if not candidates:
        gaps.append(["mass_kg", "没有可确认的目标重量记录"])
    if not all_weighed:
        gaps.append(["coverage", "图像或称重记录不完整"])
    if len(bindings) > 1:
        gaps.append(["entity", "有多个对象达到目标重量，逐项检查答案是否一致"])
    output = {
        key: unique_value(row[key] for row in bindings) if all_weighed else None
        for key in ("side", "color")
    }
    gaps = [list(x) for x in dict.fromkeys(map(tuple, gaps))]
    for item in bindings:
        region = item["region"]
        if region is not None:
            # Preserve the visual identification path as well as the attribute nodes.
            mention = g[region][item["entity"]]["via"]
            item["link"] = [mention, region, item["entity"]]
    # Only this section is for the answering agent. Keep losing candidates for audit.
    claims = {}
    for field, attr in (("side", "side"), ("color", "photo_color")):
        if output[field] is None:
            continue
        proofs = []
        for item in bindings:
            used = [i for i in item["proof"] if records[i]["key"] in ("mass_kg", attr)]
            proofs.append(
                {
                    "sources": [dict(records[i], id=i) for i in used],
                    "link": item["link"],
                    "plate_box": g.nodes[item["link"][0]]["polygon"],
                }
            )
        claims[field] = {"value": output[field], "proofs": proofs}
    for_agent = {
        "scope": dict(request["scope"]),
        "claims": claims,
        "withhold": [k for k in output if k not in claims],
        "limits": [why for _, why in gaps],
    }
    return {
        "answer": output,
        "for_agent": for_agent,
        "bindings": bindings,
        "conflicts": conflicts,
        "missing": gaps,
        "observations": records,
        "vision": raw[1] if raw else None,
        "graph": nx.node_link_data(g, edges="edges"),
    }
