#!/usr/bin/env python3
"""Local Chinese-to-English voice cloning & broadcast mastering CLI.

Uses free open-source Chatterbox Turbo (ResembleAI/chatterbox-turbo) and FFmpeg.
Zero hardcoded paths, zero interactive input() calls.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time


def parse_args():
    p = argparse.ArgumentParser(
        description="Clone English speech segments from a clean voice reference WAV."
    )
    p.add_argument("--ref", required=True, help="Path to clean 6-10s mono 24kHz voice reference WAV.")
    p.add_argument("--script", required=True, help="Path to JSON file containing a list of English segment strings.")
    p.add_argument("--out", required=True, help="Output directory for WAV segments, timings.json, and mastered MP3.")
    p.add_argument("--pause-ms", type=int, default=120, help="Pause between segments in milliseconds (default: 120).")
    p.add_argument("--threads", type=int, default=6, help="CPU threads for PyTorch inference (default: 6).")
    p.add_argument("--device", default="cpu", choices=["cpu", "cuda"], help="Inference device (default: cpu).")
    p.add_argument("--only-idx", type=int, default=None, help="Re-generate only a single 0-based segment index.")
    p.add_argument("--offline", action="store_true", help="Set HF_HUB_OFFLINE=1 to use locally cached weights only.")
    p.add_argument("--skip-master", action="store_true", help="Skip FFmpeg concatenation and mastering step.")
    return p.parse_args()


def load_segments(script_path):
    with open(script_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, dict) and "segments" in data:
        data = data["segments"]
    if not isinstance(data, list) or not data:
        raise ValueError("Script JSON must be a non-empty list of strings.")
    return [str(x).strip() for x in data if str(x).strip()]


def master_audio(seg_files, out_dir, pause_ms):
    ffmpeg = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    if not shutil.which(ffmpeg) and not os.path.exists(ffmpeg):
        raise RuntimeError("ffmpeg not found in PATH or /opt/homebrew/bin/ffmpeg.")

    pause_sec = pause_ms / 1000.0
    inputs = []
    fc_parts = []
    labels = []

    for i, wav_path in enumerate(seg_files):
        inputs.extend(["-i", wav_path])
        fc_parts.append(f"[{i}:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo[a{i}]")
        labels.append(f"[a{i}]")
        if i < len(seg_files) - 1 and pause_sec > 0:
            fc_parts.append(f"aevalsrc=0:d={pause_sec:.3f}:s=44100:c=stereo[g{i}]")
            labels.append(f"[g{i}]")

    fc_parts.append(
        "".join(labels)
        + f"concat=n={len(labels)}:v=0:a=1[raw];"
        + "[raw]highpass=f=75,equalizer=f=3200:t=q:w=1.2:g=1.8,"
        + "acompressor=threshold=-16dB:ratio=2.2:attack=6:release=110:makeup=3dB,"
        + "alimiter=limit=0.92[out]"
    )

    out_mp3 = os.path.join(out_dir, "en_voice_master.mp3")
    cmd = [
        ffmpeg, "-y", "-v", "error",
        *inputs,
        "-filter_complex", ";".join(fc_parts),
        "-map", "[out]",
        "-ar", "44100", "-ac", "2",
        "-c:a", "libmp3lame", "-b:a", "192k",
        out_mp3,
    ]
    res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg mastering failed:\n{res.stderr}")
    return out_mp3


def main():
    args = parse_args()

    if not os.path.isfile(args.ref):
        sys.exit(f"Error: reference WAV not found: {args.ref}")
    if not os.path.isfile(args.script):
        sys.exit(f"Error: script JSON not found: {args.script}")

    if args.offline:
        os.environ["HF_HUB_OFFLINE"] = "1"

    os.makedirs(args.out, exist_ok=True)
    segments = load_segments(args.script)

    import torch
    import soundfile as sf
    import perth

    # macOS compatibility patch for chatterbox-tts
    if getattr(perth, "PerthImplicitWatermarker", None) is None:
        perth.PerthImplicitWatermarker = perth.DummyWatermarker

    torch.set_num_threads(args.threads)

    t0 = time.time()
    print(f"Loading ChatterboxTurboTTS on {args.device}...", flush=True)
    from chatterbox.tts_turbo import ChatterboxTurboTTS

    model = ChatterboxTurboTTS.from_pretrained(device=args.device)
    print(f"Loaded model in {time.time() - t0:.1f}s (sr={model.sr})", flush=True)

    target_indices = [args.only_idx] if args.only_idx is not None else list(range(len(segments)))
    for idx in target_indices:
        if idx < 0 or idx >= len(segments):
            sys.exit(f"Error: --only-idx {idx} out of range (0..{len(segments)-1})")
        text = segments[idx]
        out_wav = os.path.join(args.out, f"en_seg_{idx:02d}.wav")
        ts = time.time()
        wav = model.generate(text, audio_prompt_path=args.ref)
        arr = wav.squeeze().detach().cpu().numpy()
        sf.write(out_wav, arr, model.sr)
        dur = len(arr) / float(model.sr)
        print(f"[{idx+1:02d}/{len(segments)}] {dur:.2f}s (took {time.time()-ts:.1f}s) -> {out_wav}", flush=True)

    # Rebuild timings.json across all existing segments
    seg_files = []
    timings = []
    cur = 0.0
    pause_sec = args.pause_ms / 1000.0
    for i, text in enumerate(segments):
        wav_path = os.path.join(args.out, f"en_seg_{i:02d}.wav")
        if not os.path.isfile(wav_path):
            continue
        info = sf.info(wav_path)
        dur = info.frames / float(info.samplerate)
        timings.append({
            "idx": i,
            "file": os.path.basename(wav_path),
            "start": round(cur, 3),
            "end": round(cur + dur, 3),
            "dur": round(dur, 3),
            "text": text,
        })
        seg_files.append(wav_path)
        cur += dur + pause_sec

    timings_path = os.path.join(args.out, "timings.json")
    with open(timings_path, "w", encoding="utf-8") as f:
        json.dump({"sr": model.sr, "total_dur": round(cur, 3), "segments": timings}, f, indent=2)
    print(f"Saved timing manifest -> {timings_path}", flush=True)

    if not args.skip_master and len(seg_files) == len(segments):
        out_mp3 = master_audio(seg_files, args.out, args.pause_ms)
        print(f"Mastered English audio -> {out_mp3}", flush=True)


if __name__ == "__main__":
    main()
