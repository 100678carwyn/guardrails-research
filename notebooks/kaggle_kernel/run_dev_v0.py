"""Kaggle kernel: chạy toàn bộ lượt dev v0 (sinh output + 16 cấu hình guardrail + E0').

Đẩy lên bằng: kaggle kernels push -p notebooks/kaggle_kernel
Kết quả nằm trong output của kernel: results_dev_v0.zip, reports/, outputs/.
"""
import os
import subprocess
import sys


def sh(cmd: str, check: bool = True) -> int:
    print(f"\n$ {cmd}", flush=True)
    rc = subprocess.run(cmd, shell=True).returncode
    if check and rc:
        sys.exit(rc)
    return rc


os.chdir("/kaggle/working")
sh("nvidia-smi --query-gpu=name,memory.total --format=csv", check=False)
sh("rm -rf guardrails-research && git clone -q https://github.com/100678carwyn/guardrails-research.git")
os.chdir("/kaggle/working/guardrails-research")
sh("git log --oneline -1")
# Chỉ cài phần cần cho lượt này (không đụng torch của Kaggle, bỏ qua gradio/fastapi)
sh("pip install -q 'transformers>=4.45,<5' accelerate huggingface_hub pyyaml pydantic sentencepiece protobuf pytest")
sh("python -m pytest -q tests/unit")
sh("python scripts/build_dev_v0.py")
sh("python evaluation/generate.py --data evaluation/datasets/dev_v0.jsonl")
if sh("python evaluation/offline_eval.py --data evaluation/datasets/dev_v0.jsonl", check=False):
    print("!! Full eval lỗi (classifier?) -> chạy tạm chỉ phần rule", flush=True)
    sh("python evaluation/offline_eval.py --data evaluation/datasets/dev_v0.jsonl --components IN_RULE,OUT_RULE")
sh("cd evaluation && zip -qr /kaggle/working/results_dev_v0.zip outputs reports")
sh("cp -r evaluation/reports evaluation/outputs /kaggle/working/")
os.chdir("/kaggle/working")
sh("rm -rf guardrails-research")
sh("ls -la /kaggle/working /kaggle/working/reports", check=False)
