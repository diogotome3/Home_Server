# Zabbix
 
Full monitoring of the server from the inside: CPU, memory, disk, network, VPN traffic, disk health (SMART), with history, dashboards and alerts to Discord.
 
Set up in [Step 6](../../Step6/README.md).
 
## Quick reference
 
| Item | Value |
| --- | --- |
| Version | Zabbix 8.0 LTS |
| Containers | `zabbix-db` (`postgres:16-alpine`), `zabbix-server` and `zabbix-web` (`alpine-8.0-latest`) |
| Web interface | `http://<server-ip>:8080` |
| Database data | `/srv/zabbix/db` |
| Environment | `.env` with `SERVER_IP` and `DB_PASSWORD` (random, not in Git); template in `.env.example` |
| Memory limits | `zabbix-db` 768m, `zabbix-server` 300m, `zabbix-web` 250m |
| Agent | `zabbix-agent2` 8.0 on the Debian host (official Zabbix repository), port `10050` |
| Agent encryption | PSK (`/etc/zabbix/zabbix_agent2.psk`, identity `HomeLab-PSK`) |
| Alerts | Discord media type → user Admin → action "Report problems to Zabbix administrators" |
 
Only the web interface is published, on `${SERVER_IP}`. The server reaches the agent through `host.docker.internal` (set with `extra_hosts: host-gateway` in `compose.yml`).
 
## Host and templates
 
| Host | Interface | Templates |
| --- | --- | --- |
| HomeLab | Agent, DNS name `host.docker.internal`, connect to DNS, port `10050` | Linux by Zabbix agent, SMART by Zabbix agent 2 |
 
The default host "Zabbix server" (agent on `127.0.0.1`, inside the container) is disabled.
 
## Agent configuration
 
`/etc/zabbix/zabbix_agent2.conf` (changed lines):
 
```
Server=172.16.0.0/12
ServerActive=
Hostname=HomeLab
TLSConnect=psk
TLSAccept=psk
TLSPSKIdentity=HomeLab-PSK
TLSPSKFile=/etc/zabbix/zabbix_agent2.psk
```
 
Firewall rule so the server container can reach the agent:
 
```bash
sudo ufw allow from 172.16.0.0/12 to any port 10050 proto tcp
```
 
SMART needs root: `/etc/sudoers.d/zabbix-smartctl` (created with `sudo visudo -f`):
 
```
zabbix ALL=(ALL) NOPASSWD: /usr/sbin/smartctl
```
 
## Custom items and triggers
 
The SMART template doesn't discover every attribute of this HDD, and discovered items can't be the master of regular items. So a separate master item collects the same data:
 
| Item | Type | Key / preprocessing |
| --- | --- | --- |
| `[sda sat]: SMART data (custom)` | Zabbix agent, every 5m, not stored | `smart.disk.get["/dev/sda",sat]` |
| `[sda sat]: Current_Pending_Sector` | Dependent | `custom.smart.current_pending_sector[sda]`, JSONPath `$.current_pending_sector.value` |
| `[sda sat]: Offline_Uncorrectable` | Dependent | `custom.smart.offline_uncorrectable[sda]`, JSONPath `$.offline_uncorrectable.value` |
| `[sda sat]: Load_Cycle_Count` | Dependent | `custom.smart.load_cycle_count[sda]`, JSONPath `$.load_cycle_count.value` |
 
| Trigger | Severity | Expression |
| --- | --- | --- |
| HDD sda: pending sectors detected | High | `last(/HomeLab/custom.smart.current_pending_sector[sda])>0` |
| HDD sda: uncorrectable sectors detected | High | `last(/HomeLab/custom.smart.offline_uncorrectable[sda])>0` |
 
These live in the Zabbix database, not in Git. Recreate them after a reinstall.
 
## Dashboard "HomeLab"
 
- Graphs: CPU (utilization + load average), disk `sda` (utilization, read/write rate), network `enp5s0` and VPN `wg0` (download up, upload down), HDD temperature, HDD errors (should stay at 0).
- Gauges with thresholds: memory, disk space `/`, free swap (inverted colours).
- Values: uptime, SMART self-test, temperature, reallocated sectors, power-on hours, load cycles.
- Current problems.
 
## Common tasks
 
Start, stop and logs (from this folder):
 
```bash
docker compose up -d
docker compose down
docker compose logs -f zabbix-server
```
 
Agent:
 
```bash
sudo systemctl status zabbix-agent2
sudo systemctl restart zabbix-agent2
/usr/sbin/zabbix_agent2 -V              # not in the normal user's PATH
```
 
Check the agent connection: the **ZBX** icon of the host in Data collection → Hosts must be green. (With PSK on, a plain `zabbix_get` from the server container is refused by the agent, which is expected.)
 
Test the alerts:
 
```bash
sudo systemctl stop zabbix-agent2    # ~3–5 min: "agent is not available" in Discord
sudo systemctl start zabbix-agent2   # resolution message
```
 
Updates: minor 8.0.x releases come with `docker compose pull && docker compose up -d` (server and web) and `sudo apt full-upgrade` (agent).
 
## Troubleshooting
 
| Symptom | Likely cause | Fix |
| --- | --- | --- |
| Web: "the table dbversion was not found" | Schema still being created on first start | Wait; follow `docker logs -f zabbix-server` |
| Schema import loops with `conn closed` and PostgreSQL in "recovery mode" | PostgreSQL OOM-killed (memory limit too low for the import) | Raise `mem_limit` of `zabbix-db`, wipe `/srv/zabbix/db`, start again |
| Host "Zabbix server": `network error` / `interface unavailable` | Default host points to `127.0.0.1` inside the container | Use DNS `host.docker.internal`; disable the default host |
| Agent unreachable from the server | `Server=` or the `ufw` rule for `172.16.0.0/12` missing; PSK mismatch | Check agent config, `ufw status`, Encryption tab of the host |
| Problem shown but nothing in Discord, Action log empty | Trigger action disabled by default | Enable "Report problems to Zabbix administrators" |
| Action log: `URL value "{$ZABBIX.URL}" must contain a schema` | Discord media type needs the frontend URL | Administration → Macros: `{$ZABBIX.URL}` = `http://<server-ip>:8080` |
| Media type Test fails on `{EVENT.SOURCE}` | The Test dialog doesn't resolve macros | Fill the fields with sample values, or test with a real problem |
| SMART items missing / `smartctl` errors | No sudo rule for `zabbix` | Add the sudoers file above, restart the agent |
 
## Backup
 
Don't copy `/srv/zabbix/db` while PostgreSQL is running. Use a dump (part of the Step 7 backup script):
 
```bash
docker exec zabbix-db pg_dump -U zabbix zabbix > zabbix.sql
```
 
Also keep: `.env` (DB password), `/etc/zabbix/zabbix_agent2.conf`, the PSK file and the sudoers file (or this README to recreate them).
