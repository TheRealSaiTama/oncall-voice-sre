"""Pipecat STT that sends each VAD segment (WAV) to Whisper on SIE. Batch per utterance, not streaming, so
expect 1 to 3 s extra per turn once the model is warm (NOT measured yet). If that is too slow live, run with
STT=sarvam and keep SIE Whisper for the post-call transcript and timeline."""
from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator

from pipecat.frames.frames import ErrorFrame, Frame, TranscriptionFrame
from pipecat.services.stt_service import SegmentedSTTService
from pipecat.utils.time import time_now_iso8601

from ..sie import Sie


class SIEWhisperSTTService(SegmentedSTTService):
    def __init__(self, sie: Sie, language: str = "hi", **kwargs):
        super().__init__(**kwargs)
        self._sie = sie
        self._language = language

    async def run_stt(self, audio: bytes) -> AsyncGenerator[Frame | None, None]:
        try:
            text = await asyncio.to_thread(self._sie.transcribe, audio, "wav", self._language)
        except Exception as e:  # keep the call alive, the planner can ask the engineer to repeat
            yield ErrorFrame(f"SIE Whisper failed: {e}")
            return
        if text:
            yield TranscriptionFrame(text, "engineer", time_now_iso8601())
