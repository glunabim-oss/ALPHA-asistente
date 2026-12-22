"""Worker aislado para no reservar RAM al terminar una grabación."""
import sys
import os
import pathlib

root = pathlib.Path(os.environ["LOCALAPPDATA"]) / "GELA" / "ALPHA"
model = root / "whisper-small"
setup = sys.argv[1:] == ["--preparar"]
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
if not setup:
    os.environ["HF_HUB_OFFLINE"] = "1"
from faster_whisper import WhisperModel
from faster_whisper.utils import download_model

if setup:
    download_model("small", output_dir=str(model))
engine = WhisperModel(str(model), device="cpu", compute_type="int8", cpu_threads=4,
                      local_files_only=True)
if setup:
    (model / "listo").write_text("small CPU int8", encoding="utf-8")
else:
    import io
    media = io.BytesIO(sys.stdin.buffer.read())
    pieces, _ = engine.transcribe(media, language="es", vad_filter=True, beam_size=3,
                                  condition_on_previous_text=False)
    for part in pieces:
        h, rest = divmod(int(part.start), 3600)
        m, s = divmod(rest, 60)
        line = f"[{h:02}:{m:02}:{s:02}] {part.text.strip()}\n"
        sys.stdout.buffer.write(line.encode("utf-8"))

