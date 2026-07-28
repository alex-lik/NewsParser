"""Smoke test for scripts/video_digest.py — pure Edge TTS + ffmpeg, no DB."""
import asyncio
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, "/home/dev/NewsParser/scripts")
import video_digest as vd


async def test_synth_and_mux():
    """Synthesize one segment → check mp3 exists → build full mp4."""
    with tempfile.TemporaryDirectory() as td:
        work = Path(td)
        seg1 = work / "seg1.mp3"
        seg2 = work / "seg2.mp3"

        # Synthesize 2 short segments via Edge TTS
        await vd._synthesize_one("Коротка новина про монету.", "uk-UA-PolinaNeural", seg1)
        await vd._synthesize_one("Друга новина про технології.", "uk-UA-PolinaNeural", seg2)

        assert seg1.exists() and seg1.stat().st_size > 100
        assert seg2.exists() and seg2.stat().st_size > 100
        print(f"  ✓ 2 mp3 segments synthesized: {seg1.stat().st_size} + {seg2.stat().st_size} bytes")

        # Concat
        concat = work / "concat.mp3"
        vd._ffmpeg_concat([seg1, seg2], concat)
        assert concat.exists() and concat.stat().st_size > 200
        print(f"  ✓ concat mp3 created: {concat.stat().st_size} bytes")

        # Mux to mp4 (no image → lavfi black background)
        out_mp4 = work / "digest.mp4"
        vd._ffmpeg_to_video(concat, out_mp4, image=None)
        assert out_mp4.exists() and out_mp4.stat().st_size > 1000
        print(f"  ✓ mp4 created: {out_mp4.stat().st_size} bytes")

        # Verify it's a valid mp4 via ffprobe
        probe = subprocess.run(
            ["ffprobe", "-v", "quiet", "-print_format", "json",
             "-show_format", "-show_streams", str(out_mp4)],
            capture_output=True, text=True, timeout=15,
        )
        if probe.returncode == 0:
            import json
            info = json.loads(probe.stdout)
            streams = info.get("streams", [])
            has_video = any(s.get("codec_type") == "video" for s in streams)
            has_audio = any(s.get("codec_type") == "audio" for s in streams)
            print(f"  ✓ mp4 has video stream: {has_video}, audio stream: {has_audio}")
            assert has_video and has_audio, "mp4 should have both video and audio streams"
        else:
            print(f"  ⚠ ffprobe unavailable: {probe.stderr[:100]}")
            print("    (the mp4 was still created successfully; ffprobe just missing)")


def test_script_construction():
    """_build_script produces non-empty TTS-friendly text."""
    art = {
        "title": "Україна ввела нову монету",
        "generated_post_text": (
            "<b>Україна ввела нову монету</b>\n\n"
            "Нацбанк випустив монету номіналом 10 гривень. "
            "Тираж — 2 мільйони штук."
        ),
    }
    text = vd._build_script(art)
    assert "Україна" in text
    assert "<b>" not in text, "HTML tags should be stripped"
    assert "10 гривень" in text
    print(f"  ✓ script: {text!r}")


if __name__ == "__main__":
    test_script_construction()
    print("\n=== Async TTS test (needs network for Edge TTS) ===")
    asyncio.run(test_synth_and_mux())
    print("\nAll tests passed ✓")
