"""Close only the emulators the test tools started: own(pid) records pid + start time, killmine() ends exactly those. Never by program name."""
import os, sys
LIST = os.path.join(os.path.dirname(os.path.abspath(__file__)), '_own_pids%s.txt' % (('_' + os.environ['LT_PORT']) if os.environ.get('LT_PORT') else ''))   # LT_PORT: per worker
MAC = sys.platform == 'darwin'


def start_time(pid):
    """start time of a running process as seconds since the epoch (None if it is gone); macOS / other POSIX: ps -o lstart="""
    import subprocess, time
    r = subprocess.run(['ps', '-o', 'lstart=', '-p', str(pid)], capture_output=True, text=True, env=dict(os.environ, LC_ALL='C'))
    t = r.stdout.strip()
    if r.returncode or not t: return None
    try: return time.mktime(time.strptime(t, '%a %b %d %H:%M:%S %Y'))
    except ValueError: return None


def started(pid):
    if MAC:
        t = start_time(pid)
        return None if t is None else '%d' % t
    import win32api, win32con, win32process
    try: h = win32api.OpenProcess(win32con.PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    except Exception: return None
    try:
        if win32process.GetExitCodeProcess(h) != 259: return None
        return win32process.GetProcessTimes(h)['CreationTime'].strftime('%Y%m%d%H%M%S%f')
    finally: win32api.CloseHandle(h)


_hook = []


def own(pid):
    """remember it; whatever happens to the test, the emulator goes with it (set KEEP_EMU to leave it open)"""
    t = started(pid)
    if t: open(LIST, 'a').write('%d %s\n' % (pid, t))
    if not _hook and not os.environ.get('KEEP_EMU'): import atexit; _hook.append(atexit.register(killmine))


def _kill(pid):
    if MAC:
        try: os.kill(pid, 9)
        except OSError: pass
    else:
        import subprocess
        subprocess.run(['taskkill', '/PID', str(pid), '/F'], capture_output=True)


def killmine():
    n = 0
    try: lines = open(LIST).read().split('\n')
    except OSError: return 0
    for l in lines:
        w = l.split()
        if len(w) == 2 and started(int(w[0])) == w[1]: _kill(int(w[0])); n += 1
    try: os.remove(LIST)
    except OSError: pass
    return n


if __name__ == '__main__': print('closed', killmine())
