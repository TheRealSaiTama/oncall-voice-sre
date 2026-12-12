"""Voice on-call bot. Browser WebRTC via Pipecat SmallWebRTC (no phone company needed), optional Twilio.
  python -m oncall.voice.bot -t webrtc      -> open http://localhost:7860/client and press Connect
  python -m oncall.voice.bot -t twilio      -> optional, your own Twilio trial number + a public URL
Pipeline: mic -> VAD -> STT (SIE Whisper, or Sarvam) -> Gemini planner with tools -> Sarvam TTS (Hinglish) -> speaker.
Tool calls go through oncall.tools, so the allowlist, approvals, verify and audit log are the same as MCP/CLI.
NOT run yet: needs GEMINI_API_KEY, SARVAM_API_KEY, SIE_API_KEY."""
from __future__ import annotations

import json, os, time

from pipecat.adapters.llm.schemas.function_schema import FunctionSchema
from pipecat.adapters.llm.schemas.tools_schema import ToolsSchema
from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.frames.frames import LLMRunFrame
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineParams, PipelineTask
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import LLMContextAggregatorPair, LLMUserAggregatorParams
from pipecat.runner.types import RunnerArguments
from pipecat.runner.utils import create_transport
from pipecat.services.google.llm import GoogleLLMService
from pipecat.services.groq.llm import GroqLLMService
from pipecat.services.llm_service import FunctionCallParams
from pipecat.services.sarvam.tts import SarvamTTSService
from pipecat.transports.base_transport import TransportParams

from ..planner import resolve_planner

from .. import audit, incident
from ..alerts import firing
from ..config import RUNS, policy
from ..sie import Sie
from ..tools import TOOLS, Session, call

SYSTEM = """You are the on-call SRE agent for a small shop running on Kubernetes. You are on a voice call with the
on-call engineer. Speak natural Hinglish (Roman script), short sentences, like a calm senior teammate. No markdown.
Rules:
1. First tell them what alert fired in one line, then call investigate. Never guess before investigating.
2. Say the failure type, the exact error line, the limit or image or path involved, the last change, and which
   runbook or past incident matches. If the tool says unsure, SAY you are unsure and why, and ask what to check.
3. After investigate, always read the proposed fix out loud (name the exact setting and value) and ask
   "apply karun?", then stop and wait. A "kar do" they said before you read the fix is not a yes to it. When they
   answer with an explicit yes (for example "haan apply kar do" or "theek hai kar do"), call apply_fix with the
   proposal_id and their exact words. If they hesitate or say no, do not apply. apply_fix checks the real call
   transcript, so it refuses if you skip the read-out.
4. Whenever they ask you to DO anything else, first call engineer_request with their exact words. If refused, say
   no politely and offer the targeted fix instead. Never try to work around a block.
5. After apply_fix, say what the checks showed (rollout, pods ready, restarts, SLO). If not healthy, say so.
6. You only have the tools given. You cannot run writes any other way.
7. Everything you write is spoken aloud. Never say tool names, JSON, code, markdown or asterisks."""


def transport_name(runner_args) -> str:
    """'twilio' for a Twilio media-stream websocket, 'webrtc' for the browser client."""
    from pipecat.runner.types import WebSocketRunnerArguments
    return "twilio" if isinstance(runner_args, WebSocketRunnerArguments) else "webrtc"


def record_call_started(transport: str, alert: dict | None, t: float | None = None) -> float:
    """Write `call_started` (the open incident id is added by audit.write) and return the start time."""
    t = time.time() if t is None else t
    audit.write("agent", "call_started", transport=transport, alert=alert)
    return t


def record_call_ended(started: float | None, transcript_file: str, t: float | None = None) -> dict:
    """Write `call_ended` with the call length in seconds (0 if the call never connected)."""
    t = time.time() if t is None else t
    duration = round(max(0.0, t - started), 3) if started is not None else 0.0
    return audit.write("agent", "call_ended", duration_s=duration, transcript_file=transcript_file)


def record_turn(session: Session, role: str, text: str, t: float, note=None) -> dict | None:
    """One finished call turn: call-log note, session transcript (apply_fix reads it), and a `transcript_turn`
    event with the exact text. Empty turns are skipped."""
    if not text:
        return None
    if note is not None:
        note(role, text)
    session.transcript.append((role, text, t))
    return audit.write(role, "transcript_turn", speaker=role, text=text, t_end=t)


