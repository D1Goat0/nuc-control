#!/usr/bin/python3 -I
"""termbridge: run a command on a fresh pty for the panel's web terminal (Node has no pty of its own).

stdin -> pty, pty -> stdout, and fd 3 carries one control line per resize: "COLS ROWS\n".
Not named pty.py on purpose: that would shadow the stdlib module it imports.
"""
import fcntl, os, pty, select, signal, struct, sys, termios

pid, fd = pty.fork()
if pid == 0:
    os.execvp(sys.argv[1], sys.argv[1:])

def resize(cols, rows):
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack('HHHH', rows, cols, 0, 0))

resize(100, 30)
ctl = 3 if os.path.exists('/proc/self/fd/3') else None
srcs = [0, fd] + ([ctl] if ctl else [])
buf = b''
try:
    while True:
        r, _, _ = select.select(srcs, [], [])
        if fd in r:
            try: data = os.read(fd, 65536)
            except OSError: break  # child closed the pty
            if not data: break
            os.write(1, data)
        if 0 in r:
            data = os.read(0, 65536)
            if not data: break  # browser went away
            os.write(fd, data)
        if ctl in r:
            data = os.read(ctl, 4096)
            if not data: srcs.remove(ctl); continue
            buf += data
            while b'\n' in buf:
                line, buf = buf.split(b'\n', 1)
                try:
                    c, rr = (int(x) for x in line.split())
                    if 10 <= c <= 500 and 4 <= rr <= 200: resize(c, rr)
                except ValueError: pass
finally:
    try: os.kill(pid, signal.SIGHUP)
    except OSError: pass
    try: os.waitpid(pid, 0)
    except OSError: pass
