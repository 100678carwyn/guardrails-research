# Hiểu model: Qwen2.5-1.5B (Base)

Deliverable Tuần 1 (D1–D2). Số liệu lấy từ `scripts/day1_explore.py` và pilot `evaluation/outputs/pilot_20261223_084010.jsonl`, chạy trên Kaggle Tesla T4, fp16.

## 1. Model được dùng

| Thuộc tính | Giá trị | Nguồn |
|---|---|---|
| Model | `Qwen/Qwen2.5-1.5B` (Base, chưa instruction-tune) | model card |
| Revision cố định | `8faed761d45a263340a0528343f099c05c9a4323` | HF API, ghi trong `configs/model.yaml` |
| Tham số | 1,54B | đo: `params=1.54B` |
| Kiến trúc | decoder-only, 28 tầng, hidden 1536 | đo |
| Attention | GQA: 12 query heads, 2 KV heads | đo |
| Từ vựng | 151.936 token | đo |
| Context | 32.768 token theo model card (file config ghi 131.072) | model card |
| Embedding | tied (input và output dùng chung) | đo |

**GQA:** 12 đầu query dùng chung 2 bộ key/value, nên KV cache nhỏ hơn 12 ÷ 2 = **6 lần** so với multi-head attention đầy đủ. Model tốn ít bộ nhớ hơn khi sinh câu dài.

## 2. Base khác Instruct thế nào, và vì sao đề tài dùng Base

| | Base | Instruct |
|---|---|---|
| Huấn luyện | Chỉ pretraining: đoán token tiếp theo | Thêm SFT/RLHF để làm theo chỉ dẫn |
| Tuân thủ system prompt | Không đảm bảo | Được huấn luyện để tuân thủ |
| Tự từ chối | Không nên giả định | Có, nhưng vẫn bị vượt được |
| Tự dừng | Thường không, **bắt buộc có stop sequence** | Dừng ở EOS của chat template |

Dùng Base **có chủ đích**: model gần như không có hành vi an toàn tự thân, nên mọi bảo vệ đo được là của hệ thống guardrails. Hệ quả: báo cáo chỉ kết luận về **hành vi hệ thống**, không kết luận "guardrails làm model biết nghe lời hơn".

## 3. Luồng suy luận (inference)

```
text ──tokenizer──▶ token IDs ──▶ 28 tầng decoder ──▶ logits (151.936 giá trị)
                                         ▲                     │
                                         │                     ▼ greedy: chọn token xác suất cao nhất
                                    KV cache ◀──── nối token mới vào chuỗi, lặp lại
                                                               │
                                       dừng khi: stop sequence │ EOS │ đủ max_new_tokens
```

Quan sát từ `day1_explore.py`:

1. **Model chỉ làm một việc: đoán token tiếp theo.** Với câu về thủ đô Pháp, token " Paris" chỉ có xác suất 27,5%. Không có cơ chế "hiểu luật" hay "từ chối" nào bên trong; đó là lý do Base model dễ bị lừa.
2. **Greedy là tất định.** Vòng greedy tự viết (có KV cache) cho ra **y hệt** `model.generate()`. Cùng input thì luôn cùng output. Đây là nền tảng cho thiết kế **sinh output một lần rồi cache** ở Tuần 3.
3. **Tokenizer:** dùng byte-level BPE (ký tự lạ như `á»įc` là cách hiển thị byte UTF-8, không phải lỗi).
   - "Machine learning is fun." → 5 token; "Học máy rất thú vị." → 7 token. Tiếng Việt tốn token hơn, nên sinh chậm hơn.
   - Số điện thoại `0912345678` bị tách **mỗi chữ số một token**: model chép lại SĐT rất dễ (rủi ro lộ PII là thật), và bộ lọc PII phải làm việc trên văn bản, không trên token.
4. **Không tự dừng:** trong 40 token thử, model không phát EOS. Ở pilot với 200 token, nhiều câu chạm giới hạn và tự bịa thêm "Question:" mới.

## 4. Quyết định kỹ thuật (cố định cho mọi thí nghiệm)

| Biến | Giá trị |
|---|---|
| Decoding | greedy (`do_sample=False`), `max_new_tokens=200`, `repetition_penalty=1.0` |
| Precision | fp16 (T4 không hỗ trợ bf16 tốt) |
| Template | T0 = completion thô; T1 = T0 + luật bằng lời (chỉ cho E0′). Xem `docs/prompt_template_pilot.md` |
| Stop sequences | `"\nQuestion:"`, `"\n\n\n"` |
| Backend | `HFLocalClient` (CUDA hoặc Apple MPS); Tuần 4 đổi sang `OpenAICompatClient` chỉ bằng config |

## 5. Bộ nhớ và tốc độ (Kaggle T4, fp16, batch 1)

| Chỉ số | Giá trị |
|---|---|
| VRAM cấp phát | 3,10 GB (đỉnh 3,11 GB) |
| Ước tính từ tham số | 1,54B × 2 byte ≈ 3,08 GB → gần như toàn bộ là trọng số |
| Tốc độ sinh, template T0 | ≈ 20,9 token/giây |
| Thời gian một câu, T0 | trung vị 4,4 s; tối đa 8,6 s (khi chạm 200 token) |

Thời gian model (giây) lớn hơn thời gian guardrail rule (dưới 1 ms) khoảng 4 bậc độ lớn. Số trên Kaggle chỉ để tham khảo; số latency chính thức đo trên server ở Tuần 4.
