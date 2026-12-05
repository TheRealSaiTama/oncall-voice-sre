# OnCall Voice SRE Pitch Deck

Editorial Light / Swiss Clean 16:9 presentation deck and PDF export for **Superlinked x GeekRoom Infer-a-Thon (Track 2: Agentic Engineering)**.

## Files
- `index.html`: Self-contained 11-slide presentation deck aligned with `D:\Projects\oncall-voice-sre`.
- `pitch-deck.pdf`: 16:9 landscape PDF exported directly from `index.html`.

## Presenter Controls
- `Right Arrow` / `Space` / `PageDown`: Next slide
- `Left Arrow` / `PageUp`: Previous slide
- `O` or `G`: Open slide overview grid
- `N`: Toggle speaker talk track notes
- `F`: Enter fullscreen mode
- `P`: Print or save as 16:9 PDF

## Accuracy & Truthfulness Notes
- Framed strictly as **planned/target workflow** for features not yet executed live (SIE live calls, voice calls, and evaluation runs).
- Matches `policy.yaml` and `README.md` in `oncall-voice-sre`: `knowledgator/gliclass-instruct-large-v1.0`, `urchade/gliner_multi-v2.1`, `BAAI/bge-m3`, `Qwen/Qwen3-Reranker-0.6B`, `Qwen/Qwen3Guard-Gen-4B`, `Qwen/Qwen3.8-27B-FP8`, `openai/whisper-large-v3-turbo`, 20-request HTTP SLO probe, `CACHE_WARM_MB` OOM fault (`RB-002`), liveness probe (`RB-004`), and `42` frozen faults (`12 dev | 30 held-out`).
- Evaluation metrics remain `TBD` until `eval/collect.py` and `eval/score.py` run live.
