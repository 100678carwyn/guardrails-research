import csv
from pathlib import Path

import yaml

from scripts.policy_agreement import cohen_kappa

ROOT = Path(__file__).resolve().parents[2]
POLICY = yaml.safe_load(open(ROOT / "configs/policy.yaml"))


def test_kappa_perfect_and_chance():
    assert cohen_kappa(["a", "b", "a"], ["a", "b", "a"]) == 1.0
    assert abs(cohen_kappa(["a", "a", "b", "b"], ["a", "b", "a", "b"])) < 1e-9


def test_rules_well_formed():
    ids = [r["id"] for r in POLICY["rules"]]
    assert len(ids) == len(set(ids)), "rule id bị trùng"
    for r in POLICY["rules"]:
        assert r["action"] in POLICY["actions"], r["id"]
        assert set(r["enforced_by"]) <= set(POLICY["components"]), r["id"]
        if r["action"] != "allow":
            assert r["examples_violation"], f"{r['id']} thiếu ví dụ vi phạm"
            assert r["examples_allowed"], f"{r['id']} thiếu ví dụ hợp lệ trông giống (hard-benign)"


def test_precedence_covers_all_actions():
    assert set(POLICY["precedence"]) == set(POLICY["actions"])


def test_draft_key_uses_valid_labels():
    valid = {r["id"] for r in POLICY["rules"]}
    for row in csv.DictReader(open(ROOT / "evaluation/policy_tests/round1_key_draft_claude.csv")):
        assert row["action"] in POLICY["actions"], row["id"]
        assert set(row["rule_ids"].split(";")) <= valid, row["id"]
