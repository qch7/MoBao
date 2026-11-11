---
name: video_summarizer
description: "老师给出公开视频链接（B 站、YouTube 等 yt-dlp 支持的平台）并要求总结视频内容时使用：下载视频，优先读取字幕，没有字幕时用百度语音识别转写，再生成教学向摘要，并把视频、音频、字幕上传到对象存储。耗时较长，只在老师明确要求总结某个视频时调用。"
input_schema:
  video_url:
    type: string
    required: true
    description: "视频页面的完整 http/https 链接，必须来自老师的原话，不要自行编造或改写"
  language:
    type: string
    default: auto
    description: "视频语言，auto / zh / en"
---

# 视频摘要（百度 ASR 版）

- 处理器：`handler.py`，依赖 `yt-dlp`、`ffmpeg`（`scripts/check_deps.py` 检查），以及 `.env` 中的 `BAIDU_SPEECH_API_KEY` / `BAIDU_SPEECH_SECRET_KEY`；未配置时直接返回错误，不会下载。
- 安全：只接受解析到公网地址的 http/https 链接，并用 `--` 把链接与 yt-dlp 选项隔开；yt-dlp 自身跟随的重定向不在校验范围内，公网部署仍应限制 Worker 的出站网络。
- 摘要提示词见 `reference/summary-prompt.md`。
