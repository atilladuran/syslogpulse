# SyslogPulse

Vendor-neutral Linux syslog file freshness and growth diagnostics.

## Architecture & workflow

```mermaid
flowchart LR
 A["Discovery<br/>Paths / Services"] --> B["Inspection<br/>Sockets / Config paths"] --> C["Sampling<br/>Age / Growth"] --> D["Diagnostics<br/>Source status"] --> E["Reports<br/>CLI / TXT / CSV / JSON"]
 classDef input fill:#1e3a5f,stroke:#60a5fa,color:#fff;
 classDef engine fill:#134e4a,stroke:#2dd4bf,color:#fff;
 classDef output fill:#433878,stroke:#a78bfa,color:#fff;
 class A,B input;
 class C,D engine;
 class E output;
```

## Usage

Linux and Python 3; no third-party Python dependencies. Optional system tools: df, ss, systemctl.

```bash
git clone https://github.com/atilladuran/syslogpulse.git
cd syslogpulse
python3 syslogpulse.py
python3 syslogpulse.py /var/log/remote --minutes 5
python3 syslogpulse.py /var/log/remote --sample 10 --output-dir /tmp
python3 syslogpulse.py /var/log/remote --watch 60 --sample 5
```

Each immediate subdirectory represents a source; matching files are discovered recursively. The default pattern is *.log. The default freshness threshold is five minutes. Optional sampling measures observed positive file-size differences, not exact ingestion volume. Rotation, deletion, truncation and concurrent writes may affect results.

FRESH means recent modification, not proof of successful network delivery. STALE means older modification. NO LOGS means no matching files observed. PARTIAL means a scan error occurred. CLOCK SKEW means a future modification time.

Socket inspection checks the selected port (default 514) for TCP and UDP. A socket does not establish end-to-end delivery. Configuration inspection currently checks standard path presence only; it does not parse rules or validate syntax. No packets are captured and no services or source files are modified.

Reports are optional and may contain sensitive paths. Watch mode creates a new report per cycle if exports are enabled. Use reasonable sampling intervals for large archives.

## Status

Initial version 1.0.0; runtime validation pending. No license selected.

**Keywords:** linux, syslog, syslog-ng, rsyslog, log-monitoring, observability, siem, python, network-monitoring, troubleshooting, log-management.

## Terminal preview

![Illustrative terminal output](docs/terminal-preview.svg)

*Illustrative output using synthetic data; not a captured execution. Some lines are abbreviated for readability.*
