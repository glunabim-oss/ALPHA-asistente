"""Adaptadores para diagnóstico de Windows y conversación con Ollama local."""
import ctypes
import http.client
import json
import os
import platform
import shutil
import socket
import subprocess
import time

from .contracts import Problem
from .voice import ROOT, audio_ready

MODELS = ("qwen3:8b", "qwen3:4b")
CPU = platform.processor() or platform.machine()
HOST = socket.gethostname()


def ask_server(path, body=None, timeout=4):
    # No proxies, no redirecciones, no endpoints externos.
    cl = http.client.HTTPConnection("127.0.0.1", 11434, timeout=timeout)
    try:
        raw = json.dumps(body).encode() if body is not None else None
        cl.request("POST" if body is not None else "GET", "/api/" + path, raw,
                   {"Content-Type": "application/json"})
        response = cl.getresponse()
        data = json.loads(response.read(8_000_000))
        if response.status != 200 or not isinstance(data, dict) or data.get("error"):
            raise Problem("Ollama rechazó la solicitud. Revisa el motor y el modelo en Equipo.", "MODEL_REJECTED", 502)
        return data
    except TimeoutError:
        raise Problem("Ollama tardó demasiado. Comprueba la carga de la GPU y vuelve a intentar.", "MODEL_TIMEOUT", 504)
    except (OSError, http.client.HTTPException, ValueError):
        raise Problem("No se pudo conectar con Ollama. Ábrelo en este PC y actualiza Equipo.", "MODEL_OFFLINE", 503)
    finally:
        cl.close()


def available():
    items = ask_server("tags").get("models", [])
    return [m for m in MODELS if any(x.get("name") == m and not x.get("remote_host")
                                        and not x.get("remote_model") for x in items)]


def diagnostics():
    result = dict(host=HOST, cpu=CPU, ram="Sin lectura", gpu="Sin lectura",
                  audio=audio_ready(), online=False, models=[], path=str(ROOT))
    if os.name == "nt":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
                result["cpu"] = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
        except OSError:
            pass
        class Memory(ctypes.Structure):
            _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32)] + [
                (x, ctypes.c_uint64) for x in "total free page pagefree virt virtfree extra".split()]
        info = Memory()
        info.length = ctypes.sizeof(info)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(info)):
            result["ram"] = f"{info.total / 2**30:.1f} GB · {info.free / 2**30:.1f} GB disponibles"
        for key, name in (("SystemRoot", "System32/nvidia-smi.exe"),
                          ("ProgramFiles", "NVIDIA Corporation/NVSMI/nvidia-smi.exe")):
            if not os.environ.get(key):
                continue
            smi = pathlib.Path(os.environ[key]) / name
            if not smi.is_file():
                continue
            try:
                proc = subprocess.run([str(smi), "--query-gpu=name,memory.total,memory.free",
                                       "--format=csv,noheader,nounits"], capture_output=True,
                                      text=True, timeout=6, creationflags=0x08000000, check=True)
                gpu, total, free = proc.stdout.splitlines()[0].split(",")
                result["gpu"] = f"{gpu} · {int(total)/1024:.1f} GB · {int(free)/1024:.1f} GB libres"
                break
            except (OSError, subprocess.SubprocessError, ValueError, IndexError):
                continue
    try:
        result["models"] = available()
        result["online"] = True
    except Problem:
        pass
    result["disk"] = {d: round(shutil.disk_usage(d).free / 2**30, 1)
                      for d in ("C:/", "D:/") if os.path.isdir(d)}
    return result


def run_model(model, system, prompt, tokens=950):
    if model not in MODELS or model not in available():
        raise Problem("Elige o descarga un modelo local en Equipo.", "MODEL_UNAVAILABLE", 409)
    start = time.monotonic()
    res = ask_server("chat", {
        "model": model, "stream": False, "think": False, "keep_alive": "2m",
        "options": {"num_ctx": 4096, "num_predict": tokens, "temperature": 0.18},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
    }, timeout=240)
    ans = res.get("message", {}).get("content", "").strip()
    if not ans:
        raise Problem("Respuesta vacía del modelo. Intenta una consulta más breve.", "MODEL_EMPTY", 502)
    if res.get("done_reason") == "length":
        ans += "\n[Respuesta truncada por longitud. Revisar.]"
    return ans, round(time.monotonic() - start, 1)


def pull_model(model):
    if model not in MODELS:
        raise Problem("Modelo no admitido.", "MODEL_DENIED")
    response = ask_server("pull", {"model": model, "stream": False}, timeout=3600)
    if response.get("status") != "success":
        raise Problem("Descarga pendiente. Revisa Ollama.", "MODEL_DOWNLOAD", 502)
    return {"ready": True}
