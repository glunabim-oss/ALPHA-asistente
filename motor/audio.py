"""Proceso efímero de voz. Se ejecuta con -I en el entorno virtual de Windows."""
import io
import os
from pathlib import Path
import sys
import time
import wave


BEGAN = time.monotonic()


def mark(stage, detail=""):
    print("ALPHA_STEP", stage, *([detail] if detail else []), file=sys.stderr, flush=True)
    # En una linea aparte, para no estorbar a quien lee las etapas. Es el reloj
    # desde que arranco el proceso: la diferencia entre dos marcas es lo que
    # costo lo que hay en medio.
    print("ALPHA_MS", stage, round((time.monotonic() - BEGAN) * 1000),
          file=sys.stderr, flush=True)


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


def open_cuda_libraries():
    """Las DLL de CUDA que instala pip no estan donde Windows las busca.

    Van a site-packages\\nvidia\\<algo>\\bin, que no esta en la ruta de busqueda
    de DLL. Sin esto, ctranslate2 no las encuentra y la grafica «no funciona»
    por un motivo que no tiene nada que ver con la grafica. No se adivina la
    carpeta: se busca la que haya.
    """
    add = getattr(os, "add_dll_directory", None)
    if add is None:
        return []  # Fuera de Windows el enlazador ya sabe donde mirar.
    import site
    bases = list(site.getsitepackages())
    try:
        bases.append(site.getusersitepackages())
    except Exception:
        pass
    found = []
    seen = set()
    for base in bases:
        home = Path(base) / "nvidia"
        if not home.is_dir():
            continue
        for folder in sorted(home.glob("*/bin")) + sorted(home.glob("*/lib")):
            # Las rutas de paquetes se solapan: la misma carpeta puede salir
            # dos veces, y contarla dos veces engana al diagnostico.
            key = os.path.normcase(str(folder))
            if key in seen:
                continue
            seen.add(key)
            try:
                add(str(folder))
            except OSError:
                continue
            # add_dll_directory solo lo ve quien carga con la busqueda
            # extendida. ctranslate2 pide cuDNN ya empezada la transcripcion,
            # y si lo hace con LoadLibrary a secas, mira el PATH.
            os.environ["PATH"] = str(folder) + os.pathsep + os.environ.get("PATH", "")
            found.append(folder)
    return found


def kind(device: str, wanted: str) -> str:
    """Que formato de numero admite esta tarjeta.

    Preguntarlo en vez de suponerlo. Una 3060 hace float16; una tarjeta vieja
    no, y pedirselo revienta al transcribir, no al cargar el modelo, que es
    donde cuesta entender por que. Idea tomada de OpenJarvis (Apache 2.0),
    citado en NOTICE.
    """
    try:
        import ctranslate2
        allowed = set(ctranslate2.get_supported_compute_types(device))
    except Exception:
        return wanted
    if wanted in allowed:
        return wanted
    for other in ("float16", "int8_float16", "float32", "int8_float32", "int8", "int16"):
        if other in allowed:
            print("ALPHA_COMPUTE", other, file=sys.stderr, flush=True)
            return other
    return wanted


def main():
    setup = sys.argv[1:] == ["--preparar"]
    dictate = sys.argv[1:] == ["--dictar"]
    probe = sys.argv[1:] == ["--probar"]
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    if not setup:
        os.environ["HF_HUB_OFFLINE"] = "1"
    cuda = os.environ.get("ALPHA_WHISPER_DEVICE") == "cuda"
    stage = "IMPORT"
    mark(stage)
    try:
        if cuda:
            # Antes de importar: ctranslate2 carga sus DLL al importarse. No se
            # anuncia como etapa, o se colaria en el mensaje de un fallo que la
            # etapa real describe mejor.
            print("ALPHA_CUDA_DIRS", len(open_cuda_libraries()), file=sys.stderr, flush=True)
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
        engine = WhisperModel(str(model), local_files_only=True,
                              **({"device": "cuda", "compute_type": kind("cuda", "float16")}
                                 if cuda else
                                 {"device": "cpu", "compute_type": kind("cpu", "int8"),
                                  "cpu_threads": 4}))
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
        # El tipo solo no dice nada: «RuntimeError» puede ser una DLL que falta,
        # memoria que no alcanza o una tarjeta que no sirve. El mensaje si.
        print("ALPHA_WHY", " ".join(str(exc).split())[:400], file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
