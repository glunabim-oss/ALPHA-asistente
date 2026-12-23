"""Sondas locales de solo lectura. Una lectura opcional no bloquea las demás."""
import ctypes
import os
from pathlib import Path
import platform
import shutil
import subprocess


WINDOWS = os.name == "nt"


def processor():
    import winreg
    key_name = r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_name) as key:
        return winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()


def memory():
    class Memory(ctypes.Structure):
        _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32)] + [
            (name, ctypes.c_uint64) for name in "total free page pagefree virt virtfree extra".split()]

    info = Memory()
    info.length = ctypes.sizeof(info)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(info)):
        raise OSError("GlobalMemoryStatusEx")
    return f"{info.total / 2**30:.1f} GB · {info.free / 2**30:.1f} GB disponibles"


def graphics():
    # Solo usar ubicaciones conocidas. Evitar búsquedas en el directorio actual.
    for key, name in (("SystemRoot", "System32/nvidia-smi.exe"),
                      ("ProgramFiles", "NVIDIA Corporation/NVSMI/nvidia-smi.exe")):
        base = os.environ.get(key)
        if not base:
            continue
        smi = Path(base) / name
        try:
            if not smi.is_absolute() or not smi.is_file():
                continue
            proc = subprocess.run(
                [str(smi), "--query-gpu=name,memory.total,memory.free", "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=6, check=True,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            gpu, total, free = proc.stdout.splitlines()[0].rsplit(",", 2)
            return f"{gpu.strip()} · {int(total)/1024:.1f} GB · {int(free)/1024:.1f} GB libres"
        except (OSError, subprocess.SubprocessError, ValueError, IndexError):
            continue
    return None


def inspect_hardware():
    readings = {"cpu": "Sin lectura", "ram": "Sin lectura", "gpu": "Sin lectura",
                "disk": {}, "warnings": []}
    probes = (("cpu", processor), ("ram", memory), ("gpu", graphics)) if WINDOWS else (
        ("cpu", lambda: platform.processor() or platform.machine()),)
    for key, probe in probes:
        try:
            value = probe()
        except (OSError, ImportError, AttributeError, ValueError, ctypes.ArgumentError):
            value = None
        if value:
            readings[key] = value
        else:
            readings["warnings"].append("DIAG_" + key.upper())
    for drive in ("C:/", "D:/"):
        try:
            if os.path.isdir(drive):
                readings["disk"][drive] = round(shutil.disk_usage(drive).free / 2**30, 1)
        except OSError:
            readings["warnings"].append("DIAG_DISK_" + drive[0])
    return readings
