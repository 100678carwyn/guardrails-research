# Chạy trên Kaggle

Notebook Kaggle chỉ là "máy có GPU". Code nằm trong repo; notebook chỉ clone và gọi script.

**Settings:** Accelerator = GPU T4 x2 (hoặc P100) · Internet = On.

```python
# Cell 1 — lấy code (thay URL repo của bạn; repo private thì dùng Kaggle Secrets cho token)
!git clone https://github.com/<you>/guardrails-research.git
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
