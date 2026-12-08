# Prompt Script guide

Paste a production prompt into the **Script** box and click **Update storyboard** or **Export MP4**. The studio uses the quoted
dialogue or `NARRATION` lines for speech and captions. The brief supplies the visuals, audio settings, and timing. You can also
paste a plain narration script.

## Markdown production brief

Label each scene and give it a consecutive time range when you need exact editorial timing. Use quoted dialogue or a `Voiceover:`
line within each scene. The studio keeps each authored scene together even when its narration has several sentences.

```text
**Title: A Little Tree** **Visual Style:** Whiteboard with green leaves and warm yellow sunlight.
**Scene 1 (0–5 seconds)** "The little tree reached toward the sun."
**Scene 2 (5–12 seconds)** "It rested under the rain. Its roots began to grow."
Final on-screen text: **Grow at your own pace.**
**Audio Direction:** Warm narration, gentle piano and light rainfall.
**Video Format:** Vertical 9:16, 1080 × 1920, with subtitles.
```

After updating the storyboard, click **Play with audio** to hear the narration, music, and scene effects against the timed
animation. **Play silently** runs the storyboard animation immediately.

## Full example

```text
---
title: The Last Train
format: 9:16               # 16:9 | 9:16 | shorts | landscape | portrait
resolution: 1080p          # 720p | 1080p
style: cinematic           # cinematic | motion graphics | whiteboard | kinetic | stickman
captions: karaoke          # clean | karaoke | pop | boxed | one_word | off
voice: kokoro/michael      # kokoro | kokoro/michael | kokoro/emma | windows | none
music: calm                # calm | upbeat | wonder | piano | none
length: 1:30               # Sets the audio length for untimed scripts between 60 and 300 seconds
direction: auto            # auto | a card id from the Visuals tab | your own words
mood: dark, slow, tense
palette: desaturated teal and amber
avoid: gore, real faces, logos
---
## Scene 1 (hook)
NARRATION: It was 11:47 PM when the last train left the station.
VISUAL: empty platform at night, fog, a single flickering lamp
CAMERA: slow push in
TRANSITION: fade
TEXT: 11:47 PM
SEARCH: foggy train platform night; old station lamp

## Scene 2
NARRATION: Nobody saw the man who stepped off it.
VISUAL: silhouette walking away down dark tracks
CAMERA: pan left
TRANSITION: cut
```

## Scene lines

| Line | Meaning | Values |
| --- | --- | --- |
| `NARRATION:` (or `VO:`) | The words spoken and captioned. Required for every scene. | Any language, including Hindi. |
| `VISUAL:` (or `SHOW:`) | What the viewer should see. Guides the AI director and becomes the stock-photo search when `SEARCH` is missing. | Plain description. |
| `CAMERA:` | Movement on the photo. | push in, pull out, pan left, pan right, static |
| `TRANSITION:` | How the scene starts. | cut, fade, slide, zoom, flash |
| `TEXT:` | Short on-screen headline (60 characters max). | Plain text. |
| `SEARCH:` | Exact stock-photo searches, separated by `;`. | Up to 4. |

Anything you leave out is chosen by the director. Lines like `SFX:` are accepted and ignored for now.
The front-matter format can split narration into multiple shots at sentence boundaries. Those shots share the visual notes and
camera. The first shot gets the transition and headline.

## Creative direction

- `direction: auto` picks the best matching card from the curated library for your script.
- `direction: <card-id>` uses a specific card (see **Visuals → Creative direction**).
- `direction: warm, hopeful, sunrise colours` uses your own words.
- `mood`, `palette` and `avoid` are added to whichever direction you choose.

## Then

1. Press **Update storyboard**. The Auto director plans every scene with the best AI available.
2. In **Visuals**, press **Find stock images for all scenes**. Tick documentary sources for history, museums or places.
3. Review each scene (swap images, change camera), then **Export**.
