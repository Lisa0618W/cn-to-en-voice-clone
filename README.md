# CN-to-EN Voice Clone (Agent Skill)

> Convert Chinese speech (video or audio) into fluent, natural English speech in **your own cloned voice timbre** — 100% locally on macOS/Linux using free, open-source **Chatterbox Turbo** + **FFmpeg**, with zero paid cloud APIs.
>
> 将中文口播视频或音频，用**你自己的原声音色**转为自然流畅的英文配音——基于免费开源 Chatterbox Turbo + FFmpeg 全程本地运行，无需 ElevenLabs / HeyGen 等付费账号。

Compatible with **WorkBuddy**, **Claude Code**, **Gemini Skills**, and any Agent client supporting the `SKILL.md` standard.

---

## Highlights / 核心亮点

- **Zero Paid Accounts / 零付费账号**：基于 MIT 开源模型 `ResembleAI/chatterbox-turbo`，支持离线运行（`--offline`）。
- **Higher Similarity / 原声更像更自然**：内置 8–10 秒黄金母本提取规范（优先英文原声母本）、呼吸感短句切分、单句定点重生成（`--only-idx`）。
- **Broadcast-Ready Loudness / 广播级响度与避坑**：内置 macOS `perth.DummyWatermarker` 兼容补丁、防 `amix` 自动降音量（`normalize=0`）与 `alimiter` 线性限幅规范。
- **Timestamp Manifest / 自带精准时间轴**：自动输出 `timings.json`，方便直接对接英文双语字幕与视频剪辑。

---

## Directory Structure / 目录结构

```text
cn-to-en-voice-clone/
├── SKILL.md                    # Agent Skill 主配置文件（WorkBuddy / 通用标准）
├── README.md                   # 中英双语使用说明
├── LICENSE                     # MIT 开源协议
├── scripts/
│   └── clone_cn_to_en.py       # 零硬编码、参数化本地克隆与母带脚本
└── examples/
    └── sample_script.json      # 示例英文分镜脚本
```

---

## Quick Install / 快速安装

### 1. Import into WorkBuddy（WorkBuddy 一键导入）

1. Download `cn-to-en-voice-clone.zip` from Releases (or zip this repository folder).
2. Open **WorkBuddy** → **技能 / Skills** → **+ 添加技能** → **上传技能**。
3. Select `cn-to-en-voice-clone.zip` and confirm import.
4. Trigger directly in chat:
   > `把我的中文口播视频用我自己的原声音色转成英文配音`

### 2. Local CLI Environment Setup（本地 Python 环境）

Requires Python 3.11+ and `ffmpeg`.

```bash
# Install ffmpeg on macOS
brew install ffmpeg

# Create isolated Python 3.11 environment
python3.11 -m venv .venv
source .venv/bin/activate

# Install Chatterbox Turbo + compatible PyTorch (>=2.16 recommended on macOS)
pip install "torch>=2.16" "torchaudio>=2.11" chatterbox-tts soundfile
```

### 3. Run the Script Directly（命令行直接运行）

```bash
# Step 1: Extract a clean 9.5s mono 24kHz voice reference from your own video/audio
ffmpeg -y -ss 5 -t 9.5 -i my_video.mov \
  -vn -ac 1 -ar 24000 \
  -af "highpass=f=75,alimiter=limit=0.89" \
  -c:a pcm_s16le my_voice_ref.wav

# Step 2: Clone English narration segments + master final audio
python scripts/clone_cn_to_en.py \
  --ref ./my_voice_ref.wav \
  --script ./examples/sample_script.json \
  --out ./output_en \
  --threads 6

# Re-generate only segment #2 after tweaking wording:
python scripts/clone_cn_to_en.py \
  --ref ./my_voice_ref.wav \
  --script ./examples/sample_script.json \
  --out ./output_en \
  --only-idx 2 \
  --offline
```

---

## License

MIT License. See [LICENSE](./LICENSE).
