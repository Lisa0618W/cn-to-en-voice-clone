---
name: cn-to-en-voice-clone
version: "1.0.0"
display_name: "中转英原声克隆配音"
display_name_en: "CN-to-EN Voice Clone"
description: "Convert Chinese speech files (video or audio) into natural English speech using the speaker's own cloned voice timbre locally on macOS/Linux with free open-source Chatterbox Turbo and FFmpeg. Use whenever the user asks to translate or dub a Chinese video or audio into English with their own voice, clone their voice for English narration, improve voice similarity or naturalness, or run local Chinese-to-English voice localization without paid cloud accounts."
description_zh: "基于免费开源的 Chatterbox Turbo 与 FFmpeg，在本地将中文语音或视频文件转为自然流畅、保留本人原声音色的英文配音，无需付费云端账号。适用于中文口播转英文出海、个人声音克隆配音及自然度调优。"
description_en: "Convert Chinese speech files (video or audio) into natural English speech using your own cloned voice timbre locally with free open-source Chatterbox Turbo and FFmpeg, with zero paid cloud accounts required."
---
# CN-to-EN Voice Clone

Convert Chinese audio or video files into fluent, natural English speech that preserves the speaker's own voice timbre locally using free open-source Chatterbox Turbo and FFmpeg, with zero paid third-party cloud accounts required.

## When to Use

- The user provides a Chinese video (`.mp4`, `.mov`) or audio (`.wav`, `.mp3`, `.m4a`) file and wants an English audio track or dubbed video in their own voice.
- The user wants to build a clean voice reference sample from their own recordings to maximize timbre similarity.
- The user wants to refine English pacing, intonation, pronunciation, or broadcast loudness on cloned speech.

## Inputs

- `source_media`: Path to the user's Chinese video or audio file (or an existing English script JSON).
- `voice_ref` (optional): Path to a clean 6 to 10 second mono 24 kHz WAV reference clip of the speaker's voice. Prefer an English-speaking clip of the same speaker when available; otherwise extract from the cleanest part of the Chinese recording.

## Steps

### 1. Prepare a Clean Voice Reference Sample

- If the user has a clean English-speaking recording of themselves, extract an 8 to 10 second echo-free, background-free solo clip (native English samples yield significantly higher accent and vowel fidelity than cross-lingual Chinese samples). Otherwise extract 8 to 10 seconds from the cleanest portion of the Chinese source.
- Convert to mono 24 kHz 16-bit PCM WAV with FFmpeg using gentle cleanup only:

```bash
ffmpeg -y -ss <start_sec> -t 9.5 -i <input_media> \
  -vn -ac 1 -ar 24000 \
  -af "highpass=f=75,alimiter=limit=0.89" \
  -c:a pcm_s16le voice_ref.wav
```

- Audibly verify `voice_ref.wav` before cloning. Avoid heavy noise suppression or aggressive compression that strips vocal timbre.

### 2. Adapt the Script into Natural Spoken English

- Transcribe or read the Chinese source and rewrite it into idiomatic, conversational English (never literal word-for-word translation).
- Split the script into short breath-sized segments of 1 to 2 sentences (roughly 12 to 26 words per segment) saved as a JSON list (see `examples/sample_script.json`). Short segments prevent prosody drift and end-of-sentence flattening.
- Spell out symbols, numbers, and abbreviations as spoken words where helpful (for example, write "ten X" instead of "10x", "one billion dollars" instead of "$1B", "two point seven times" instead of "2.7x").

### 3. Clone Voice Locally with Chatterbox Turbo

- Run `scripts/clone_cn_to_en.py` in a Python 3.11 virtual environment with `chatterbox-tts`, `torch>=2.16`, `torchaudio>=2.11`, and `soundfile`:

```bash
python scripts/clone_cn_to_en.py \
  --ref ./voice_ref.wav \
  --script ./examples/sample_script.json \
  --out ./output_en \
  --threads 6
```

- Pass `--offline` on subsequent runs once `ResembleAI/chatterbox-turbo` weights are cached locally.
- The script outputs individual segment WAVs (`en_seg_00.wav`, ...), a timestamp manifest (`timings.json`), and a broadcast-mastered concatenated track (`en_voice_master.mp3`).

### 4. Audible QA and Selective Re-Generation

- Audibly inspect the first generated segment before processing long batches, and spot-check transitions after completion.
- If any single segment sounds flat, rushed, or mispronounced, edit that line in the JSON and re-run only the affected segment (`--only-idx <N>`) instead of regenerating the full batch.

### 5. Broadcast-Loud Mastering and Optional Video Mux

- Mastered audio applies `highpass=f=75`, gentle 3.2 kHz presence EQ (`+1.8 dB`), light compression (`threshold=-16dB:ratio=2.2:makeup=3dB`), and linear limiting (`alimiter=limit=0.92`).
- When mixing voice with background music via FFmpeg `amix`, always pass `normalize=0` so FFmpeg does not silently attenuate voice volume by 6 dB or more:

```bash
ffmpeg -y -i en_voice_master.wav -stream_loop -1 -i bgm.mp3 \
  -filter_complex "[1:a]volume=0.055[bgm];[0:a][bgm]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,alimiter=limit=0.92[a]" \
  -map "[a]" -ar 44100 -ac 2 -c:a aac -b:a 192k final_mix.m4a
```

- Verify final loudness with `ffmpeg -i <file> -vn -af volumedetect -f null -` so `mean_volume` sits cleanly around -20 to -16 dB with zero clipping.

## Gotchas

- **FFmpeg `amix` defaults to `normalize=1`**: Omitting `normalize=0` cuts voice volume dramatically compared to unmixed tracks.
- **FFmpeg `alimiter` takes linear amplitude (0.0625 to 1.0), not dB**: Always pass `limit=0.90` to `0.92`. Passing a negative dB string silently mutes audio.
- **macOS sandbox and Apple Silicon stability**: Use `torch>=2.16` on CPU (`device="cpu"`) to avoid `OMP: Error #179` shared memory crashes seen in `torch==2.6.0` and Metal sandbox failures. The bundled script automatically patches `perth.PerthImplicitWatermarker` to `perth.DummyWatermarker` if needed on macOS.
- **Keep segments concise**: Feeding >35 words into a single TTS call degrades timbre consistency and intonation.
