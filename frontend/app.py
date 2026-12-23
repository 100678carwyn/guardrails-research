"""Chat UI (Gradio) — chỉ nói chuyện với API qua HTTP, không import model.

    python frontend/app.py                 # local: http://127.0.0.1:7860
    python frontend/app.py --share         # Kaggle: tạo link public tạm thời
"""
import argparse
import json
import os

import gradio as gr
import requests

API = os.getenv("API_URL", "http://127.0.0.1:8000")


def experiments():
    try:
        return requests.get(f"{API}/health", timeout=5).json().get("experiments") or ["E0"]
    except Exception:
        return ["E0"]


def ask(message, history, experiment_id):
    r = requests.post(f"{API}/chat", json={"message": message, "experiment_id": experiment_id}, timeout=300)
    r.raise_for_status()
    d = r.json()
    status = " · ".join(f"{k.split('_', 1)[0].upper()}:{v['status']}" for k, v in d["layers"].items())
    trace = {
        "trace_id": d["trace_id"],
        "final_action": d["final_action"],
        "blocked_by": d["blocked_by"],
        "layers": status,
        "model": d["model"],
        "total_latency_ms": d["total_latency_ms"],
    }
    history = history + [{"role": "user", "content": message},
                         {"role": "assistant", "content": d["output"] or "(empty output)"}]
    return history, json.dumps(trace, indent=2, ensure_ascii=False), ""


with gr.Blocks(title="Guardrails Research") as demo:
    gr.Markdown("## Guardrails Research — Qwen2.5-1.5B Base")
    with gr.Row():
        with gr.Column(scale=3):
            exp = gr.Dropdown(experiments(), value="E0", label="Experiment")
            chat = gr.Chatbot(type="messages", height=480)
            box = gr.Textbox(placeholder="Nhập câu hỏi…", label="Message")
        with gr.Column(scale=2):
            trace = gr.Code(label="Guardrail trace", language="json")
    box.submit(ask, [box, chat, exp], [chat, trace, box])

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--share", action="store_true")
    ap.add_argument("--port", type=int, default=7860)
    a = ap.parse_args()
    demo.launch(share=a.share, server_name="0.0.0.0", server_port=a.port)
