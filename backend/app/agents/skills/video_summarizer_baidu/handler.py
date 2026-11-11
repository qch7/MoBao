"""视频摘要技能（百度 ASR 版）—— 基于 yt-dlp + 百度短语音识别。"""

from __future__ import annotations

import asyncio
import base64
import ipaddress
import json
import logging
import re
import socket
import subprocess
import sys
import tempfile
import time
import wave
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from urllib.parse import urlparse

import httpx

from app.agents.skills.base import SkillBase
from app.agents.skills.llm_utils import summarize_with_llm
from app.config import settings
from app.services.minio_service import minio_service

logger = logging.getLogger(__name__)


_VTT_META_RE = re.compile(r"^(WEBVTT|Kind:|Language:|NOTE|\d+$|\d{2}:\d{2}.*-->)")
_BAIDU_TOKEN_URL = "https://aip.baidubce.com/oauth/2.0/token"
_BAIDU_ASR_URL = "https://vop.baidu.com/server_api"
_MAX_BAIDU_SECONDS = 55


class VideoSummarizerBaiduSkill(SkillBase):
    """从视频链接生成摘要 + 上传素材到 MinIO（百度 ASR 版）。"""

    async def execute(self, state: Dict[str, Any], **kwargs) -> Dict[str, Any]:
        video_url: str = kwargs.get("video_url") or ""
        language: str = kwargs.get("language") or "auto"
        mode: str = kwargs.get("mode") or "sync"
        llm_config = kwargs.get("llm_config") or kwargs.get("_llm_config")

        if not video_url.strip():
            return {"error": "missing_video_url", "message": "必须提供 video_url"}
        video_url = video_url.strip()
        url_error = await _validate_video_url(video_url)
        if url_error:
            logger.warning("video_summarizer 拒绝链接 | url=%s | reason=%s", video_url, url_error)
            return {"error": "invalid_video_url", "message": url_error}
        if mode == "async":
            return {
                "status": "not_implemented",
                "note": "async 模式预留，当前请使用 mode='sync'",
            }

        if not settings.BAIDU_SPEECH_API_KEY or not settings.BAIDU_SPEECH_SECRET_KEY:
            return {
                "error": "missing_baidu_credentials",
                "message": "未配置 BAIDU_SPEECH_API_KEY / BAIDU_SPEECH_SECRET_KEY",
            }

        logger.info("video_summarizer_baidu 开始执行 | url=%s | language=%s", video_url, language)
        logger.info("video_summarizer_baidu 阶段=check_deps")
        deps = await self._check_deps()
        if not deps.get("ok"):
            return {
                "error": "missing_dependencies",
                "missing": deps.get("missing", []),
                "platform": deps.get("platform"),
                "install_hint": deps.get("hint_for_platform", ""),
            }

        try:
            with tempfile.TemporaryDirectory(prefix="video_summarizer_baidu_") as tmp:
                tmp_path = Path(tmp)

                logger.info("video_summarizer_baidu 阶段=probe_video | url=%s", video_url)
                title, duration, platform_name = await self._probe_video(video_url)
                safe_title = self._sanitize_title(title) or "video"

                logger.info("video_summarizer_baidu 阶段=download | tmp=%s", tmp_path)
                await self._download(video_url, tmp_path)

                logger.info("video_summarizer_baidu 阶段=get_or_transcribe | tmp=%s", tmp_path)
                subtitle_path, language_detected = await self._get_or_transcribe(
                    video_url, tmp_path, language=language
                )
                transcript_text = self._vtt_to_text(subtitle_path) if subtitle_path else ""

                logger.info(
                    "video_summarizer_baidu 阶段=ai_summarize | transcript_chars=%s",
                    len(transcript_text),
                )
                summary = await self._ai_summarize(
                    transcript=transcript_text,
                    title=title,
                    url=video_url,
                    duration=duration,
                    platform_name=platform_name,
                    language=language_detected or language,
                    llm_config=llm_config,
                )

                logger.info("video_summarizer_baidu 阶段=upload_artifacts | tmp=%s", tmp_path)
                artifacts = await self._upload_artifacts(tmp_path, safe_title)

            return {
                "summary": summary,
                "title": title,
                "artifacts": artifacts,
            }
        except asyncio.TimeoutError:
            logger.error("video_summarizer_baidu timeout | url=%s", video_url)
            return {"error": "timeout", "message": "视频下载、百度转写或上传超时"}
        except Exception as exc:
            logger.error("video_summarizer_baidu 失败: %s", exc, exc_info=True)
            return {"error": "execution_failed", "message": str(exc)}

    async def _check_deps(self) -> Dict[str, Any]:
        script = self._script("check_deps.py")
        code, out, err = await _run([sys.executable, str(script), "--json"], timeout=15)
        if code != 0 and not out.strip():
            logger.warning("check_deps 脚本异常 | err=%s", err)
        try:
            return json.loads(out.strip() or "{}")
        except Exception:
            return {"ok": False, "missing": [], "hint_for_platform": err.strip()}

    async def _probe_video(self, url: str) -> Tuple[str, str, str]:
        code, out, err = await _run(
            [
                "yt-dlp",
                "--no-warnings",
                "--print",
                "%(title)s\t%(duration_string|)s\t%(extractor)s",
                "--",  # 之后的参数一律按 URL 处理，防止 "--exec" 之类被当成选项
                url,
            ],
            timeout=60,
        )
        if code != 0:
            raise RuntimeError(f"yt-dlp 获取视频信息失败: {err.strip() or out.strip()}")
        parts = (out.strip().splitlines() or [""])[0].split("\t")
        title = parts[0] if parts else "video"
        duration = parts[1] if len(parts) > 1 else ""
        platform_name = parts[2] if len(parts) > 2 else urlparse(url).netloc
        return title, duration, platform_name

    async def _download(self, url: str, tmp: Path) -> None:
        code, _, err = await _run(
            [
                "yt-dlp",
                "-f",
                "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[height<=1080][ext=mp4]/best",
                "--merge-output-format", "mp4",
                "-o", str(tmp / "video.%(ext)s"),
                "--",  # 之后的参数一律按 URL 处理，防止 "--exec" 之类被当成选项
                url,
            ],
            timeout=1800,
        )
        if code != 0:
            raise RuntimeError(f"视频下载失败: {err.strip()[-500:]}")

        code, _, err = await _run(
            [
                "yt-dlp",
                "-x", "--audio-format", "mp3",
                "-o", str(tmp / "audio.%(ext)s"),
                "--",  # 之后的参数一律按 URL 处理，防止 "--exec" 之类被当成选项
                url,
            ],
            timeout=1800,
        )
        if code != 0:
            raise RuntimeError(f"音频提取失败: {err.strip()[-500:]}")

    async def _get_or_transcribe(
        self, url: str, tmp: Path, *, language: str
    ) -> Tuple[Optional[Path], Optional[str]]:
        await _run(
            [
                "yt-dlp",
                "--write-subs", "--sub-lang", "zh,en,zh-Hans,zh-Hant",
                "--skip-download",
                "-o", str(tmp / "subtitle"),
                "--",  # 之后的参数一律按 URL 处理，防止 "--exec" 之类被当成选项
                url,
            ],
            timeout=120,
        )
        vtt = _first_vtt(tmp)
        if vtt:
            logger.info("video_summarizer_baidu 获取到人工字幕 | file=%s", vtt)
            return vtt, None

        await _run(
            [
                "yt-dlp",
                "--write-auto-subs", "--sub-lang", "zh,en",
                "--skip-download",
                "-o", str(tmp / "subtitle"),
                "--",  # 之后的参数一律按 URL 处理，防止 "--exec" 之类被当成选项
                url,
            ],
            timeout=120,
        )
        vtt = _first_vtt(tmp)
        if vtt:
            logger.info("video_summarizer_baidu 获取到自动字幕 | file=%s", vtt)
            return vtt, None

        audio = tmp / "audio.mp3"
        if not audio.exists():
            logger.warning("audio.mp3 不存在，无法调用百度转写")
            return None, None

        logger.info("video_summarizer_baidu 未获取到现成字幕，开始百度 ASR 转写")
        return await self._transcribe_with_baidu(audio, tmp, language)

    async def _transcribe_with_baidu(
        self, audio_mp3: Path, output_dir: Path, language: str
    ) -> Tuple[Optional[Path], Optional[str]]:
        token = await self._get_baidu_access_token()
        wav_path = output_dir / "baidu_input.wav"
        await self._convert_audio_for_baidu(audio_mp3, wav_path)

        chunks = self._split_wav_file(wav_path, output_dir / "baidu_chunks")
        logger.info("video_summarizer_baidu 音频切分完成 | chunks=%s", len(chunks))

        segments: list[dict[str, Any]] = []
        transcript_lines: list[str] = []
        chunk_language = language if language != "auto" else "zh"
        dev_pid = _language_to_dev_pid(chunk_language)

        for index, chunk in enumerate(chunks, start=1):
            logger.info(
                "video_summarizer_baidu 提交百度识别 | chunk=%s/%s | file=%s",
                index, len(chunks), chunk["path"],
            )
            text = await self._recognize_chunk(
                chunk["path"], token=token, dev_pid=dev_pid
            )
            if not text:
                logger.warning("video_summarizer_baidu chunk 无识别结果 | file=%s", chunk["path"])
                continue
            transcript_lines.append(text)
            segments.append(
                {
                    "start": chunk["start"],
                    "end": chunk["end"],
                    "text": text,
                }
            )

        if not segments:
            logger.warning("video_summarizer_baidu 百度 ASR 未返回有效文本")
            return None, None

        vtt_path = output_dir / "subtitle.vtt"
        txt_path = output_dir / "transcript.txt"
        self._write_vtt(segments, vtt_path)
        txt_path.write_text("\n".join(transcript_lines), encoding="utf-8")
        logger.info("video_summarizer_baidu 百度转写完成 | subtitle=%s | transcript=%s", vtt_path, txt_path)
        return vtt_path, chunk_language

    async def _get_baidu_access_token(self) -> str:
        cached_token = getattr(self, "_baidu_access_token", None)
        expires_at = getattr(self, "_baidu_access_token_expires_at", 0.0)
        if cached_token and time.time() < expires_at:
            return cached_token

        params = {
            "grant_type": "client_credentials",
            "client_id": settings.BAIDU_SPEECH_API_KEY,
            "client_secret": settings.BAIDU_SPEECH_SECRET_KEY,
        }
        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(_BAIDU_TOKEN_URL, params=params)
            response.raise_for_status()
            payload = response.json()

        token = payload.get("access_token")
        expires_in = int(payload.get("expires_in", 0) or 0)
        if not token:
            raise RuntimeError(f"百度 access token 获取失败: {payload}")

        self._baidu_access_token = token
        self._baidu_access_token_expires_at = time.time() + max(expires_in - 300, 60)
        return token

    async def _recognize_chunk(self, wav_path: Path, *, token: str, dev_pid: int) -> str:
        speech_bytes = wav_path.read_bytes()
        payload = {
            "format": "wav",
            "rate": 16000,
            "channel": 1,
            "cuid": settings.BAIDU_SPEECH_CUID or socket.gethostname(),
            "token": token,
            "dev_pid": dev_pid,
            "speech": base64.b64encode(speech_bytes).decode("utf-8"),
            "len": len(speech_bytes),
        }
        async with httpx.AsyncClient(timeout=90) as client:
            response = await client.post(
                _BAIDU_ASR_URL,
                json=payload,
                headers={"Content-Type": "application/json"},
            )
            response.raise_for_status()
            result = response.json()

        if result.get("err_no") != 0:
            logger.warning("百度 ASR 返回错误 | path=%s | result=%s", wav_path, result)
            return ""
        texts = result.get("result") or []
        if not texts:
            return ""
        return "\n".join(str(item).strip() for item in texts if str(item).strip())

    async def _convert_audio_for_baidu(self, src: Path, dst: Path) -> None:
        logger.info("video_summarizer_baidu 转换音频格式 | src=%s | dst=%s", src, dst)
        code, _, err = await _run(
            [
                "ffmpeg",
                "-y",
                "-i", str(src),
                "-ac", "1",
                "-ar", "16000",
                "-sample_fmt", "s16",
                str(dst),
            ],
            timeout=600,
        )
        if code != 0:
            raise RuntimeError(f"音频转码失败: {err.strip()[-500:]}")

    def _split_wav_file(self, wav_path: Path, chunk_dir: Path) -> list[dict[str, Any]]:
        chunk_dir.mkdir(parents=True, exist_ok=True)
        chunks: list[dict[str, Any]] = []

        with wave.open(str(wav_path), "rb") as reader:
            frame_rate = reader.getframerate()
            sampwidth = reader.getsampwidth()
            nchannels = reader.getnchannels()
            total_frames = reader.getnframes()
            chunk_frames = frame_rate * _MAX_BAIDU_SECONDS
            index = 0

            while True:
                start_frame = index * chunk_frames
                if start_frame >= total_frames:
                    break
                frames_to_read = min(chunk_frames, total_frames - start_frame)
                reader.setpos(start_frame)
                frames = reader.readframes(frames_to_read)
                start_sec = start_frame / frame_rate
                end_sec = (start_frame + frames_to_read) / frame_rate
                chunk_path = chunk_dir / f"chunk_{index:03d}.wav"

                with wave.open(str(chunk_path), "wb") as writer:
                    writer.setnchannels(nchannels)
                    writer.setsampwidth(sampwidth)
                    writer.setframerate(frame_rate)
                    writer.writeframes(frames)

                chunks.append({"path": chunk_path, "start": start_sec, "end": end_sec})
                index += 1

        return chunks

    def _write_vtt(self, segments: list[dict[str, Any]], output_path: Path) -> None:
        with output_path.open("w", encoding="utf-8") as f:
            f.write("WEBVTT\n\n")
            for seg in segments:
                start = _format_timestamp(seg["start"])
                end = _format_timestamp(seg["end"])
                f.write(f"{start} --> {end}\n")
                f.write(f"{seg['text']}\n\n")

    def _vtt_to_text(self, vtt_path: Path) -> str:
        try:
            lines = vtt_path.read_text(encoding="utf-8", errors="ignore").splitlines()
        except Exception as exc:
            logger.warning("读取 VTT 失败: %s", exc)
            return ""
        content: list[str] = []
        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue
            if _VTT_META_RE.match(stripped):
                continue
            if "-->" in stripped:
                continue
            content.append(stripped)
        return "\n".join(content)

    async def _ai_summarize(
        self,
        *,
        transcript: str,
        title: str,
        url: str,
        duration: str,
        platform_name: str,
        language: str,
        llm_config,
    ) -> str:
        if not transcript.strip():
            logger.warning("video_summarizer_baidu 无可用 transcript，跳过 AI 摘要")
            return "（未能获取到字幕或转写文本，无法生成摘要）"

        template_path = self._reference("summary-prompt.md")
        try:
            template = template_path.read_text(encoding="utf-8")
        except Exception:
            template = ""

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        filled = (
            template
            .replace("{{TITLE}}", title or "")
            .replace("{{PLATFORM}}", platform_name or "")
            .replace("{{URL}}", url or "")
            .replace("{{DURATION}}", duration or "")
            .replace("{{LANGUAGE}}", language or "")
            .replace("{{DOWNLOAD_TIME}}", now_str)
            .replace("{{TRANSCRIPT}}", transcript)
        )

        return await summarize_with_llm(
            transcript,
            filled if filled else "请对这段视频字幕/转写内容生成结构化中文摘要。",
            llm_config,
        )

    async def _upload_artifacts(
        self, tmp: Path, safe_title: str
    ) -> Dict[str, Optional[Dict[str, str]]]:
        bucket = settings.MINIO_BUCKET_FILES
        base_key = f"video-summarizer-baidu/{datetime.now().strftime('%Y%m%d-%H%M%S')}-{safe_title}"

        wanted = {
            "video": ("video.mp4", "video/mp4"),
            "audio": ("audio.mp3", "audio/mpeg"),
            "subtitle": (None, "text/vtt"),
        }

        async def _upload_one(kind: str, spec) -> tuple[str, Optional[Dict[str, str]]]:
            filename, mime = spec
            if kind == "subtitle":
                vtt = _first_vtt(tmp)
                if not vtt:
                    return kind, None
                local = vtt
                object_name = f"{base_key}/subtitle{vtt.suffix}"
            else:
                local = tmp / filename
                if not local.exists():
                    return kind, None
                object_name = f"{base_key}/{filename}"
            try:
                info = await minio_service.upload_file_from_path(
                    str(local), bucket, object_name, content_type=mime,
                )
                return kind, info
            except Exception as exc:
                logger.warning("上传 %s 到 MinIO 失败: %s", kind, exc)
                return kind, None

        results = await asyncio.gather(
            *[_upload_one(kind, spec) for kind, spec in wanted.items()]
        )
        return {kind: info for kind, info in results}

    def _script(self, name: str) -> Path:
        if self.skill_dir is None:
            raise RuntimeError("skill_dir 未注入，无法定位 scripts")
        return self.skill_dir / "scripts" / name

    def _reference(self, name: str) -> Path:
        if self.skill_dir is None:
            raise RuntimeError("skill_dir 未注入，无法定位 reference")
        return self.skill_dir / "reference" / name

    @staticmethod
    def _sanitize_title(title: str) -> str:
        if not title:
            return ""
        cleaned = re.sub(r'[\\/:*?"<>|\r\n\t]', "_", title).strip()
        return cleaned[:80]


