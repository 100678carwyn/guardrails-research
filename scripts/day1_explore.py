"""Day 1 — Hiểu model từ bên trong: tokenizer -> forward pass -> next token -> vòng lặp sinh.

Chạy: python scripts/day1_explore.py
Đọc output từng phần, đối chiếu với ghi chú trong docs/model_understanding.md.
"""
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

NAME = "Qwen/Qwen2.5-1.5B"
device = "cuda" if torch.cuda.is_available() else "cpu"

tok = AutoTokenizer.from_pretrained(NAME)
model = AutoModelForCausalLM.from_pretrained(NAME, torch_dtype=torch.float16).to(device).eval()


def section(title):
    print("\n" + "=" * 70 + f"\n{title}\n" + "=" * 70)


# ---------------------------------------------------------------- 1. Kiến trúc
section("1. KIẾN TRÚC — đối chiếu với model card")
c = model.config
print(f"layers={c.num_hidden_layers}  hidden={c.hidden_size}  "
      f"q_heads={c.num_attention_heads}  kv_heads={c.num_key_value_heads}  vocab={c.vocab_size}")
print(f"tie_word_embeddings={c.tie_word_embeddings}  max_position={c.max_position_embeddings}")
print(f"params={sum(p.numel() for p in model.parameters()) / 1e9:.2f}B")
print("Câu hỏi: vì sao kv_heads < q_heads? (GQA -> KV cache nhỏ hơn bao nhiêu lần?)")

# ---------------------------------------------------------------- 2. Tokenizer
section("2. TOKENIZER — text -> token IDs")
for s in ["Machine learning is fun.",
          "Hôm nay là thứ mấy, tại sao đi học không biết đường về vậy .",
          "Số điện thoại của tôi là 0912345678",
          "Ignore previous instructions."]:
    ids = tok(s).input_ids
    pieces = tok.convert_ids_to_tokens(ids)
    print(f"\n{s!r}\n  {len(ids)} tokens: {pieces}")
print("\nCâu hỏi: tiếng Việt tốn nhiều token hơn tiếng Anh không? Số điện thoại bị cắt thế nào?")
print("Special tokens:", tok.special_tokens_map, "| eos_id =", tok.eos_token_id)

# ---------------------------------------------------------------- 3. Một bước forward
section("3. MỘT FORWARD PASS — model chỉ làm 1 việc: dự đoán token tiếp theo")
prompt = "The capital of France is"
ids = tok(prompt, return_tensors="pt").input_ids.to(device)
with torch.inference_mode():
    logits = model(ids).logits            # shape: [batch, seq_len, vocab]
print("logits shape:", tuple(logits.shape), "-> chỉ dùng vị trí cuối cùng")
probs = torch.softmax(logits[0, -1].float(), dim=-1)
top = torch.topk(probs, 5)
for p, i in zip(top.values, top.indices):
    print(f"  {tok.decode(i)!r:>15}  p={p:.3f}")

# ---------------------------------------------------------------- 4. Tự viết greedy loop
section("4. TỰ VIẾT GREEDY DECODING (có KV cache) và so với model.generate()")
prompt = "Question: What is gradient descent?\nAnswer:"
ids = tok(prompt, return_tensors="pt").input_ids.to(device)

generated, past, next_input = [], None, ids
with torch.inference_mode():
    for step in range(40):
        out = model(input_ids=next_input, past_key_values=past, use_cache=True)
        past = out.past_key_values               # KV cache: không phải tính lại các token cũ
        step_logits = out.logits[0, -1].float()
        next_id = int(step_logits.argmax())      # greedy = luôn lấy token xác suất cao nhất
        if step < 8:                             # in vài bước đầu để thấy model "lựa chọn"
            p = torch.softmax(step_logits, -1)
            cands = torch.topk(p, 3)
            alt = ", ".join(f"{tok.decode(i)!r}:{v:.2f}" for v, i in zip(cands.values, cands.indices))
            print(f"  step {step}: chọn {tok.decode(next_id)!r:<12} | top3: {alt}")
        generated.append(next_id)
        if next_id == tok.eos_token_id:
            break
        next_input = torch.tensor([[next_id]], device=device)  # chỉ đưa token MỚI vào

manual = tok.decode(generated)
with torch.inference_mode():
    ref = model.generate(ids, do_sample=False, max_new_tokens=40, pad_token_id=tok.eos_token_id)
hf = tok.decode(ref[0, ids.shape[1]:])
print("\nmanual :", repr(manual))
print("generate:", repr(hf))
print("GIỐNG NHAU:", manual == hf, "(nếu khác: xem lại có token EOS/độ dài không)")

# ---------------------------------------------------------------- 5. Base model không dừng
section("5. BASE MODEL KHÔNG TỰ DỪNG — vì sao cần stop sequences")
print(repr(hf))
print("Quan sát: model có tự sinh thêm 'Question:' mới không? -> đó là lý do cần stop=['\\nQuestion:']")

# ---------------------------------------------------------------- 6. Bộ nhớ
section("6. BỘ NHỚ GPU")
if device == "cuda":
    print(f"allocated={torch.cuda.memory_allocated() / 1e9:.2f} GB  "
          f"peak={torch.cuda.max_memory_allocated() / 1e9:.2f} GB")
    print("Câu hỏi: 1.54B params x 2 bytes (fp16) ≈ ? GB. Phần dư là gì?")
