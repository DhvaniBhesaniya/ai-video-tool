---
name: caption-aligner
description: Maintain phrase-aligned captions, external audio timing, SRT output and caption safe areas.
---

# Caption Aligner

Keep captions in script order. For generated narration, convert cumulative WAV sample counts to integer frame boundaries in `studio/audio.py`. For recordings, distinguish estimated timing from verified speech alignment. Keep SRT writing in `studio/render.py` and check positive, contiguous cues with tests.