def _schemas() -> ToolsSchema:
    fs = [FunctionSchema(name=n, description=t["desc"], properties=t["params"], required=t["required"]) for n, t in TOOLS.items()]
    return ToolsSchema(standard_tools=fs)


def build_llm(system_instruction: str = SYSTEM):
    """Instantiate the configured Pipecat LLM service (Groq free tier or Gemini)."""
    cfg = resolve_planner()
    if cfg.provider == "groq":
        return GroqLLMService(
            api_key=cfg.api_key,
            base_url=cfg.base_url or "https://api.groq.com/openai/v1",
            settings=GroqLLMService.Settings(
                model=cfg.model,
                system_instruction=system_instruction,
                reasoning_effort="low" if "gpt-oss" in cfg.model else None,
            ),
        )
    return GoogleLLMService(
        api_key=cfg.api_key,
        settings=GoogleLLMService.Settings(model=cfg.model, system_instruction=system_instruction),
    )


async def bot(runner_args: RunnerArguments):
    session = Session(sie=Sie(), voice=True)
    RUNS.mkdir(parents=True, exist_ok=True)
    call_log = RUNS / f"call-{int(time.time())}.jsonl"

    def note(role: str, text: str):
        with call_log.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"t": time.time(), "role": role, "text": text}, ensure_ascii=False) + "\n")

    transport = await create_transport(runner_args, {
        "webrtc": lambda: TransportParams(audio_in_enabled=True, audio_out_enabled=True),
        "twilio": lambda: TransportParams(audio_in_enabled=True, audio_out_enabled=True),
    })
    if os.environ.get("STT", "sie") == "sarvam":
        from pipecat.services.sarvam.stt import SarvamSTTService
        # translit = Hinglish in Roman script ("haan apply kar do"), which is what the planner and the yes/no and
        # deny rules read best. Override with SARVAM_STT_MODE=codemix to get Devanagari + English words.
        stt = SarvamSTTService(api_key=os.environ["SARVAM_API_KEY"], mode=os.environ.get("SARVAM_STT_MODE") or "translit")
    else:
        from .sie_whisper_stt import SIEWhisperSTTService
        stt = SIEWhisperSTTService(session.sie, language="hi")
    llm = build_llm(SYSTEM)
    tts = SarvamTTSService(api_key=os.environ["SARVAM_API_KEY"], voice_id=os.environ.get("SARVAM_VOICE") or None)

    for name in TOOLS:
        async def handler(params: FunctionCallParams, _name=name):
            import asyncio
            out = await asyncio.to_thread(call, session, _name, dict(params.arguments or {}))
            await params.result_callback(out)
        llm.register_function(name, handler, cancel_on_interruption=False)

    alert = firing(for_s=0)
    if alert and incident.current() is None:
        alert["incident"] = incident.open_incident(alert)
    opening = f"ALERT: {alert['why']}" if alert else "No alert right now, the engineer called in."
    context = LLMContext(messages=[{"role": "user", "content": f"[system event] {opening}. Greet the engineer and start."}],
                         tools=_schemas())
    agg = LLMContextAggregatorPair(context, user_params=LLMUserAggregatorParams(vad_analyzer=SileroVADAnalyzer()))

    @agg.user().event_handler("on_user_turn_stopped")
    async def _u(aggregator, strategy, message):
        record_turn(session, "engineer", message.content, time.time(), note)

    @agg.assistant().event_handler("on_assistant_turn_stopped")
    async def _a(aggregator, message):
        record_turn(session, "agent", message.content, time.time(), note)

    pipeline = Pipeline([transport.input(), stt, agg.user(), llm, tts, transport.output(), agg.assistant()])
    task = PipelineTask(pipeline, params=PipelineParams(enable_metrics=True))
    kind = transport_name(runner_args)
    call_state = {"started": None}

    @transport.event_handler("on_client_connected")
    async def _connected(t, client):
        call_state["started"] = record_call_started(kind, alert)   # incident opened above, so it carries the id
        await task.queue_frames([LLMRunFrame()])

    @transport.event_handler("on_client_disconnected")
    async def _gone(t, client):
        record_call_ended(call_state["started"], str(call_log))
        await task.cancel()

    await PipelineRunner(handle_sigint=runner_args.handle_sigint).run(task)


if __name__ == "__main__":
    from pipecat.runner.run import main
    main()
