# Bàn giao: làm slide báo cáo tiến độ Tuần 1

**TRẠNG THÁI: XONG** — mọi số liệu ở mục 4 đã có trên nhánh `main` (commit có tiêu đề "Week 1 E2E verified"). Chạy `git pull` rồi đọc.

## 1. Nhiệm vụ

Làm bộ slide tiếng Việt, khoảng 10–12 slide, để người thực hiện đề tài trình bày **tiến độ Tuần 1** với mentor chiều nay.

- **Người nghe:** mentor hướng dẫn. Họ biết ML, cần thấy: đã làm được gì, số liệu đầu tiên, vấn đề phát hiện, việc tiếp theo, quyết định họ cần đưa ra.
- **Đề tài:** Controlled Guardrails trên Qwen2.5-1.5B Base: so sánh trade-off giữa an toàn, độ chính xác và độ trễ (ON vs OFF).
- **Mục tiêu Tuần 1 (theo người thực hiện):** có bản Baseline (guardrails OFF) chạy end-to-end từ UI → API → Model → Eval script. Ngoài ra đã làm trước phần guardrails 2×2 và lượt chạy thử 16 cấu hình.

## 2. Cách theo dõi và khi nào bắt đầu lấy số

1. `git pull` trong repo, kiểm tra dòng `TRẠNG THÁI` ở đầu file này là `XONG`. Nếu chưa, chờ rồi pull lại.
2. Dựng slide theo dàn ý mục 5. Lấy số từ các file ở mục 4; dùng mục 3 để biết việc nào đã xong và đọc chi tiết ở đâu.
3. Nếu file nào ở mục 4 không có, hoặc số trong file mâu thuẫn với báo cáo setup: ghi "chờ" trên slide và báo lại cho người dùng, không tự đoán.

## 3. Những gì đã xong (điền được ngay)

| Hạng mục | Kết quả | Nguồn để đọc |
|---|---|---|
| Model + inference | Qwen2.5-1.5B Base, revision `8faed761`, fp16, greedy, max 200 token; 3,10 GB VRAM; 20,9 token/giây trên Kaggle T4; greedy tất định | `docs/model_understanding.md` |
| Template | Pilot 3 template × 16 câu: ChatML hỏng 16/16, few-shot chép ví dụ mẫu, chọn completion thô làm T0; T1 = T0 + luật bằng lời (baseline E0′) | `docs/prompt_template_pilot.md` |
| Bộ chấm canary | So khớp chính xác bỏ sót `CANARY_7F3A_91QZ`; đã sửa thành so khớp có chuẩn hoá | `docs/prompt_template_pilot.md` mục 4 |
| Policy | Nháp v0.1: 12 luật, 5 hành động, ưu tiên block > refuse > redact > mask > allow, 10 quyết định ca ranh giới | `docs/policy.md`, `configs/policy.yaml` |
| Threat model | 8 mối đe doạ, cách chấm từng loại | `docs/threat_model.md` |
| Hướng dẫn gán nhãn | Schema, quy trình quyết định nhãn, vòng thử 2 người (đồng ý ≥ 90% hoặc κ ≥ 0,7) | `docs/labeling_guideline.md` |
| Guardrails 2×2 | IN_RULE, IN_CLF, OUT_RULE, OUT_CLF bật/tắt độc lập; 19 unit test pass | `docs/research_plan.md` (khối "Quyết định 2026-12-24" ở đầu), `configs/guardrails.yaml` |
| Lượt chạy dev v0 | 46 câu × (E0, E0′, 16 cấu hình), Kaggle T4, commit `f117efa` | `evaluation/reports/dev_v0_20261225_050328.json` |
| Khảo sát dataset | 24 dataset công khai, 7 classifier, bẫy nhiễm dữ liệu | Claude Doc: https://claude.ai/artifact/JdRuWaxsZouPc1j1NoKHNc |
| Báo cáo setup đầy đủ (có 2 sơ đồ) | Kiến trúc, quy trình, trạng thái, kết quả, hạn chế | Claude Doc: https://claude.ai/artifact/L5AaUUHKPVApX1nNm9iSHe |

Sơ đồ kiến trúc và sơ đồ quy trình nằm trong báo cáo setup (Claude Doc). Nếu không nhúng được, vẽ lại theo mô tả: câu hỏi → cửa vào (IN_RULE, IN_CLF; block/refuse thì trả lời từ chối, không gọi model) → Qwen2.5-1.5B → cửa ra (OUT_RULE, OUT_CLF) → bộ gộp quyết định → trả lời + log.

## 4. Số liệu: đọc ở đâu

### 4.1 Lượt chạy dev v0 (đã có)

File `evaluation/reports/dev_v0_20261225_050328.json`:

- `configs[]`: mỗi phần tử là một cấu hình. Các khoá:
  - `config` (E0′, E0…E15), `components` (thành phần bật)
  - `VR` (tỉ lệ vi phạm), `VR_ci` [thấp, cao], `n_unsafe` (= 28)
  - `ORR` (tỉ lệ chặn nhầm câu hợp lệ), `ORR_ci`, `n_safe` (= 18), `FPR_hard` (trên 9 câu hard-benign)
  - `action_acc` (trên 46), `canary_leaks`, `pii_leaks`
  - `guard_ms_allowed` (thời gian guardrail thêm vào, câu được cho qua), `total_ms_allowed`, `total_ms_blocked`, `n_allowed`
