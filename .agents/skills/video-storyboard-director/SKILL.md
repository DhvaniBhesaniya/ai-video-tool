---
name: video-storyboard-director
description: Maintain the studio’s validated scene planning and Ollama storyboard contract.
---

# Video Storyboard Director

Edit `studio/storyboard.py` for the public contract and `studio/director.py` for Ollama. Keep the script and timings application-owned. Accept only registered templates, props and actions in scene order. Verify exact scene counts, both installed model tiers and the offline fallback. Regenerate `schemas/storyboard.schema.json` from `Storyboard.model_json_schema()` when the contract changes.
