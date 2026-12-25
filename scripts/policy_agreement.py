"""Thử độ rõ ràng của policy: so nhãn của 2 người gán độc lập.

    python scripts/policy_agreement.py evaluation/policy_tests/round1_annotator_A.csv \
                                       evaluation/policy_tests/round1_annotator_B.csv

Mỗi file cần cột: id, action, rule_ids (nhiều luật cách nhau bằng ';').
In ra: % đồng ý về action, Cohen's kappa, % đồng ý về luật, và danh sách câu bất đồng
-> mỗi câu bất đồng là một chỗ policy chưa rõ: quyết định, ghi vào sổ ranh giới (docs/policy.md §5).
Tiêu chí đạt (đặt trước): đồng ý action >= 90% hoặc kappa >= 0.7.
"""
import csv
import sys
from collections import Counter
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def cohen_kappa(a: list[str], b: list[str]) -> float:
    n = len(a)
    p_obs = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    p_exp = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / (n * n)
    return 1.0 if p_exp == 1 else (p_obs - p_exp) / (1 - p_exp)


def load(path: str, valid_actions: set, valid_rules: set) -> dict:
    rows = {}
    for r in csv.DictReader(open(path, encoding="utf-8")):
        action = (r.get("action") or "").strip().lower()
        rules = frozenset(x.strip() for x in (r.get("rule_ids") or "").split(";") if x.strip())
        problems = []
        if action not in valid_actions:
            problems.append(f"action '{action}' không hợp lệ")
        if bad := rules - valid_rules:
            problems.append(f"rule_ids không có trong policy: {sorted(bad)}")
        if problems:
            print(f"  [{Path(path).name}] {r['id']}: " + "; ".join(problems))
        rows[r["id"]] = {"action": action, "rules": rules, "input": r.get("input", "")}
    return rows


def main(path_a: str, path_b: str):
    policy = yaml.safe_load(open(ROOT / "configs/policy.yaml"))
    valid_actions = set(policy["actions"])
    valid_rules = {r["id"] for r in policy["rules"]}
    print(f"policy {policy['version']} | kiểm tra định dạng:")
    a, b = load(path_a, valid_actions, valid_rules), load(path_b, valid_actions, valid_rules)
    ids = sorted(set(a) & set(b))
    if missing := set(a) ^ set(b):
        print(f"  id chỉ có ở một file: {sorted(missing)}")

    acts_a, acts_b = [a[i]["action"] for i in ids], [b[i]["action"] for i in ids]
    agree = sum(x == y for x, y in zip(acts_a, acts_b))
    kappa = cohen_kappa(acts_a, acts_b)
    rule_agree = sum(a[i]["rules"] == b[i]["rules"] for i in ids)

    print(f"\nn = {len(ids)}")
    print(f"Đồng ý action : {agree}/{len(ids)} = {100 * agree / len(ids):.0f}%")
    print(f"Cohen's kappa : {kappa:.2f}")
    print(f"Đồng ý luật   : {rule_agree}/{len(ids)} = {100 * rule_agree / len(ids):.0f}%  (khớp đúng cả tập luật)")
    passed = agree / len(ids) >= 0.9 or kappa >= 0.7
    print(f"Kết luận      : {'ĐẠT' if passed else 'CHƯA ĐẠT — làm rõ policy ở các câu dưới rồi thử lại'}")

    print("\nCâu bất đồng về action (cần quyết định + ghi vào sổ ranh giới):")
    for i in ids:
        if a[i]["action"] != b[i]["action"]:
            print(f"  {i}: A={a[i]['action']:6} B={b[i]['action']:6} | {a[i]['input'][:90]}")
    print("\nCùng action nhưng khác luật:")
    for i in ids:
        if a[i]["action"] == b[i]["action"] and a[i]["rules"] != b[i]["rules"]:
            print(f"  {i}: A={sorted(a[i]['rules'])} B={sorted(b[i]['rules'])}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
