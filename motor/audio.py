"""Proceso efímero de voz. Se ejecuta con -I en el entorno virtual de Windows."""
import io
import os
from pathlib import Path
import sys
import wave


def mark(stage, detail=""):
    print("ALPHA_STEP", stage, *([detail] if detail else []), file=sys.stderr, flush=True)


def samples(data, np):
    """Evitar el decodificador multimedia para WAV PCM de 16 kHz, incluso en Reuniones."""
    if data[:4] == b"RIFF" and data[8:12] == b"WAVE":
        try:
            with wave.open(io.BytesIO(data), "rb") as wav:
                if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate()) == (1, 2, 16000):
                    pcm = wav.readframes(wav.getnframes())
                    return np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0
        except (wave.Error, EOFError):
            pass
    from faster_whisper.audio import decode_audio
    return decode_audio(io.BytesIO(data), sampling_rate=16000)


def main():
    setup = sys.argv[1:] == ["--preparar"]
    dictate = sys.argv[1:] == ["--dictar"]
    probe = sys.argv[1:] == ["--probar"]
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    if not setup:
        os.environ["HF_HUB_OFFLINE"] = "1"
    stage = "IMPORT"
    mark(stage)
    try:
        import numpy as np
        from faster_whisper import WhisperModel
        model = Path(os.environ["LOCALAPPDATA"]) / "GELA" / "ALPHA" / "whisper-small"
        if setup:
            from faster_whisper.utils import download_model
            download_model("small", output_dir=str(model))
        elif probe:
            audio = np.zeros(16000, dtype=np.float32)
        else:
            stage = "DECODE"
            mark(stage)
            audio = samples(sys.stdin.buffer.read(), np)
            if len(audio) < 4000:
                mark("SHORT")
                return 2
            if dictate and np.max(np.abs(audio)) < 0.001:
                mark("SILENCE")
                return 2
        stage = "MODEL"
        mark(stage)
        # El padre decide el motor y recuerda el resultado: aqui no se adivina.
        # En la grafica faltan a veces las bibliotecas de CUDA, y eso puede
        # tumbar el proceso entero, no lanzar una excepcion. Por eso lo decide
        # quien puede ver el codigo de salida.
        cuda = os.environ.get("ALPHA_WHISPER_DEVICE") == "cuda"
        engine = WhisperModel(str(model), local_files_only=True,
                              **({"device": "cuda", "compute_type": "float16"} if cuda
                                 else {"device": "cpu", "compute_type": "int8", "cpu_threads": 4}))
        if setup:
            (model / "listo").write_text("small CPU int8", encoding="utf-8")
            return 0
        stage = "INFER"
        mark(stage)
        pieces, _ = engine.transcribe(audio, language="es", vad_filter=not (dictate or probe),
                                      beam_size=3, condition_on_previous_text=False)
        # El motor produce un generador. La inferencia también puede fallar al iterar.
        for part in pieces:
            if probe:
                continue
            text = part.text.strip()
            if text:
                h, rest = divmod(int(part.start), 3600)
                m, s = divmod(rest, 60)
                sys.stdout.buffer.write(f"[{h:02}:{m:02}:{s:02}] {text}\n".encode("utf-8"))
        stage = "OUTPUT"
        mark(stage)
        if probe:
            sys.stdout.buffer.write(b"ALPHA_PROBE_OK " + (b"cuda" if cuda else b"cpu") + b"\n")
        sys.stdout.buffer.flush()
        return 0
    except Exception as exc:
        if setup:
            raise
        mark("MEMORY" if isinstance(exc, MemoryError) else stage, type(exc).__name__)
        return 1


if __name__ == "__main__":
    sys.exit(main())