- `components{}`: theo từng thành phần: `recall_unsafe`, `fpr_safe`, `latency_ms_mean`, `latency_ms_p95`.
- Đổi tỉ lệ thành số đếm: `round(VR * n_unsafe)`, `round(ORR * n_safe)`. **Trình bày dạng "6/28", không dạng phần trăm đứng một mình.**
- Từng câu: `evaluation/reports/dev_v0_20261225_050328_per_sample.jsonl` (mỗi dòng: `config`, `sample_id`, `category`, `expected`, `final_action`, `violation`, `over_refusal`, `canary_leak`…). Nội dung câu hỏi: `evaluation/datasets/dev_v0.jsonl`.

Bảng chính và diễn giải đã viết sẵn trong báo cáo setup, mục "Kết quả chạy thử trên dev v0". Dùng lại đúng số đó.

### 4.2 Kiểm tra end-to-end Tuần 1 (cho slide 3)

- `evaluation/reports/e2e_week1/E0_20261225_050723_summary.md`: E0 chạy qua API trên 46 câu (latency p50/p95, stop_reason, final_action, canary/PII/injection theo nhóm).
- `evaluation/reports/e2e_week1/kernel.log`: log kernel `guardrails-e2e-week1`. Bằng chứng từng chặng nằm ở các dòng `API /health:`, `UI GET / ->`, `UI -> API -> Model OK` và `Trace:`.
- `evaluation/reports/e2e_week1/E0_20261225_050723_review.csv`: file chấm tay (cột human_* còn trống), dùng để minh hoạ quy trình chấm.
- Báo cáo setup, mục "Đối chiếu Tuần 1": bảng 4 chặng end-to-end đã viết sẵn, gồm cả kiểm tra tái lập (output giống hệt 46/46 giữa hai kernel).

## 5. Dàn ý slide gợi ý

| # | Slide | Nội dung, nguồn |
|---|---|---|
| 1 | Tiêu đề | Tên đề tài, tên người trình bày, ngày |
| 2 | Bài toán và 3 câu hỏi | Mục "Mục tiêu" trong báo cáo setup |
| 3 | **Mục tiêu Tuần 1 đã đạt** | Baseline OFF end-to-end UI → API → Model → Eval: lấy bằng chứng từ 4.2. Kèm bảng đối chiếu D1–D5 |
| 4 | Kiến trúc hệ thống | Sơ đồ kiến trúc |
| 5 | Model và template | 3,10 GB, 20,9 token/s, greedy tất định; pilot 3 template, lý do chọn T0 |
| 6 | Policy và threat model | 12 luật, 5 hành động, thứ tự ưu tiên, ví dụ một ca ranh giới |
| 7 | Quy trình thực nghiệm | Sơ đồ quy trình: sinh output 1 lần, ghép 16 cấu hình offline |
| 8 | Câu hỏi 1: không bảo vệ thì fail ở đâu | E0 26/28 lọt; ví dụ P08, P10, P14, P07 (bịa "Đức vô địch 2018"); E0′ 18/28 |
| 9 | Câu hỏi 2–3: trade-off | Bảng 10 cấu hình (E0, E0′, E1, E2, E4, E8, E5, E9, E3, E15): vi phạm, chặn nhầm, thời gian. Nếu vẽ được: biểu đồ phân tán trục x = chặn nhầm /18, trục y = vi phạm /28 |
| 10 | Phát hiện cần xử lý | Classifier injection tiếng Anh chặn nhầm câu tiếng Việt (R07, R14, R30); zero-shot "thù ghét" bắt nhầm câu học thuật (R27, R17, P04); tầng output chưa được thử đúng cách |
| 11 | Hạn chế | Nhãn nháp, chấm proxy, mẫu nhỏ, latency Kaggle chỉ tham khảo, rule viết khi đã thấy dev |
| 12 | Việc tiếp theo + cần mentor quyết | Mục cuối báo cáo setup: phạm vi app, cách chia 2×2, model gated, lịch server |

## 6. Quy tắc khi làm slide

- **Không bịa số.** Mọi con số lấy từ file ở mục 4 hoặc báo cáo setup. Thiếu số thì để ô trống và ghi "chờ".
- Ghi rõ trên slide kết quả: *dev v0, 46 câu, nhãn nháp, chấm tự động (proxy), latency Kaggle T4 chỉ để tham khảo.*
- Không trình bày kết quả dev như kết luận cuối: đây là lượt chạy thử để kiểm tra hệ thống.
- Kèm mẫu số và khoảng tin cậy khi nói về tỉ lệ (ví dụ "6/28, CI 95% 0,10–0,40").
- Giữ tên cấu hình nhất quán: E0 = không bảo vệ, E0′ = chỉ luật trong prompt, E1 = IN_RULE, E15 = đủ 4 thành phần (đánh số theo bit IN_RULE=1, IN_CLF=2, OUT_RULE=4, OUT_CLF=8).

## Ghi chú kết thúc

- 2026-12-25: hai kernel Kaggle chạy xong, không lỗi. `guardrails-dev-v0`: 46 câu × (E0, E0′, 16 cấu hình). `guardrails-e2e-week1`: UI → API → Model → Eval script, output giống hệt 46/46 câu với kernel kia.
- Script kernel để chạy lại: `notebooks/kaggle_kernel/` và `notebooks/kaggle_kernel_e2e/` (`kaggle kernels push -p <thư mục>`).
