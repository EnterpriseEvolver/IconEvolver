"""Windows limits for one disposable decoder. No UI or image parsing here."""

import ctypes as ct
from ctypes import wintypes as wt
from contextlib import contextmanager
import os


def redirected_pipes():
    """Use only the two redirected Windows handles in a windowless frozen worker."""
    import msvcrt

    get = ct.WinDLL("kernel32", use_last_error=True).GetStdHandle
    get.argtypes = (wt.DWORD,)
    get.restype = wt.HANDLE
    reader = msvcrt.open_osfhandle(get(-10), os.O_RDONLY | os.O_BINARY)
    writer = msvcrt.open_osfhandle(get(-11), os.O_WRONLY | os.O_BINARY)
    return os.fdopen(reader, "rb"), os.fdopen(writer, "wb")


class _BasicLimits(ct.Structure):
    _fields_ = [
        ("ProcessTime", ct.c_longlong), ("JobTime", ct.c_longlong),
        ("LimitFlags", wt.DWORD), ("MinWorkingSet", ct.c_size_t), ("MaxWorkingSet", ct.c_size_t),
        ("ActiveProcessLimit", wt.DWORD), ("Affinity", ct.c_size_t),
        ("PriorityClass", wt.DWORD), ("SchedulingClass", wt.DWORD),
    ]


class _ExtendedLimits(ct.Structure):
    _fields_ = [
        ("Basic", _BasicLimits), ("IoInfo", ct.c_ulonglong * 6),
        ("ProcessMemoryLimit", ct.c_size_t), ("JobMemoryLimit", ct.c_size_t),
        ("PeakProcessMemoryUsed", ct.c_size_t), ("PeakJobMemoryUsed", ct.c_size_t),
    ]


JOB_OBJECT_LIMIT_PROCESS_TIME = 0x2
JOB_OBJECT_LIMIT_ACTIVE_PROCESS = 0x8
JOB_OBJECT_LIMIT_PROCESS_MEMORY = 0x100
JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x2000
JobObjectExtendedLimitInformation = 9


@contextmanager
def limit_worker(process, memory_bytes=256 * 1024 * 1024, cpu_seconds=3):
    """Attach before the parent writes any image bytes. Fail closed on assignment errors."""
    kernel = ct.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateJobObjectW
    create.argtypes = (ct.c_void_p, wt.LPCWSTR)
    create.restype = wt.HANDLE
    configure = kernel.SetInformationJobObject
    configure.argtypes = (wt.HANDLE, ct.c_int, ct.POINTER(_ExtendedLimits), wt.DWORD)
    assign = kernel.AssignProcessToJobObject
    assign.argtypes = (wt.HANDLE, wt.HANDLE)
    close = kernel.CloseHandle
    close.argtypes = (wt.HANDLE,)
    times = kernel.GetProcessTimes
    times.argtypes = (wt.HANDLE,) + (ct.POINTER(ct.c_ulonglong),) * 4
    handle = int(process._handle)  # CPython Popen owns this Windows process handle.
    # Job time enforcement is asynchronous. Also sample user time from the parent
    # so a late Windows accounting tick cannot let an over-budget result through.
    def over_budget():
        created, exited, system, user = (ct.c_ulonglong() for _ in range(4))
        if not times(handle, ct.byref(created), ct.byref(exited), ct.byref(system), ct.byref(user)):
            return True
        return user.value >= limits.Basic.ProcessTime

    job = create(None, None)
    if not job:
        raise ct.WinError(ct.get_last_error())
    try:
        limits = _ExtendedLimits()
        limits.Basic.LimitFlags = (JOB_OBJECT_LIMIT_PROCESS_TIME | JOB_OBJECT_LIMIT_ACTIVE_PROCESS
                                   | JOB_OBJECT_LIMIT_PROCESS_MEMORY | JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE)
        limits.Basic.ActiveProcessLimit = 1
        limits.Basic.ProcessTime = cpu_seconds * 10_000_000  # Windows measures user time in 100 ns units.
        limits.ProcessMemoryLimit = memory_bytes
        if not configure(job, JobObjectExtendedLimitInformation, ct.byref(limits), ct.sizeof(limits)):
            raise ct.WinError(ct.get_last_error())
        if not assign(job, handle):
            raise ct.WinError(ct.get_last_error())
        yield over_budget
    finally:
        close(job)
