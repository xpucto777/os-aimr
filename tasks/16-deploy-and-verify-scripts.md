# Task 16: Development Deploy & Live VM Verification Scripts

## Objective
Create `tools/deploy_dev.sh` and `tools/verify_vm.sh` to deploy ONLY `os-aimr` files to `192.168.30.1` and prove service lifecycle, `_aimr` read/write isolation, local report generation, and zero core-file mutations.

## Exact Files
1. `tools/deploy_dev.sh`
2. `tools/verify_vm.sh`

## Contracts
- `tools/deploy_dev.sh`:
  - Targets `root@192.168.30.1` (overrideable via `AIMR_VM` env var).
  - Creates `_aimr` unprivileged user/group on FreeBSD if absent (`pw groupadd -n _aimr`, `pw useradd -n _aimr -g _aimr -d /nonexistent -s /usr/sbin/nologin -c "OPNsense AI Log Intelligence"`).
  - Copies only `os-aimr` files into their exact `/usr/local/...` and `/etc/rc.d/aimr` paths via `tar | ssh ... /bin/sh`.
  - Sets safe ownership/permissions (`chmod 755 /usr/local/etc/rc.d/aimr`, `750 /var/db/aimr /var/log/aimr`, `640 root:_aimr /usr/local/etc/aimr/*`).
  - Reloads `configd` (`service configd restart`), generates templates (`configctl template reload OPNsense/Aimr`), clears OPNsense MVC cache (`rm -rf /var/cache/opnsense/*` is NOT touched — only `configctl webgui restart` if needed or template reload + `syslog-ng` reload).
  - Validates PHP syntax (`php -l`) for every deployed `.php`/`.inc` file on the VM.
  - Strictly forbids modifying firewall rules, NAT, routing, DNS, `/conf/config.xml`, or existing `/var/log/*` permissions.
- `tools/verify_vm.sh`:
  - Runs non-destructive checks on `root@192.168.30.1`:
    1. `php -l` on all deployed PHP/inc files.
    2. `python3 -m py_compile` on all deployed Python files.
    3. `configctl aimr check-config` and `configctl aimr health`.
    4. `service aimr status` check (and `configctl aimr run-once` smoke run).
    5. Isolation proof as `_aimr` (`su -m _aimr -c ...`):
       - CAN read `/var/log/aimr/sources/system/*` (if mirrored) and write to `/var/db/aimr/.probe` (then removes probe).
       - CANNOT write to `/var/log/system/`, `/var/log/filter/`, or `/conf/config.xml` (expects failure).
       - CANNOT read `/conf/config.xml` (expects failure).
    6. Proves local reports exist in `/var/log/aimr/` (`summary/latest.json`, `security/latest.json`, `system/latest.json`, `recommendations/latest.json`).
    7. Prints clear `PASS`/`FAIL` summary and exits non-zero on any failure.

## Rules & Edge Cases
- Pure POSIX `/bin/sh` with LF line endings (note: VM root shell is `csh`, so always pipe/invoke via `/bin/sh`).
- Never modify `/conf/config.xml` or existing system log permissions.

## Out of Scope
- Stage 7–8 Email/WhatsApp activation.

## Verification Command
`python -c "from pathlib import Path; [p for p in ['tools/deploy_dev.sh','tools/verify_vm.sh'] if not (Path(p).exists() and b'\r' not in Path(p).read_bytes()) and (_ for _ in ()).throw(SystemExit(1))]; print('TOOLS OK')"`
