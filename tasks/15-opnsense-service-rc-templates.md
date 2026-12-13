# Task 15: configd Actions, Templates, rc.d Service, and `plugins.inc.d`

## Objective
Create the OPNsense `configd` actions, `+TARGETS` and Jinja2 templates (including the read-only `syslog-ng-aimr.conf` drop-in discovered in Step 0), FreeBSD `rc.d/aimr`, and `etc/inc/plugins.inc.d/aimr.inc`.

## Exact Files
1. `src/opnsense/service/conf/actions.d/actions_aimr.conf`
2. `src/opnsense/service/templates/OPNsense/Aimr/+TARGETS`
3. `src/opnsense/service/templates/OPNsense/Aimr/aimr.conf`
4. `src/opnsense/service/templates/OPNsense/Aimr/secrets.env`
5. `src/opnsense/service/templates/OPNsense/Aimr/rc.conf.d`
6. `src/opnsense/service/templates/OPNsense/Aimr/syslog-ng-aimr.conf`
7. `src/etc/rc.d/aimr`
8. `src/etc/inc/plugins.inc.d/aimr.inc`

## Contracts
- `actions_aimr.conf`:
  - `start`, `stop`, `restart`, `status` (`/usr/local/etc/rc.d/aimr ...`)
  - `run-once` (`python3 /usr/local/opnsense/scripts/OPNsense/Aimr/aimr_ctl.py run-once`)
  - `health` (`python3 /usr/local/opnsense/scripts/OPNsense/Aimr/aimr_ctl.py health`)
  - `check-config` (`python3 /usr/local/opnsense/scripts/OPNsense/Aimr/aimr_ctl.py check-config`)
  - `list-reports` (`parameters:%s %s`)
  - `get-report` (`parameters:%s %s %s`)
- `+TARGETS`:
  - `aimr.conf:/usr/local/etc/aimr/aimr.conf`
  - `secrets.env:/usr/local/etc/aimr/secrets.env`
  - `rc.conf.d:/etc/rc.conf.d/aimr`
  - `syslog-ng-aimr.conf:/usr/local/etc/syslog-ng.conf.d/syslog-ng-aimr.conf`
- `syslog-ng-aimr.conf` (Jinja2 template):
  - Only active when `OPNsense.Aimr.general.enabled == '1'`.
  - Mirrors `s_all` streams (`system`, `filter`, `audit`, `resolver`, `configd`, `lighttpd`) to `/var/log/aimr/sources/<name>/<name>_${YEAR}${MONTH}${DAY}.log` with `owner("root") group("_aimr") perm(0640) dir_owner("root") dir_group("_aimr") dir_perm(0750) create-dirs(yes) flags(syslog-protocol)`.
  - Never modifies any existing `/var/log/*` directory or core OPNsense file.
- `aimr.conf` template:
  - Renders `[general]`, `[sources]`, and `[schedules]` INI sections from `OPNsense.Aimr.*`, defaulting `egress_mode = offline` and `sources` to `/var/log/aimr/sources/<name>/<name>_*.log`.
- `rc.d/aimr`:
  - FreeBSD `/bin/sh` script using `. /etc/rc.subr` and `/usr/sbin/daemon -f -u _aimr -p ${pidfile}`.
  - `aimr_prestart()` ensures `/var/db/aimr` and `/var/log/aimr/{system,security,nginx,summary,recommendations,alerts,archive}` exist and are owned by `_aimr:_aimr` (`0750`), and `/var/log/aimr/sources` exists (`0750 root:_aimr`).
- `plugins.inc.d/aimr.inc`:
  - Implements `aimr_services()`, `aimr_xmlrpc_sync()`, `aimr_syslog()`.

## Rules & Edge Cases
- Use Unix LF line endings (no `\r\n`).
- Ensure `_aimr` never gets write access to `/usr/local/etc/aimr/`, `/var/log/system/`, `/var/log/filter/`, or `/conf/config.xml`.

## Out of Scope
- Deploy/verify shell scripts (Task 16).

## Verification Command
`python -c "from pathlib import Path; req=['src/opnsense/service/conf/actions.d/actions_aimr.conf','src/opnsense/service/templates/OPNsense/Aimr/+TARGETS','src/opnsense/service/templates/OPNsense/Aimr/aimr.conf','src/opnsense/service/templates/OPNsense/Aimr/secrets.env','src/opnsense/service/templates/OPNsense/Aimr/rc.conf.d','src/opnsense/service/templates/OPNsense/Aimr/syslog-ng-aimr.conf','src/etc/rc.d/aimr','src/etc/inc/plugins.inc.d/aimr.inc']; assert all(Path(p).exists() and b'\r' not in Path(p).read_bytes() for p in req); print('SERVICE TEMPLATES OK')"`
