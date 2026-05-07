"""
yt-dlp HTTP Service
POST /audio { "url": "<youtube-url>" }  -> MP3 binary
GET  /health                           -> { "status": "ok" }
"""
import os
import re
import subprocess
import tempfile
from flask import Flask, request, send_file, jsonify, after_this_request

app = Flask(__name__)

SECRET = os.environ.get("YT_DLP_SECRET", "")
MAX_MB = 24  # Whisper-Limit ist 25MB; wir bleiben unter mit Sicherheitsmarge
TIMEOUT_SEC = 240

YT_RE = re.compile(
    r"^https?://(?:www\.|m\.)?(?:youtube\.com/(?:watch\?v=|shorts/|embed/)|youtu\.be/)([A-Za-z0-9_-]{11})"
)


def _check_auth():
    if not SECRET:
        return True
    return request.headers.get("X-API-Key") == SECRET


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/audio")
def audio():
    if not _check_auth():
        return jsonify({"error": "unauthorized"}), 401

    data = request.get_json(force=True, silent=True) or {}
    url = (data.get("url") or "").strip()

    m = YT_RE.match(url)
    if not m:
        return jsonify({"error": "invalid youtube url"}), 400
    video_id = m.group(1)

    out_path = os.path.join(tempfile.gettempdir(), f"yt_{video_id}.mp3")
    if os.path.exists(out_path):
        try:
            os.unlink(out_path)
        except OSError:
            pass

    try:
        proc = subprocess.run(
            [
                "yt-dlp",
                "-x",
                "--audio-format", "mp3",
                "--audio-quality", "5",
                "--no-playlist",
                "--no-warnings",
                "--no-progress",
                "-o", out_path,
                f"https://www.youtube.com/watch?v={video_id}",
            ],
            capture_output=True,
            text=True,
            timeout=TIMEOUT_SEC,
        )
    except subprocess.TimeoutExpired:
        return jsonify({"error": "yt-dlp timeout", "video_id": video_id}), 504

    if proc.returncode != 0:
        return jsonify({
            "error": "yt-dlp failed",
            "video_id": video_id,
            "stderr": (proc.stderr or "")[-500:],
        }), 500

    if not os.path.exists(out_path):
        return jsonify({"error": "output missing", "video_id": video_id}), 500

    size = os.path.getsize(out_path)
    if size > MAX_MB * 1024 * 1024:
        os.unlink(out_path)
        return jsonify({
            "error": "audio too large for whisper",
            "size_mb": size // 1024 // 1024,
            "limit_mb": MAX_MB,
        }), 413

    @after_this_request
    def cleanup(response):
        try:
            os.unlink(out_path)
        except OSError:
            pass
        return response

    return send_file(
        out_path,
        mimetype="audio/mpeg",
        as_attachment=True,
        download_name=f"{video_id}.mp3",
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8000)))
