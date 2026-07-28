#!/usr/bin/env python3
"""Daily video digest generator.

Pipeline:
1. Pick top-N articles from the last 24h (highest trust_score, tier >= 3,
   non-duplicate, has generated_post_text).
2. Build a short script combining title + first sentence of each.
3. Synthesize each as audio via Edge TTS (free, no API key).
4. Concatenate audio segments with ffmpeg, attach a static cover image
   (or generate one with ffmpeg lavfi).
5. Output: media/video_digest_YYYY-MM-DD.mp4 (configurable path).

Run manually:
    python scripts/video_digest.py
    python scripts/video_digest.py --top 10 --out media/today.mp4
    python scripts/video_digest.py --voice uk-UA-PolinaNeural

Why: gives NewsParser a "video" surface to publish to YouTube Shorts /
TikTok / Instagram Reels. Today we publish only text to Telegram. This
opens a new distribution channel without locking into a paid TTS.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from loguru import logger


def _select_top_articles(top_n: int = 10) -> list[dict[str, Any]]:
    """Return top-N articles from the last 24h."""
    from src import db  # noqa: F401  -- imported here so stubs can intercept
    from src.db import get_conn

    cutoff = datetime.now(timezone.utc) - timedelta(hours=24)
    with get_conn() as conn:
        rows = conn.execute(
            """SELECT id, title, generated_post_text, source_tier, trust_score,
                      image_url, published_at
               FROM articles
               WHERE is_duplicate = FALSE
                 AND content_clean IS NOT NULL
                 AND published_at >= %s
                 AND source_tier >= 3
               ORDER BY trust_score DESC, published_at DESC
               LIMIT %s""",
            (cutoff, top_n),
        ).fetchall()
    return list(rows)


def _build_script(article: dict[str, Any]) -> str:
    """Pick the title + first sentence of the generated post as the TTS text."""
    title = (article.get("title") or "").strip()
    body = article.get("generated_post_text") or ""
    # strip HTML tags from body for TTS
    import re as _re
    body = _re.sub(r"<[^>]+>", "", body)
    first_sentence = body.split(".")[0].strip()[:300] if body else ""
    if first_sentence:
        return f"{title}. {first_sentence}."
    return title or "Без назви."


async def _synthesize_one(text: str, voice: str, out_path: Path) -> None:
    """Synthesize `text` to an mp3 at `out_path` using Edge TTS."""
    import edge_tts

    communicate = edge_tts.Communicate(text=text, voice=voice)
    await communicate.save(str(out_path))


def _ffmpeg_concat(audio_paths: list[Path], out_mp3: Path) -> None:
    """Concatenate mp3 segments via ffmpeg concat demuxer."""
    concat_list = out_mp3.parent / "_concat.txt"
    with open(concat_list, "w") as f:
        for p in audio_paths:
            f.write(f"file '{p.name}'\n")
    cmd = [
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", str(concat_list),
        "-c", "copy", str(out_mp3),
    ]
    subprocess.run(cmd, cwd=out_mp3.parent, check=True)
    concat_list.unlink()


def _ffmpeg_to_video(audio: Path, out_mp4: Path, image: Path | None) -> None:
    """Combine the concatenated audio with a static image (or generated background).

    Uses `-shortest` so the video stops when the audio ends — that's what
    we want. With lavfi we still need a finite duration on the input color
    source, otherwise `-shortest` falls back to libx264's default keyframe
    interval. 60s is plenty for a digest.
    """
    if image and image.exists():
        cmd = [
            "ffmpeg", "-y",
            "-loop", "1", "-i", str(image),
            "-i", str(audio),
            "-c:v", "libx264", "-tune", "stillimage",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest",
            "-pix_fmt", "yuv420p",
            str(out_mp4),
        ]
    else:
        # No image → generate a colored background via lavfi.
        # Use 60s as the lavfi duration upper bound; `-shortest` clips it
        # to the audio length.
        cmd = [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "color=c=#101820:s=1280x720:r=25",
            "-i", str(audio),
            "-c:v", "libx264",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest",
            "-pix_fmt", "yuv420p",
            str(out_mp4),
        ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        logger.error("ffmpeg failed (rc={rc}): {err}",
                     rc=result.returncode, err=result.stderr[-500:])
        raise RuntimeError(f"ffmpeg failed with rc={result.returncode}")


async def main_async(args: argparse.Namespace) -> int:
    articles = _select_top_articles(top_n=args.top)
    if not articles:
        logger.error("No articles matched criteria (last 24h, tier>=3, non-dup).")
        return 1

    logger.info("Selected {n} articles for digest", n=len(articles))

    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = ROOT / out_path
    out_path.parent.mkdir(parents=True, exist_ok=True)

    work_dir = out_path.parent / f"_video_digest_{datetime.now():%Y%m%d_%H%M%S}"
    work_dir.mkdir(parents=True, exist_ok=True)

    audio_segments: list[Path] = []
    for i, art in enumerate(articles):
        text = _build_script(art)
        seg_path = work_dir / f"seg_{i:03d}.mp3"
        logger.info("[{n}/{t}] TTS: {title}", n=i + 1, t=len(articles), title=text[:60])
        try:
            await _synthesize_one(text, args.voice, seg_path)
        except Exception as exc:
            logger.warning("TTS failed for segment {i}: {e}", i=i, e=exc)
            continue
        audio_segments.append(seg_path)

    if not audio_segments:
        logger.error("All TTS segments failed.")
        return 2

    concat_mp3 = work_dir / "concat.mp3"
    _ffmpeg_concat(audio_segments, concat_mp3)
    logger.info("Concatenated {n} segments → {p}", n=len(audio_segments), p=concat_mp3)

    image = Path(args.image) if args.image else None
    _ffmpeg_to_video(concat_mp3, out_path, image)
    logger.info("Wrote {p} ({sz} bytes)", p=out_path, sz=out_path.stat().st_size)

    # Cleanup workdir but keep the output
    import shutil
    shutil.rmtree(work_dir, ignore_errors=True)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Daily video digest from NewsParser.")
    parser.add_argument("--top", type=int, default=10, help="Number of top articles")
    parser.add_argument("--voice", default="uk-UA-PolinaNeural",
                        help="Edge TTS voice ID (e.g. uk-UA-PolinaNeural, ru-RU-DmitryNeural, en-US-AriaNeural)")
    parser.add_argument("--out", default="media/video_digest_latest.mp4",
                        help="Output MP4 path (relative to repo root or absolute)")
    parser.add_argument("--image", default=None,
                        help="Optional cover image (JPG/PNG) for the video")
    args = parser.parse_args()

    import asyncio
    return asyncio.run(main_async(args))


if __name__ == "__main__":
    sys.exit(main())
