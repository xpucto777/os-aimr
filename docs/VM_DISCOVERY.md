# OPNsense 26.7 VM Discovery Report (`192.168.30.1`)

**Date:** 2026-12-13  
**Mode:** Strictly read-only SSH inspection (`root@192.168.30.1`). No files, rules, permissions, or services were modified.

## 1. Platform & Runtime Versions

| Component | Version |
| --- | --- |
| OPNsense | `OPNsense 26.7 (amd64)` |
| FreeBSD | `15.1-RELEASE-p1` |
| PHP | `PHP 8.5.8 (cli) (NTS)` (built Jul 6 2026) |
| Python | `Python 3.13.14` |
| Default `root` shell | `csh`/`tcsh` (remote scripts MUST explicitly invoke `/bin/sh`) |

## 2. Installed Python Packages & Dependency Strategy

Pre-installed packages on the VM include:
- `py313-Jinja2-3.1.6`, `py313-pyyaml-6.0.3`, `py313-ujson-5.12.1`, `py313-jq-1.11.0`
- `py313-httpx-0.28.1_2`, `py313-requests-2.34.2`, `py313-urllib3-2.7.0,1`, `py313-aioquic-1.3.0_1`
- `py313-cryptography-48.0.0_1,1`, `py313-pyopenssl-26.2.0,1`, `py313-certifi-2026.5.20`
- `py313-sqlite3-3.13.14_10`, `py313-duckdb-1.5.4`, `py313-pandas-2.3.3_3,1`, `py313-numpy-2.4.6_1,1`
- `py313-python-dateutil-2.9.0`, `py313-tzdata-2026.2`, `py313-dnspython-2.8.0_1,1`

**Decision:** Keep the `os-aili` Python backend **100% pure Python 3.13 stdlib** (and tests using stdlib `unittest`). This avoids third-party dependency drift and guarantees identical behavior on both the Windows development host (Python 3.14) and the OPNsense 26.7 VM (Python 3.13).

## 3. Filesystem & Log Layout (`/var/log/`)

- **Mount:** `zroot/var/log on /var/log (zfs, local, noatime, noexec, nosuid, nfsv4acls)`
- **Installed `os-*` plugins:** None currently installed.
  - `/var/log/nginx/` does **not** exist yet.
  - `/var/log/suricata/` exists (`drwx------ root:wheel`) and is empty.
  - `/var/log/kea/` exists (`drwxr-x--- root:wheel`) and is empty.
  - `/var/log/ntp/` exists (`drwxr-xr-x root:wheel`) and is empty.
- **Active syslog-ng log directories (all RFC 5424 format):**

| Path | Dir Mode / Owner | Active File | File Mode / Owner | Sample App |
| --- | --- | --- | --- | --- |
| `/var/log/system/latest.log` | `0700 root:wheel` | `system_YYYYMMDD.log` | `0600 root:wheel` | `dhcp6c`, kernel, core |
| `/var/log/filter/latest.log` | `0700 root:wheel` | `filter_YYYYMMDD.log` | `0600 root:wheel` | `filterlog` (CSV) |
| `/var/log/audit/latest.log` | `0700 root:wheel` | `audit_YYYYMMDD.log` | `0600 root:wheel` | `sshd-session`, WebGUI auth |
| `/var/log/resolver/latest.log` | `0700 root:wheel` | `resolver_YYYYMMDD.log` | `0600 root:wheel` | `unbound` |
| `/var/log/configd/latest.log` | `0700 root:wheel` | `configd_YYYYMMDD.log` | `0600 root:wheel` | `configd.py` |
| `/var/log/lighttpd/latest.log` | `0700 www:www` | `lighttpd_YYYYMMDD.log` | `0600 root:www` | `lighttpd` |
| `/var/log/dnsmasq/latest.log` | `0700 root:wheel` | `dnsmasq_YYYYMMDD.log` | `0600 root:wheel` | `dnsmasq` |
| `/var/log/hostwatch/latest.log` | `0700 root:wheel` | `hostwatch_YYYYMMDD.log` | `0600 root:wheel` | `hostwatch` |
| `/var/log/ntpd/latest.log` | `0700 root:wheel` | `ntpd_YYYYMMDD.log` | `0600 root:wheel` | `ntpd` |