_PROXY_FAKE_IP_NETS = (ipaddress.ip_network("198.18.0.0/15"), ipaddress.ip_network("2001:2::/48"))


async def _validate_video_url(url: str) -> Optional[str]:
    """video_url 由模型给出（可能受上传文档或网页内容影响），只放行指向公网的 http(s) 链接。"""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return "只支持 http/https 视频链接"
    if parsed.username or parsed.password:
        return "视频链接不能包含账号信息"
    try:
        infos = await asyncio.to_thread(socket.getaddrinfo, parsed.hostname, parsed.port or None)
    except (socket.gaierror, UnicodeError, ValueError):
        return "无法解析视频链接的域名"
    for info in infos:
        ip = ipaddress.ip_address(info[4][0].split("%", 1)[0])
        if any(ip in net for net in _PROXY_FAKE_IP_NETS):
            # 本机代理（Clash 等 fake-ip 模式）把所有域名解析到测试保留段，真实目标由代理决定，无法在此校验
            continue
        if not ip.is_global or ip.is_multicast:
            return "不允许访问内网或保留地址"
    return None


async def _run(cmd: list[str], *, timeout: float = 60) -> Tuple[int, str, str]:
    logger.info("执行命令 | timeout=%ss | cmd=%s", timeout, " ".join(cmd))
    try:
        result = await asyncio.to_thread(_run_blocking, cmd, timeout)
    except asyncio.TimeoutError:
        logger.error("命令执行超时 | cmd=%s | timeout=%ss", " ".join(cmd), timeout)
        raise

    code, out, err = result
    logger.info("命令结束 | code=%s | cmd=%s", code, " ".join(cmd))
    if code != 0:
        logger.warning(
            "命令执行失败 | code=%s | cmd=%s | stderr=%s",
            code,
            " ".join(cmd),
            (err or out).strip()[:500],
        )
    return result


def _run_blocking(cmd: list[str], timeout: float) -> Tuple[int, str, str]:
    try:
        completed = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:
        return 127, "", f"命令未找到: {exc}"
    except subprocess.TimeoutExpired as exc:
        raise asyncio.TimeoutError(f"命令执行超时: {' '.join(cmd)}") from exc
    return (
        completed.returncode or 0,
        completed.stdout or "",
        completed.stderr or "",
    )


def _first_vtt(tmp: Path) -> Optional[Path]:
    for ext in (".vtt", ".srt"):
        files = sorted(tmp.glob(f"*{ext}"))
        if files:
            return files[0]
    return None


def _format_timestamp(seconds: float) -> str:
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = seconds % 60
    return f"{hours:02d}:{minutes:02d}:{secs:06.3f}"


def _language_to_dev_pid(language: str) -> int:
    normalized = (language or "").lower()
    mapping = {
        "zh": 1537,
        "zh-cn": 1537,
        "cmn": 1537,
        "en": 1737,
        "en-us": 1737,
        "yue": 1637,
        "zh-yue": 1637,
        "sichuan": 1837,
        "sc": 1837,
    }
    return mapping.get(normalized, 1537)

