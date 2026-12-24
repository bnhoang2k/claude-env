"""Read the Mac's load: who uses the CPU, the GPU and the memory. No admin rights needed.

Every number here is a running total (seconds of CPU time, nanoseconds of GPU time), so a
reading means nothing alone. `tally.py` turns two readings into "cores in use".
"""
import ctypes as C
import ctypes.util
import os
import re
import subprocess

_sys = C.CDLL(ctypes.util.find_library("System"), use_errno=True)
_PAGE = os.sysconf("SC_PAGE_SIZE")
_sys.mach_host_self.restype = C.c_uint32
_HOST = _sys.mach_host_self()


class _Timebase(C.Structure):
    _fields_ = [("numer", C.c_uint32), ("denom", C.c_uint32)]


_tb = _Timebase()
_sys.mach_timebase_info(C.byref(_tb))
_TICK = _tb.numer / _tb.denom / 1e9  # kernel ticks to seconds


def sysctl_int(name, default=0):
    size, out = C.c_size_t(8), C.c_uint64(0)
    if _sys.sysctlbyname(name.encode(), C.byref(out), C.byref(size), None, 0):
        return default
    return out.value


def host():
    return {
        "cores": sysctl_int("hw.logicalcpu") or os.cpu_count(),
        "memory": sysctl_int("hw.memsize"),
    }


def cpu_ticks():
    """(busy, all) clock ticks since boot, over every core."""
    ticks, count = (C.c_uint32 * 4)(), C.c_uint32(4)
    if _sys.host_statistics(_HOST, 3, C.byref(ticks), C.byref(count)):
        return 0, 0
    user, system, idle, nice = ticks
    return user + system + nice, user + system + nice + idle


class _VM(C.Structure):
    _fields_ = (
        [(n, C.c_uint32) for n in ("free", "active", "inactive", "wired")]
        + [(n, C.c_uint64) for n in ("zero", "react", "pagein", "pageout", "fault", "cow",
                                     "lookup", "hit", "purge")]
        + [(n, C.c_uint32) for n in ("purgeable", "speculative")]
        + [(n, C.c_uint64) for n in ("decomp", "comp", "swapin", "swapout")]
        + [(n, C.c_uint32) for n in ("compressor", "throttled", "external", "internal")]
        + [("uncompressed", C.c_uint64)]
    )


def memory_used():
    """Bytes in use, counted the way Activity Monitor counts "Memory Used"."""
    vm = _VM()
    count = C.c_uint32(C.sizeof(_VM) // 4)
    if _sys.host_statistics64(_HOST, 4, C.byref(vm), C.byref(count)):
        return 0
    return (vm.internal - vm.purgeable + vm.wired + vm.compressor) * _PAGE


def swapped():
    """Bytes of memory the Mac has moved to disk because it ran out of room."""
    out, size = (C.c_uint64 * 4)(), C.c_size_t(32)
    if _sys.sysctlbyname(b"vm.swapusage", C.byref(out), C.byref(size), None, 0):
        return 0
    return out[2]


def usage(pid):
    """One program's own CPU seconds plus those of its finished children, and its memory.

    The kernel hands a finished child's time to its parent. Counting both keeps a command
    that started and ended between two readings on the right agent's bill.
    None when the program is gone or belongs to another user.
    """
    buf = (C.c_uint64 * 64)()
    if _sys.proc_pid_rusage(pid, 2, C.byref(buf)):
        return None
    v = buf[2:]  # the first 16 bytes are a uuid
    return {"cpu": (v[0] + v[1] + v[10] + v[11]) * _TICK, "memory": v[7]}


def _clock(text):
    seconds = 0.0
    for part in text.replace("-", ":").split(":"):
        seconds = seconds * 60 + float(part)
    return seconds


def processes():
    """{pid: {ppid, cpu, memory, path, born}} for every program on the Mac."""
    out = subprocess.run(
        ["/bin/ps", "-Ao", "pid=,ppid=,time=,rss=,lstart=,comm="],
        capture_output=True, text=True, errors="replace", env={"LC_ALL": "C"},
    ).stdout
    found = {}
    for line in out.splitlines():
        parts = line.split(None, 9)
        if len(parts) < 10:
            continue
        pid = int(parts[0])
        mine = usage(pid)
        found[pid] = {
            "ppid": int(parts[1]),
            "cpu": mine["cpu"] if mine else _clock(parts[2]),
            "memory": mine["memory"] if mine else int(parts[3]) * 1024,
            "born": " ".join(parts[4:9]),
            "path": parts[9],
        }
    return found


def parse_gpu(text):
    """From `ioreg` text: ({client id: (pid, name, nanoseconds)}, percent busy or None)."""
    clients, busy, client, total = {}, None, None, 0
    for line in text.splitlines():
        if "+-o " in line:
            m = re.search(r"\bid (0x[0-9a-f]+)", line)
            client, total = (m.group(1) if m else None), 0
        elif '"AppUsage"' in line:
            total = sum(int(n) for n in re.findall(r'"accumulatedGPUTime"=(\d+)', line))
        elif '"IOUserClientCreator"' in line:
            m = re.search(r'"pid (\d+), ([^"]*)"', line)
            if m and client:
                clients[client] = (int(m.group(1)), m.group(2), total)
        elif busy is None and '"PerformanceStatistics"' in line:
            m = re.search(r'"Device Utilization %"=(\d+)', line)
            busy = int(m.group(1)) if m else None
    return clients, busy


def gpu():
    out = subprocess.run(
        ["/usr/sbin/ioreg", "-r", "-c", "IOAccelerator", "-l", "-w0"],
        capture_output=True, text=True, errors="replace",
    ).stdout
    return parse_gpu(out)


def arguments(pid):
    """(argv, session id) of a program. Only the one session tag is taken from its
    environment, because the rest of it can hold passwords."""
    mib, size = (C.c_int * 3)(1, 49, pid), C.c_size_t(0)
    if _sys.sysctl(mib, 3, None, C.byref(size), None, 0) or size.value < 5:
        return [], None
    buf = C.create_string_buffer(size.value)
    if _sys.sysctl(mib, 3, buf, C.byref(size), None, 0):
        return [], None
    raw = buf.raw[: size.value]
    argc = int.from_bytes(raw[:4], "little")
    rest = raw[4:]
    rest = rest[rest.find(b"\0"):].lstrip(b"\0")
    fields = rest.split(b"\0")
    tag = b"CLAUDE_CODE_SESSION_ID="
    session = next((f[len(tag):].decode("ascii", "replace")
                    for f in fields[argc:] if f.startswith(tag)), None)
    return [f.decode("utf-8", "replace") for f in fields[:argc]], session
