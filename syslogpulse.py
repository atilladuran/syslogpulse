#!/usr/bin/env python3
import argparse
import fcntl
import resource
import stat
import math
import sys
import csv
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

def command(args):
    if not shutil.which(args[0]):
        return 'UNAVAILABLE'
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=10)
        return (p.stdout + p.stderr).strip() or f'exit={p.returncode}'
    except (OSError, subprocess.TimeoutExpired) as exc:
        return str(exc)

def snapshot(root, pattern, max_entries=20000, max_duration=60, max_rate=200):
    """Bound metadata discovery; return data and global partial flag."""
    result = {}
    deadline = time.monotonic() + max_duration
    count = 0
    next_entry = 0
    device = root.stat().st_dev
    def budget():
        nonlocal count, next_entry
        if count >= max_entries or time.monotonic() >= deadline:
            return False
        time.sleep(max(0, next_entry-time.monotonic()))
        if time.monotonic() >= deadline:
            return False
        count += 1
        next_entry = time.monotonic() + 1/max_rate
        return True
    with os.scandir(root) as sources:
        for source in sources:
            if not budget():
                return result, True
            try:
                info = source.stat(follow_symlinks=False)
                if not stat.S_ISDIR(info.st_mode) or info.st_dev != device:
                    continue
            except OSError:
                return result, True
            files, errors = {}, []
            result[source.name] = (files, errors)
            stack = [source.path]
            while stack:
                if time.monotonic() >= deadline:
                    return result, True
                try:
                    with os.scandir(stack.pop()) as entries:
                        for entry in entries:
                            if not budget():
                                return result, True
                            try:
                                info = entry.stat(follow_symlinks=False)
                                if info.st_dev != device:
                                    continue
                                if stat.S_ISDIR(info.st_mode):
                                    stack.append(entry.path)
                                elif stat.S_ISREG(info.st_mode) and Path(entry.name).match(pattern):
                                    files[entry.path] = (info.st_dev, info.st_ino, info.st_size, info.st_mtime)
                            except OSError:
                                if len(errors) < 10:
                                    errors.append('Metadata unavailable')
                except OSError:
                    if len(errors) < 10:
                        errors.append('Directory unavailable')
    return result, False

