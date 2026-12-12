#!/usr/bin/env python3
import argparse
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

def snapshot(root, pattern):
    result = {}
    for source in sorted(root.iterdir()):
        if source.is_symlink() or not source.is_dir():
            continue
        files = {}
        errors = []
        def onerror(exc):
            errors.append(str(exc))
        for base, dirs, names in os.walk(source, onerror=onerror, followlinks=False):
            for name in names:
                p = Path(base)/name
                if not p.match(pattern) or p.is_symlink():
                    continue
                try:
                    s = p.stat()
                    if p.is_file():
                        files[str(p)] = (s.st_dev, s.st_ino, s.st_size, s.st_mtime)
                except OSError as exc:
                    errors.append(str(exc))
        result[source.name] = (files, errors)
    return result

def main():
    p = argparse.ArgumentParser(description='Read-only syslog file diagnostics')
    p.add_argument('path', nargs='?', type=Path)
    p.add_argument('--minutes', type=float, default=5)
    p.add_argument('--sample', type=float, default=0, help='Seconds between growth samples')
    p.add_argument('--watch', type=float, default=0, help='Seconds between repeated checks')
    p.add_argument('--pattern', default='*.log')
    p.add_argument('--port', type=int, default=514)
    p.add_argument('--output-dir', type=Path)
    a = p.parse_args()
    if a.minutes <= 0 or min(a.sample,a.watch)<0 or not 1<=a.port<=65535:
        p.error('Invalid threshold, interval or port')
    if not a.path:
        print(command(['df','-hT']))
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
        first = snapshot(root,a.pattern)
        if a.sample:
            time.sleep(a.sample)
            second = snapshot(root,a.pattern)
        else:
            second = first
        rows = []
        now = time.time()
        for name in sorted(set(first)|set(second)):
            old,_ = first.get(name,({},[]))
            files,errors = second.get(name,({},[]))
            latest = max(files,key=lambda k:files[k][3]) if files else None
            age = round(now-files[latest][3],1) if latest else None
            growth = None
            if a.sample:
                previous = {(v[0],v[1]):v[2] for v in old.values()}
                growth = sum(max(0,v[2]-previous.get((v[0],v[1]),0)) for v in {(v[0],v[1]):v for v in files.values()}.values())
            status = 'PARTIAL' if errors else 'NO LOGS' if not latest else 'CLOCK SKEW' if age<0 else 'FRESH' if age<=a.minutes*60 else 'STALE'
            rows.append(dict(source=name,status=status,age_seconds=age,observed_growth_bytes=growth,latest_file=latest,errors=errors))
        print('\nSYSLOGPULSE | '+str(root))
        print('Services:',services)
        print('Listener inspection:',listeners or 'No matching sockets')
        print('Configuration paths:',config)
        for r in rows:
            print(f'{r["source"]!r:35} {r["status"]:12} age={r["age_seconds"]}s growth={r["observed_growth_bytes"]} bytes')
        if a.output_dir:
            out=Path(tempfile.mkdtemp(prefix='syslogpulse-',dir=a.output_dir))
            data=dict(root=str(root),services=services,listeners=listeners,config_paths=config,sources=rows)
            (out/'report.json').write_text(json.dumps(data,indent=2),encoding='utf-8')
            (out/'report.txt').write_text('\n'.join([str(services),listeners,str(config)]+[str(r) for r in rows]),encoding='utf-8')
            with (out/'report.csv').open('w',newline='',encoding='utf-8') as f:
                w=csv.DictWriter(f,fieldnames=['source','status','age_seconds','observed_growth_bytes','latest_file','errors'])
                w.writeheader();w.writerows(rows)
            print('Reports:',out)
        if not a.watch:
            break
        time.sleep(a.watch)

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        raise SystemExit(130)
    except OSError as exc:
        raise SystemExit(str(exc))
