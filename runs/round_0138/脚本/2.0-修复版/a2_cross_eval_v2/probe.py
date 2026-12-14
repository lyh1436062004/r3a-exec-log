"""Preflight the explicitly requested provider without logging any credentials."""
from __future__ import annotations
import getpass
import json
from pathlib import Path
import os
import sys
import httpx
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "outputs/a2_cross_eval_flash_v2"
sys.path.insert(0, str(ROOT / "脚本/ab_bailian_v1"))
from bailian import endpoint, read_credentials, SNAPSHOT
NATIVE = "https://api.deepseek.com"
OFFICIAL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
NATIVE_FLASH = "deepseek-flash"


def get_key():
    print("Waiting for secure input", flush=True)
    return getpass.getpass("Credential> ").strip()


def body(model, user, cap, as_json=False):
    if model not in (SNAPSHOT, "deepseek-v4.1-flash", "deepseek-v4-flash", NATIVE_FLASH):
        raise ValueError("Only Flash is supported")
    params = {"model": model, "messages": [{"role":"user", "content":user}],
              "temperature":0, "max_tokens":cap, "stream":False}
    if model == NATIVE_FLASH:
        params["thinking"] = {"type": "disabled"}
    else:
        params["enable_thinking"] = False
    if as_json:
        params["response_format"] = {"type":"json_object"}
    return params


def post(client, url, token, payload):
    if url != NATIVE:
        url = endpoint(url)[0]
    if (url == NATIVE) != (payload["model"] == NATIVE_FLASH) or "flash" not in payload["model"]:
        raise ValueError("Flash transport mismatch")
    return client.post(url + "/chat/completions", headers={"Authorization": "Bearer " + token}, json=payload)


def probe():
    key = get_key()
    try:
        profile, prior = read_credentials()
    except Exception:
        profile, prior = OFFICIAL, ""
    trials = []
    with httpx.Client(timeout=30,follow_redirects=False) as client:
        for host in dict.fromkeys([OFFICIAL, profile, NATIVE]):
            model_names = (NATIVE_FLASH,) if host==NATIVE else (SNAPSHOT, "deepseek-v4.1-flash", "deepseek-v4-flash")
            for model in model_names:
                tag = "native" if host==NATIVE else "workspace" if host!=OFFICIAL else "dashscope"
                row = {"provider":tag,"model":model,"utc":datetime.now(timezone.utc).isoformat(),
                       "same_as_previous_bailian":key==prior,"ok":False}
                try:
                    token = key if host!=NATIVE else os.environ["DEEPSEEK_API_KEY"]
                    req = body(model,'Return just a JSON object with key v and integer value 7.',40,True)
                    resp = post(client,host,token,req)
                    row["status"] = resp.status_code
                    result = resp.json()
                    if resp.status_code==200:
                        answer=result["choices"][0]["message"]
                        row.update(returned=result["model"],valid_json=json.loads(answer["content"])=={"v":7},
                                   no_thinking=not answer.get("reasoning_content"),tokens=result.get("usage",{}).get("total_tokens"))
                        row["ok"] = row["valid_json"] and row["no_thinking"] and model==row["returned"]
                    else:
                        code = str(result.get("error",{}).get("code",""))
                        row["error_code"] = code[:55] if "sk-" not in code else "redacted"
                except Exception as e:
                    row["error"] = type(e).__name__
                print(row,flush=True)
                trials.append(row)
                if row["ok"] or row.get("status") in (401,403,402):
                    break
            if row["ok"]:
                break
    (OUT/"preflight.json").write_text(json.dumps(trials,indent=2)+"\n",encoding="utf8")


if __name__ == "__main__":
    probe()