def main():
    p = argparse.ArgumentParser(description='Read-only syslog file diagnostics')
    p.add_argument('path', nargs='?', type=Path)
    p.add_argument('--minutes', type=float, default=5)
    p.add_argument('--sample', type=float, default=0, help='Seconds between growth samples')
    p.add_argument('--watch', type=float, default=0, help='Seconds between repeated checks')
    p.add_argument('--pattern', default='*.log')
    p.add_argument('--port', type=int, default=514)
    p.add_argument('--output-dir', type=Path)
    p.add_argument('--version', action='version', version='1.1.0')
    p.add_argument('--max-entries', type=int, default=20000)
    p.add_argument('--max-duration', type=int, default=60)
    p.add_argument('--max-rate', type=int, default=200)
    a = p.parse_args()
    if not (1 <= a.max_entries <= 100000 and 1 <= a.max_duration <= 600 and 1 <= a.max_rate <= 2000):
        p.error('Invalid scan budget')
    if not all(math.isfinite(v) for v in (a.minutes,a.sample,a.watch)) or a.sample > 300 or (a.watch and a.watch < 60):
        p.error('Watch interval must be at least 60 seconds; sample at most 300 seconds')
    if a.watch and a.output_dir:
        p.error('Report exports are supported only for one-shot scans')
    os.umask(0o077)
    os.nice(19)
    soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    resource.setrlimit(resource.RLIMIT_AS, (min(x for x in (soft,hard,256*1024*1024) if x != resource.RLIM_INFINITY),hard))
    lockdir = Path('/tmp') / f'syslogpulse-lock-{os.getuid()}'
    lockdir.mkdir(mode=0o700, exist_ok=True)
    info = lockdir.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise OSError('Unsafe lock directory')
    lock = os.fdopen(os.open(lockdir/'scan.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600),'r+')
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    if not a.path and not sys.stdin.isatty():
        p.error('Path required in noninteractive mode')
    if a.minutes <= 0 or min(a.sample,a.watch)<0 or not 1<=a.port<=65535:
        p.error('Invalid threshold, interval or port')
    if not a.path:
        print(command(['df','-hT','-l']))
        a.path = Path(input('Log root directory: ').strip()).expanduser()
    root = a.path.resolve()
    if not root.is_dir():
        p.error('Directory not found')
    while True:
        services = {s:command(['systemctl','is-active',s]) for s in ('syslog-ng','rsyslog')}
        listeners = command(['ss','-H','-lntu',f'sport = :{a.port}'])
        config = {}
        for base in ('/etc/syslog-ng','/etc/rsyslog.d','/etc/rsyslog.conf'):
            path = Path(base)
            config[base] = 'present' if path.exists() else 'not found'
        first, partial = snapshot(root,a.pattern,a.max_entries,a.max_duration,a.max_rate)
        if a.sample:
            time.sleep(a.sample)
            second, second_partial = snapshot(root,a.pattern,a.max_entries,a.max_duration,a.max_rate)
            partial = partial or second_partial
        else:
            second = first
        rows = []
        now = time.time()
        for name in sorted(set(first)|set(second)):
            old,old_errors = first.get(name,({},[]))
            files,errors = second.get(name,({},[]))
            latest = max(files,key=lambda k:files[k][3]) if files else None
            age = round(now-files[latest][3],1) if latest else None
            growth = None
            if a.sample:
                previous = {(v[0],v[1]):v[2] for v in old.values()}
                growth = sum(max(0,v[2]-previous.get((v[0],v[1]),0)) for v in {(v[0],v[1]):v for v in files.values()}.values())
            status = 'PARTIAL' if partial or errors or old_errors else 'NO LOGS' if not latest else 'CLOCK SKEW' if age<0 else 'FRESH' if age<=a.minutes*60 else 'STALE'
            if status == 'PARTIAL':
                growth = None
            rows.append(dict(source=name,status=status,age_seconds=age,observed_growth_bytes=growth,latest_file=latest,errors=errors))
        print('\nSYSLOGPULSE | '+str(root))
        if partial:
            print('[WARN] PARTIAL SCAN: discovery budget exhausted or metadata unavailable')
        print('Services:',services)
        print('Listener inspection:',listeners or 'No matching sockets')
        print('Configuration paths:',config)
        for r in rows:
            print(f'{r["source"]!r:35} {r["status"]:12} age={r["age_seconds"]}s growth={r["observed_growth_bytes"]} bytes')
        if a.output_dir:
            parent = a.output_dir / f'syslogpulse-reports-{os.getuid()}'
            parent.mkdir(mode=0o700, exist_ok=True)
            info = parent.lstat()
            if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
                raise OSError('Unsafe report directory')
            if sum(1 for _ in parent.iterdir()) >= 10:
                raise OSError('Report limit reached; move old reports manually')
            out=Path(tempfile.mkdtemp(prefix='scan-',dir=parent))
            data=dict(partial=partial,root=str(root),services=services,listeners=listeners,config_paths=config,sources=rows)
            (out/'report.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
            (out/'report.txt').write_text('\n'.join([str(services),listeners,str(config)]+[str(r) for r in rows]),encoding='utf-8')
            with (out/'report.csv').open('w',newline='',encoding='utf-8') as f:
                w=csv.DictWriter(f,fieldnames=['source','status','age_seconds','observed_growth_bytes','latest_file','errors'])
                w.writeheader();w.writerows(rows)
            print('Reports:',out)
        if not a.watch:
            return 2 if partial or any(r['status']=='PARTIAL' for r in rows) else 0
        time.sleep(a.watch)

if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        raise SystemExit(130)
    except (OSError, MemoryError, EOFError) as exc:
        raise SystemExit(str(exc))
