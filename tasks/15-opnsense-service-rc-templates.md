# Task 15: configd Actions, Templates, rc.d Service, and `plugins.inc.d`

## Objective
Create the OPNsense `configd` actions, `+TARGETS` and Jinja2 templates (including the read-only `syslog-ng-aili.conf` drop-in discovered in Step 0), FreeBSD `rc.d/aili`, and `etc/inc/plugins.inc.d/aili.inc`.

## Exact Files
1. `src/opnsense/service/conf/actions.d/actions_aili.conf`
2. `src/opnsense/service/templates/OPNsense/Aili/+TARGETS`
3. `src/opnsense/service/templates/OPNsense/Aili/aili.conf`
4. `src/opnsense/service/templates/OPNsense/Aili/secrets.env`
5. `src/opnsense/service/templates/OPNsense/Aili/rc.conf.d`
6. `src/opnsense/service/templates/OPNsense/Aili/syslog-ng-aili.conf`
7. `src/etc/rc.d/aili`
8. `src/etc/inc/plugins.inc.d/aili.inc`

## Contracts
- `actions_aili.conf`:
  - `start`, `stop`, `restart`, `status` (`/usr/local/etc/rc.d/aili ...`)
  - `run-once` (`python3 /usr/local/opnsense/scripts/OPNsense/Aili/aili_ctl.py run-once`)
  - `health` (`python3 /usr/local/opnsense/scripts/OPNsense/Aili/aili_ctl.py health`)
  - `check-config` (`python3 /usr/local/opnsense/scripts/OPNsense/Aili/aili_ctl.py check-config`)
  - `list-reports` (`parameters:%s %s`)
  - `get-report` (`parameters:%s %s %s`)
- `+TARGETS`:
  - `aili.conf:/usr/local/etc/aili/aili.conf`
  - `secrets.env:/usr/local/etc/aili/secrets.env`
  - `rc.conf.d:/etc/rc.conf.d/aili`
  - `syslog-ng-aili.conf:/usr/local/etc/syslog-ng.conf.d/syslog-ng-aili.conf`
- `syslog-ng-aili.conf` (Jinja2 template):
  - Only active when `OPNsense.Aili.general.enabled == '1'`.
  - Mirrors `s_all` streams (`system`, `filter`, `audit`, `resolver`, `configd`, `lighttpd`) to `/var/log/aili/sources/<name>/<name>_${YEAR}${MONTH}${DAY}.log` with `owner("root") group("_aili") perm(0640) dir_owner("root") dir_group("_aili") dir_perm(0750) create-dirs(yes) flags(syslog-protocol)`.
  - Never modifies any existing `/var/log/*` directory or core OPNsense file.
- `aili.conf` template:
  - Renders `[general]`, `[sources]`, and `[schedules]` INI sections from `OPNsense.Aili.*`, defaulting `egress_mode = offline` and `sources` to `/var/log/aili/sources/<name>/<name>_*.log`.
- `rc.d/aili`:
  - FreeBSD `/bin/sh` script using `. /etc/rc.subr` and `/usr/sbin/daemon -f -u _aili -p ${pidfile}`.
  - `aili_prestart()` ensures `/var/db/aili` and `/var/log/aili/{system,security,nginx,summary,recommendations,alerts,archive}` exist and are owned by `_aili:_aili` (`0750`), and `/var/log/aili/sources` exists (`0750 root:_aili`).
- `plugins.inc.d/aili.inc`:
  - Implements `aili_services()`, `aili_xmlrpc_sync()`, `aili_syslog()`.

## Rules & Edge Cases
- Use Unix LF line endings (no `\r\n`).
- Ensure `_aili` never gets write access to `/usr/local/etc/aili/`, `/var/log/system/`, `/var/log/filter/`, or `/conf/config.xml`.

## Out of Scope
- Deploy/verify shell scripts (Task 16).

## Verification Command
`python -c "from pathlib import Path; req=['src/opnsense/service/conf/actions.d/actions_aili.conf','src/opnsense/service/templates/OPNsense/Aili/+TARGETS','src/opnsense/service/templates/OPNsense/Aili/aili.conf','src/opnsense/service/templates/OPNsense/Aili/secrets.env','src/opnsense/service/templates/OPNsense/Aili/rc.conf.d','src/opnsense/service/templates/OPNsense/Aili/syslog-ng-aili.conf','src/etc/rc.d/aili','src/etc/inc/plugins.inc.d/aili.inc']; assert all(Path(p).exists() and b'\r' not in Path(p).read_bytes() for p in req); print('SERVICE TEMPLATES OK')"`
