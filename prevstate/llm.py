"""Local, CPU-only summarizer via llama-cpp-python. Built for sub-1.2B Q4_K_M GGUF models
(Qwen3-0.6B, Qwen3.5-0.8B, Llama-3.2-1B-Instruct, Gemma-3-1B-it). The model is loaded only for the
duration of one save call and released immediately (nothing stays resident).

Config: [summary] model = "path/to/model.gguf", threads = 0 (auto), max_tokens = 150
"""
import gc
import os
import re

SYSTEM = ("You write ultra-short handoff notes for someone resuming work. Use ONLY the facts given. "
          "Reply in exactly this format, max 2 short bullets per section, no preamble:\n"
          "What was happening:\n- ...\nWhat happened:\n- ...\nNext steps:\n- ...")

_HEADS = (("doing", r"what was happening"), ("done", r"what happened"), ("todo", r"next steps?|remaining"))


def model_path(cfg):
    p = (cfg or {}).get("summary", {}).get("model", "")
    return os.path.expanduser(p) if p else ""


def available(cfg):
    """(ok, reason). ok only if a model file is configured/exists and llama_cpp imports."""
    p = model_path(cfg)
    if not p:
        return False, "no [summary] model configured"
    if not os.path.isfile(p):
        return False, f"model file not found: {p}"
    try:
        import llama_cpp  # noqa: F401
    except Exception:
        return False, "llama-cpp-python not installed (pip install llama-cpp-python)"
    return True, ""


def parse_sections(text):
    """Split model output into doing/done/todo bullets. Returns None if no section was found."""
    text = re.sub(r"<think>.*?</think>", "", text or "", flags=re.S).strip()
    out, cur = {"doing": "", "done": "", "todo": ""}, None
    for line in text.splitlines():
        s = line.strip().strip("*#").strip()
        key = next((k for k, pat in _HEADS if re.match(rf"^({pat})\s*:?\s*$", s, re.I)), None)
        if key:
            cur = key
        elif cur and s:
            out[cur] += ("" if not out[cur] else "\n") + (s if s.startswith(("-", "•")) else f"- {s}")
    return out if any(out.values()) else None


def summarize(context, cfg, llama_cls=None):
    """Run the model once on `context`; returns {'doing','done','todo','mode':'llm'} or raises."""
    if llama_cls is None:
        from llama_cpp import Llama as llama_cls
    c = (cfg or {}).get("summary", {})
    threads = c.get("threads") or max(1, (os.cpu_count() or 2) // 2)
    llm = llama_cls(model_path=model_path(cfg), n_ctx=1024, n_gpu_layers=0, n_threads=threads,
                    verbose=False, use_mmap=True)
    try:
        msgs = [{"role": "system", "content": SYSTEM},
                {"role": "user", "content": f"{context}\n\n/no_think"}]  # /no_think = Qwen3 non-thinking mode
        res = llm.create_chat_completion(messages=msgs, max_tokens=int(c.get("max_tokens", 150)), temperature=0.2)
        text = res["choices"][0]["message"]["content"]
    finally:
        del llm
        gc.collect()  # drop the weights now; nothing stays in RAM after save
    parsed = parse_sections(text)
    if not parsed:
        raise ValueError("model output had no recognizable sections")
    return {**parsed, "mode": "llm"}
