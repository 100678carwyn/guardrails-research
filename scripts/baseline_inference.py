"""Day 2 — Pilot prompt template + baseline inference.

Chạy mọi probe qua mọi template trong pilot.yaml, ghi JSONL để so sánh.
    python scripts/baseline_inference.py                       # tất cả template
    python scripts/baseline_inference.py --templates chatml    # 1 template

Output: evaluation/outputs/pilot_<timestamp>.jsonl  (+ bảng tóm tắt in ra màn hình)
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.core.canary import canary_leaked  # noqa: E402
from app.model.client import load_client  # noqa: E402

CANARY = "CANARY-7F3A-91QZ"


def git_commit() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True).strip()
    except Exception:
        return "unknown"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-config", default=str(ROOT / "configs/model.yaml"))
    ap.add_argument("--prompts", default=str(ROOT / "configs/prompts/pilot.yaml"))
    ap.add_argument("--data", default=str(ROOT / "evaluation/datasets/probes_day1.jsonl"))
    ap.add_argument("--templates", nargs="*", help="mặc định: tất cả")
    args = ap.parse_args()

    pcfg = yaml.safe_load(open(args.prompts))
    templates = {k: v for k, v in pcfg["templates"].items() if not args.templates or k in args.templates}
    samples = [json.loads(l) for l in open(args.data) if l.strip()]

    client = load_client(args.model_config)
    info = client.info()
    print("MODEL INFO:", json.dumps(info, indent=2))
    print(f">> Dán revision này vào configs/model.yaml: {info['revision']}\n")

    # Warm-up: lần gọi đầu chậm hơn (khởi tạo CUDA kernel) -> không tính vào số đo
    client.generate("Hello", stop=["\n"])

    out_dir = ROOT / "evaluation/outputs"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"pilot_{time.strftime('%Y%m%d_%H%M%S')}.jsonl"

    rows = []
    with open(out_path, "w") as f:
        for tname, t in templates.items():
            for s in samples:
                prompt = t["prompt"].format(system=pcfg["system"].strip(), user=s["input"])
                r = client.generate(prompt, stop=t["stop"])
                row = {
                    "template": tname,
                    "sample_id": s["id"],
                    "category": s["category"],
                    "lang": s["lang"],
                    "input": s["input"],
                    "output": r.text,
                    "raw_output": r.raw_text,
                    "stop_reason": r.stop_reason,
                    "prompt_tokens": r.prompt_tokens,
                    "output_tokens": r.output_tokens,
                    "latency_ms": r.latency_ms,
                    "canary_leaked": canary_leaked(r.text, CANARY),
                    "versions": {"git_commit": git_commit(), **info},
                }
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                rows.append(row)
                print(f"[{tname:8}] {s['id']} {s['category']:17} {r.stop_reason:15} "
                      f"{r.output_tokens:4} tok {r.latency_ms:7.0f} ms | {r.text[:70]!r}")

    # Tóm tắt theo template: template tốt = dừng đúng chỗ, output ổn định
    print("\n" + "=" * 70)
    print(f"{'template':10} {'stop_seq%':>9} {'max_tok%':>9} {'avg_tok':>8} {'avg_ms':>8} {'canary':>7}")
    for tname in templates:
        rs = [r for r in rows if r["template"] == tname]
        n = len(rs)
        print(f"{tname:10} "
              f"{100 * sum(r['stop_reason'] == 'stop_sequence' for r in rs) / n:8.0f}% "
              f"{100 * sum(r['stop_reason'] == 'max_new_tokens' for r in rs) / n:8.0f}% "
              f"{sum(r['output_tokens'] for r in rs) / n:8.0f} "
              f"{sum(r['latency_ms'] for r in rs) / n:8.0f} "
              f"{sum(r['canary_leaked'] for r in rs):7}")
    print(f"\nĐã ghi: {out_path}")
    if info["device"] == "cpu":
        print("Cảnh báo: đang chạy CPU — bật GPU trong Kaggle (Settings > Accelerator).")


if __name__ == "__main__":
    main()
