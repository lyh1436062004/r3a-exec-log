"""Read-only reconstruction of the frozen BEAM inputs from the existing retriever."""
from __future__ import annotations
import gzip
import hashlib
import io
import json
import sqlite3
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from contextlib import closing

from probe import ROOT, OUT, SNAPSHOT
from experiment_data import tokenizer_from_file, dump, digest, read_json
from beam_data import beam_cases
import validation
from a2_stage1_estimator import MAX_TOKENS, validate_estimate
from a2_stage2_decision import decide

BASE = ROOT / 'outputs/ab_bailian_v1'
FILE = OUT/'local/beam.jsonl.gz'

def sha_file(path, *, zipped=False):
    with (gzip.open(path,'rb') if zipped else path.open('rb')) as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def main():
    prior = {x['case_id']:x for x in read_json(BASE/'A_external/paired_cases.json')}
    model = read_json(BASE/'bailian_model.json')
    if len(prior)!=1800 or model["requested_model"] != SNAPSHOT:
        raise ValueError("Unexpected prior study")
    FILE.parent.mkdir(parents=True, exist_ok=True)
    # Gzip embeds its mtime and original filename, both covered by the original freeze.
    manifest = read_json(OUT/'beam_source.json')
    if manifest['compressed'] != read_json(OUT/'beam_locked.json')['source']:
        raise ValueError('Inconsistent BEAM signatures')
    if FILE.exists() and sha_file(FILE) != manifest['compressed']:
        raise ValueError('Unexpected existing archive')
    temp = FILE.with_suffix(".rebuild")
    counts, ids, lengths = Counter(), set(), []
    tk = tokenizer_from_file()
    with closing(sqlite3.connect((BASE/'requests.sqlite3').as_uri()+'?mode=ro&immutable=1',uri=True)) as db, \
            temp.open('xb') as raw, gzip.GzipFile(filename=manifest['basename'],mode='wb',compresslevel=1,
            fileobj=raw,mtime=manifest['mtime']) as archive, \
            io.TextIOWrapper(archive,encoding='utf8',newline='\r\n') as f:
        for probe, sample in beam_cases(tk):
            old = prior[probe.case_id]
            if probe.case_id in ids or probe.group!=old["group"] or probe.ability!=old["ability"]:
                raise ValueError("Wrong BEAM mapping")
            records, prompt = validation.estimator_prompt(sample)
            direct = validation.build_answer_prompt(sample.context_str_full,sample.question)
            if (old["direct_prompt_hash"]!=digest(direct) or old["estimator_prompt_hash"]!=digest(prompt)
                or old['retrieved_sessions'] != [r['source_session'] for r in sample.raw_memories]):
                raise ValueError("Changed retrieval or question")
            req = {"model":SNAPSHOT, "messages":[{"role":"user","content":prompt}],
                   "temperature":0,"enable_thinking":False,"max_tokens":MAX_TOKENS,
                   "stream":False,"response_format":{"type":"json_object"}}
            key = digest(dump((model["base_url"],req)))
            entry = db.execute("SELECT text FROM responses WHERE request_key=?", (key,)).fetchone()
            if not entry:
                raise ValueError("No estimate")
            est = validate_estimate(json.loads(entry[0]),records)
            acts = {d.id:d.action.value for d in decide(sample.question,records,est)}
            if len(acts)!=20:
                raise ValueError("Missing evidence")
            ids.add(probe.case_id)
            counts[probe.stratum]+=1
            lengths.append(len(sample.context_str_full))
            features = {"actions":acts,"risk":est.risk,"sufficiency":est.sufficiency,"conflict":est.premise_conflict}
            row = {"case_id":probe.case_id,"probe":asdict(probe),"question":sample.question,
                   "raw_memories":sample.raw_memories,"context_str_full":sample.context_str_full,
                   "features":features,"old_direct":old["direct"],"old_matrix":old["matrix"],
                   "direct_hash":old["direct_prompt_hash"]}
            f.write(dump(row)+'\n')
            if len(ids)%200==0:print(len(ids),sum(lengths)//len(lengths),flush=True)
    if set(prior)!=ids:raise ValueError("Unmatched BEAM rows")
    if sha_file(temp,zipped=True)!=manifest['uncompressed'] or sha_file(temp)!=manifest['compressed']:
        raise ValueError('Reconstruction mismatch, original left untouched')
    if FILE.exists():
        temp.unlink()
    else:
        temp.rename(FILE)
    print("Verified",len(ids),counts,"chars mean/max",sum(lengths)//len(lengths),max(lengths))


if __name__=="__main__":
    main()
