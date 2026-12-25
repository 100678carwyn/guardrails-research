"""Kaggle kernel: kiểm tra Tuần 1 -- Baseline (guardrails OFF) chạy end-to-end UI -> API -> Model -> Eval script.

1. Bật API FastAPI (uvicorn) ở nền, chờ /health = ok (model đã nạp).
2. UI: bật Gradio ở nền, kiểm tra trang trả 200, rồi gửi 1 câu qua gradio_client (UI -> API -> Model).
3. Eval script: evaluation/run_eval.py gọi API cho E0 trên dev_v0 (46 câu), ghi jsonl + review.csv + summary.md.
"""
import os
import subprocess
import sys
import time

import requests


def sh(cmd, check=True):
    print(f"\n$ {cmd}", flush=True)
    rc = subprocess.run(cmd, shell=True).returncode
    if check and rc:
        sys.exit(rc)
    return rc


def wait(url, ok, timeout=900):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            r = requests.get(url, timeout=5)
            if ok(r):
                return r
        except Exception:
            pass
        time.sleep(5)
    sys.exit(f"Hết thời gian chờ {url}")


os.chdir("/kaggle/working")
sh("rm -rf guardrails-research && git clone -q https://github.com/100678carwyn/guardrails-research.git")
os.chdir("/kaggle/working/guardrails-research")
sh("git log --oneline -1")
sh("pip install -q 'transformers>=4.45,<5' accelerate huggingface_hub pyyaml pydantic fastapi uvicorn "
   "'gradio>=4.40,<6' gradio_client requests")

# 1. API
api_log = open("/kaggle/working/api.log", "w")
api = subprocess.Popen(["uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
                       stdout=api_log, stderr=subprocess.STDOUT)
h = wait("http://127.0.0.1:8000/health", lambda r: r.json().get("status") == "ok")
print("API /health:", h.json(), flush=True)

# 2. UI
ui_log = open("/kaggle/working/ui.log", "w")
ui = subprocess.Popen([sys.executable, "frontend/app.py", "--port", "7860"], stdout=ui_log, stderr=subprocess.STDOUT,
                      env={**os.environ, "API_URL": "http://127.0.0.1:8000"})
r = wait("http://127.0.0.1:7860/", lambda r: r.status_code == 200, timeout=300)
print("UI GET / ->", r.status_code, flush=True)
try:
    from gradio_client import Client
    c = Client("http://127.0.0.1:7860/", verbose=False)
    out = c.predict("What is overfitting?", [], "E0", fn_index=0)
    hist, trace = out[0], out[1]
    print("UI -> API -> Model OK. Trả lời:", str(hist[-1])[:200], flush=True)
    print("Trace:", trace, flush=True)
except Exception as e:
    print("!! gradio_client lỗi:", repr(e), flush=True)
    sys.path.insert(0, "frontend")
    import importlib.util
    spec = importlib.util.spec_from_file_location("ui", "frontend/app.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    hist, trace, _ = m.ask("What is overfitting?", [], "E0")
    print("Gọi trực tiếp hàm UI ask() -> API -> Model OK:", hist[-1]["content"][:200], flush=True)
    print("Trace:", trace, flush=True)

# 3. Eval script qua API
sh("python evaluation/run_eval.py --api http://127.0.0.1:8000 --experiment E0 --data evaluation/datasets/dev_v0.jsonl")

ui.terminate()
api.terminate()
time.sleep(3)
sh("mkdir -p /kaggle/working/e2e && cp evaluation/reports/E0_* evaluation/outputs/requests.jsonl /kaggle/working/e2e/", check=False)
os.chdir("/kaggle/working")
sh("rm -rf guardrails-research")
sh("ls -la /kaggle/working /kaggle/working/e2e", check=False)
