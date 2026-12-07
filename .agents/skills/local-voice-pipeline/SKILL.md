---
name: local-voice-pipeline
description: Implement and verify offline speech engines and WAV generation for the studio.
---

# Local Voice Pipeline

Integrate voices in `studio/audio.py`. Keep Kokoro on CPU and use bounded threads. Use duration-enabled Kokoro for scene-length reads, and verify the phoneme groups match the source words before placing caption boundaries. Fall back to short synthesized phrases when alignment fails. Record voice, language and weight provenance. Windows speech is the local fallback.
