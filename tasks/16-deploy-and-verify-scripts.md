# Task 16: Development Deploy & Live VM Verification Scripts

## Objective
Create `tools/deploy_dev.sh` and `tools/verify_vm.sh` to deploy ONLY `os-aili` files to `192.168.30.1` and prove service lifecycle, `_aili` read/write isolation, local report generation, and zero core-file mutations.

## Exact Files
1. `tools/deploy_dev.sh`
2. `tools/verify_vm.sh`

## Contracts
- `tools/deploy_dev.sh`:
  - Targets `root@192.168.30.1` (overrideable via `AILI_VM` env var).
  - Creates `_aili` unprivileged user/group on FreeBSD if absent (`pw groupadd -n _aili`, `pw useradd -n _aili -g _aili -d /nonexistent -s /usr/sbin/nologin -c "OPNsense AI Log Intelligence"`).
  - Copies only `os-aili` files into their exact `/usr/local/...` and `/etc/rc.d/aili` paths via `tar | ssh ... /bin/sh`.
  - Sets safe ownership/permissions (`chmod 755 /usr/local/etc/rc.d/aili`, `750 /var/db/aili /var/log/aili`, `640 root:_aili /usr/local/etc/aili/*`).
  - Reloads `configd` (`service configd restart`), generates templates (`configctl template reload OPNsense/Aili`), clears OPNsense MVC cache (`rm -rf /var/cache/opnsense/*` is NOT touched — only `configctl webgui restart` if needed or template reload + `syslog-ng` reload).
  - Validates PHP syntax (`php -l`) for every deployed `.php`/`.inc` file on the VM.
  - Strictly forbids modifying firewall rules, NAT, routing, DNS, `/conf/config.xml`, or existing `/var/log/*` permissions.
- `tools/verify_vm.sh`:
  - Runs non-destructive checks on `root@192.168.30.1`:
    1. `php -l` on all deployed PHP/inc files.
    2. `python3 -m py_compile` on all deployed Python files.
    3. `configctl aili check-config` and `configctl aili health`.
    4. `service aili status` check (and `configctl aili run-once` smoke run).
    5. Isolation proof as `_aili` (`su -m _aili -c ...`):
       - CAN read `/var/log/aili/sources/system/*` (if mirrored) and write to `/var/db/aili/.probe` (then removes probe).
       - CANNOT write to `/var/log/system/`, `/var/log/filter/`, or `/conf/config.xml` (expects failure).
       - CANNOT read `/conf/config.xml` (expects failure).
    6. Proves local reports exist in `/var/log/aili/` (`summary/latest.json`, `security/latest.json`, `system/latest.json`, `recommendations/latest.json`).
    7. Prints clear `PASS`/`FAIL` summary and exits non-zero on any failure.

## Rules & Edge Cases
- Pure POSIX `/bin/sh` with LF line endings (note: VM root shell is `csh`, so always pipe/invoke via `/bin/sh`).
- Never modify `/conf/config.xml` or existing system log permissions.

## Out of Scope
- Stage 7–8 Email/WhatsApp activation.

## Verification Command
`python -c "from pathlib import Path; [p for p in ['tools/deploy_dev.sh','tools/verify_vm.sh'] if not (Path(p).exists() and b'\r' not in Path(p).read_bytes()) and (_ for _ in ()).throw(SystemExit(1))]; print('TOOLS OK')"`
