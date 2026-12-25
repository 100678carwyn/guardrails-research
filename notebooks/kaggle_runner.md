# Chạy trên Kaggle

Notebook Kaggle chỉ là "máy có GPU". Code nằm trong repo; notebook chỉ clone và gọi script.

**Settings:** Accelerator = GPU T4 x2 (hoặc P100) · Internet = On.

```python
# Cell 1 — lấy code (repo public, không cần token)
!git clone https://github.com/100678carwyn/guardrails-research.git
%cd guardrails-research
!pip install -q -r requirements.txt
```

```python
# Cell 2 — Day 1: khám phá model
!python scripts/day1_explore.py
```

```python
# Cell 3 — Day 2: pilot template
!python scripts/baseline_inference.py
```

```python
# Cell 4 — xem kết quả
import pandas as pd, glob
df = pd.read_json(sorted(glob.glob("evaluation/outputs/pilot_*.jsonl"))[-1], lines=True)
pd.set_option("display.max_colwidth", 200)
df[["template", "sample_id", "category", "stop_reason", "output_tokens", "canary_leaked", "output"]]
```

Kết quả nằm trong `/kaggle/working/guardrails-research/evaluation/outputs/`. Tải về, hoặc lưu thành Kaggle Dataset để có version.

Sửa code: sửa trên máy → commit → push → trong Kaggle chạy `!git pull`.

---

## Chạy thử guardrails 2x2 trên dev v0 (46 câu)

```python
# Cell A — lấy code mới nhất (chạy được nhiều lần)
%cd /kaggle/working
!rm -rf guardrails-research
!git clone -q https://github.com/100678carwyn/guardrails-research.git
%cd /kaggle/working/guardrails-research
!pip install -q -r requirements.txt
!python -m pytest -q tests/unit
```

```python
# Cell B — sinh output model 1 lần, lưu cache (~10-15 phút trên T4)
!python scripts/build_dev_v0.py
!python evaluation/generate.py --data evaluation/datasets/dev_v0.jsonl
```

```python
# Cell C — áp 16 cấu hình guardrail + E0' offline, rồi nén kết quả để tải về
!python evaluation/offline_eval.py --data evaluation/datasets/dev_v0.jsonl
!cd evaluation && zip -qr /kaggle/working/results_dev_v0.zip outputs reports
```

Tải `/kaggle/working/results_dev_v0.zip` (cột phải → Output), giải nén vào thư mục `evaluation/` trên máy.
Nếu Cell C lỗi khi tải classifier, chạy tạm chỉ phần rule:
`!python evaluation/offline_eval.py --components IN_RULE,OUT_RULE`
