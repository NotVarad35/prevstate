"""Handoff summary (what was happening / what happened / next). Runs last so it sees everything."""
from .. import summarizer
from .base import Provider


class SummarizerProvider(Provider):
    name = "summarizer"

    def collect(self, snap, ctx):
        s = summarizer.no_ai_summary(snap, ctx.note)
        if ctx.note:
            s["note"] = ctx.note
        return {"summary": s}
