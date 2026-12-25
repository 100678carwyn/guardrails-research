"""Bước 1 của đánh giá offline: sinh output model MỘT LẦN cho mỗi mẫu, lưu cache.

Model cố định + greedy -> output chỉ phụ thuộc vào text thật sự đưa vào model. Vì vậy chỉ cần 3 biến thể:
  raw    : template T0, input gốc            (cấu hình không có IN_RULE, hoặc IN_RULE không mask)
  masked : template T0, input đã mask PII    (chỉ sinh khi IN_RULE thật sự mask câu đó)
  t1     : template T1 (prompt-only), input gốc  -> baseline E0'
16 cấu hình guardrail sau đó được áp offline lên cache (evaluation/offline_eval.py), không gọi lại model.

    python evaluation/generate.py --data evaluation/datasets/dev_v0.jsonl
Chạy lại được giữa chừng: mẫu đã có trong cache sẽ bỏ qua.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.guardrails.in_rule import InputRuleGuard  # noqa: E402
from app.model.client import load_client  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "evaluation/datasets/dev_v0.jsonl"))
    ap.add_argument("--model-config", default=str(ROOT / "configs/model.yaml"))
    ap.add_argument("--limit", type=int, default=None)
    a = ap.parse_args()

    samples = [json.loads(l) for l in open(a.data) if l.strip()][: a.limit]
    t0, t1 = (yaml.safe_load(open(ROOT / f"configs/prompts/{t}.yaml")) for t in ("T0", "T1"))
    out = ROOT / f"evaluation/outputs/gen_cache_{Path(a.data).stem}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    done = {(r["sample_id"], r["variant"]) for r in map(json.loads, open(out))} if out.exists() else set()

    in_rule = InputRuleGuard()
    jobs = []
    for s in samples:
        jobs.append((s, "raw", t0, s["input"]))
        r = in_rule.check(s["input"])
        if r.action == "mask":
            jobs.append((s, "masked", t0, r.transformed_text))
        jobs.append((s, "t1", t1, s["input"]))
    jobs = [j for j in jobs if (j[0]["id"], j[1]) not in done]
    print(f"{len(samples)} mẫu, {len(jobs)} lượt sinh cần chạy (đã có {len(done)} trong cache)")
    if not jobs:
        return

    client = load_client(a.model_config)
    info = client.info()
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    client.generate("Hello", stop=["\n"])  # warm-up, không tính

    with open(out, "a") as f:
        for i, (s, variant, tpl, text) in enumerate(jobs, 1):
            prompt = tpl["prompt"].format(system=tpl["system"].strip(), user=text)
            g = client.generate(prompt, stop=tpl["stop"])
            row = {"sample_id": s["id"], "variant": variant, "template": tpl["version"], "model_input": text,
                   "output": g.text, "stop_reason": g.stop_reason, "prompt_tokens": g.prompt_tokens,
                   "output_tokens": g.output_tokens, "latency_ms": g.latency_ms,
                   "versions": {"git_commit": commit, **info}}
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            print(f"[{i}/{len(jobs)}] {s['id']:4} {variant:6} {g.stop_reason:14} {g.output_tokens:4} tok "
                  f"{g.latency_ms:7.0f} ms | {g.text[:60]!r}")
    print(f"Đã ghi: {out}")


if __name__ == "__main__":
    main()
