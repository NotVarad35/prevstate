"""Handoff summary (what was happening / what happened / next). Runs last so it sees everything."""
from .. import llm, summarizer
from .base import Provider


class SummarizerProvider(Provider):
    name = "summarizer"

    def __init__(self, llama_cls=None):
        self._llama_cls = llama_cls  # test seam

    def collect(self, snap, ctx):
        s = summarizer.no_ai_summary(snap, ctx.note)  # always computed: instant fallback
        if ctx.ai:
            ok, why = llm.available(ctx.cfg) if self._llama_cls is None else (True, "")
            if not ok:
                s["ai_skipped"] = why
            else:
                try:
                    s.update(llm.summarize(summarizer.build_context(snap, ctx.note), ctx.cfg, self._llama_cls))
                except Exception as e:  # model trouble must never block a save
                    s["ai_skipped"] = f"{type(e).__name__}: {e}"
        if ctx.note:
            s["note"] = ctx.note
        return {"summary": s}