All syslog-ng streams follow **RFC 5424**:
```text
<PRI>1 YYYY-MM-DDTHH:MM:SS+00:00 HOST APP PID MSGID [meta sequenceId="N"] MSG
```
Examples observed:
- `system`: `<29>1 2026-12-13T09:00:46+00:00 OPNsense.internal dhcp6c 64127 - [meta sequenceId="1"] Sending Solicit on em1`
- `filter`: `<134>1 2026-12-13T09:00:56+00:00 OPNsense.internal filterlog 20006 - [meta sequenceId="5617"] 8,,,02f4...,em1,match,block,in,4,...`
- `audit`: `<38>1 2026-12-13T09:00:58+00:00 OPNsense.internal sshd-session 95838 - [meta sequenceId="13"] Accepted publickey for root from 192.168.1.199 port 53568 ssh2: ...`
- `resolver`: `<30>1 2026-12-13T08:54:51+00:00 OPNsense.internal unbound 41889 - [meta sequenceId="15"] [41889:0] info: start of service (unbound 1.25.1).`
- `configd`: `<14>1 2026-12-13T08:54:52+00:00 OPNsense.internal configd.py 400 - [meta sequenceId="64"] message ... [filter refresh_aliases] returned {"status": "ok"}`
- `lighttpd`: `<29>1 2026-12-13T08:51:55+00:00 OPNsense.internal lighttpd 7377 - [meta sequenceId="3"] ... server started (lighttpd/1.4.85)`

## 4. Critical Permission Finding & Read-Only Isolation Design

Because OPNsense 26.7 sets `0700 root:wheel` on `/var/log/{system,filter,audit,resolver,configd}` (`0700 www:www` on `/var/log/lighttpd`) and `0600` on the daily log files, an unprivileged `_aili` user **cannot** read those directories directly without altering existing log permissions (which is strictly forbidden).

However, `/usr/local/etc/syslog-ng.conf` (`@version:4.12`) ends with:
```text
@include "/usr/local/etc/syslog-ng.conf.d/*.conf"
```
And core `OPNsense/Syslog/+TARGETS` manages only four files:
- `syslog-ng-destinations.conf`
- `syslog-ng-local.conf`
- `syslog-ng-lockout.conf`
- `syslog-ng-config-events.conf`

**Native Zero-Mutation Solution:** `os-aili` renders its own drop-in `/usr/local/etc/syslog-ng.conf.d/syslog-ng-aili.conf` (via `+TARGETS`) that mirrors `s_all` streams (`system`, `filter`, `audit`, `resolver`, `configd`, `lighttpd`) to:
```text
/var/log/aili/sources/<name>/<name>_${YEAR}${MONTH}${DAY}.log
```
with `owner("root") group("_aili") perm(0640) dir_owner("root") dir_group("_aili") dir_perm(0750)`.

This guarantees:
- `_aili` has strictly **read-only** access (`0640 root:_aili`) to mirrored logs.
- Zero permission or file modifications to any existing `/var/log/*` directory or core OPNsense file.
- Direct read-only support remains enabled for non-syslog paths (e.g., `/var/log/suricata/eve.json`, `/var/log/nginx/*.log`) when installed and readable by `_aili`.

## 5. OPNsense 26.7 MVC & Service Conventions

Verified against installed core components (`Monit`, `hostwatch`):
- **Apply button partial:** `/usr/local/opnsense/mvc/app/views/layout_partials/base_apply_button.volt` (`reconfigureAct`, `data_endpoint`, `data_service_widget`, `change_message_base_form`).
- **ACL:** `/usr/local/opnsense/mvc/app/models/OPNsense/Aili/ACL/ACL.xml` (`<acl><page-services-aili>...<patterns>...</patterns></page-services-aili></acl>`).
- **Menu:** `/usr/local/opnsense/mvc/app/models/OPNsense/Aili/Menu/Menu.xml` (`<menu><Services><Aili cssClass="..."><Dashboard .../><Reports .../><Recommendations .../><Settings .../></Aili></Services></menu>`).
- **Controllers:**
  - `IndexController extends \OPNsense\Base\IndexController`
  - `Api\SettingsController extends ApiMutableModelControllerBase` (`$internalSaveRequiresAdmin = true`)
  - `Api\ServiceController extends ApiMutableServiceControllerBase`
- **Templates:** `/usr/local/opnsense/service/templates/OPNsense/Aili/+TARGETS`
- **configd actions:** `/usr/local/opnsense/service/conf/actions.d/actions_aili.conf`
- **Service registration:** `/usr/local/etc/inc/plugins.inc.d/aili.inc` (`aili_services()`, `aili_syslog()`, `aili_xmlrpc_sync()`)
- **FreeBSD `rc.d`:** `/usr/local/etc/rc.d/aili` using `. /etc/rc.subr`, `/usr/sbin/daemon`, running under dedicated unprivileged user `_aili`.
