# Step 6 — Monitoring and alerts

## Goals

- Know **when something breaks** without having to look: alerts on my phone through Discord.
- Check the services **from the outside** and the server **from the inside** (CPU, memory, disk, network).
- Watch the **health of the old HDD** (SMART), not only how full it is.
- Run a **weekly security audit** for things monitoring doesn't see.
- See the monitoring traffic in Wireshark and **encrypt it**.

## Design

| Tool | Role | Where |
| --- | --- | --- |
| Discord (private server, webhook) | Alert channel | Internet |
| Uptime Kuma | External checks: ping, DNS, HTTP | Docker, `<server-ip>:3001` ([README](../services/uptime-kuma/README.md)) |
| Zabbix 8.0 LTS | Metrics, history, dashboards, triggers | Docker (server, web, PostgreSQL), `<server-ip>:8080` ([README](../services/zabbix/README.md)) |
| Zabbix agent 2 | Collects data on the host | Debian, port `10050` |
| `audit.sh` | Weekly security checks | Root cron |

I chose Zabbix over Prometheus + Grafana because it's one tool for metrics, alerts and network devices (SNMP) and it fits in 4 GB of RAM. Grafana can be added later on top of it, when there is a second data source.

## What was done

### 1. Discord

- Created a private Discord server (new servers are private: only invited people can join). Deleted the invite links and left "Community" off.
- Created a `#homelab-alerts` channel and a **webhook** for it.
- The webhook URL is a secret (anyone with it can post): stored only in `/root/.discord-webhook` with `chmod 600`, and in my password manager.

```bash
sudo nano /root/.discord-webhook          # paste the URL
sudo chmod 600 /root/.discord-webhook     # nano creates it as 644
sudo sh -c 'curl -s -H "Content-Type: application/json" -d "{\"content\":\"homelab test\"}" "$(cat /root/.discord-webhook)"'
```

### 2. Uptime Kuma

```bash
mkdir -p ~/homelab/services/uptime-kuma && cd ~/homelab/services/uptime-kuma
cp ../adguard/.env ../adguard/.env.example .    # each service folder needs its own .env
nano compose.yml                                # image louislam/uptime-kuma:2, port ${SERVER_IP}:3001
docker compose up -d
sudo ss -tulpn | grep 3001                      # only <server-ip>:3001
```

First run of v2: choose **SQLite** as the database, then create the admin account. Then four monitors in two groups (Network: internet and router; Services: AdGuard DNS and web), all with a 60 s interval, 2 retries and Discord alerts. Details in the [service README](../services/uptime-kuma/README.md).

Test: `docker stop adguardhome` → DOWN alerts in about 2 minutes; `docker start adguardhome` → UP alerts.

### 3. Zabbix server

```bash
sudo mkdir -p /srv/zabbix/db
mkdir -p ~/homelab/services/zabbix && cd ~/homelab/services/zabbix
printf 'SERVER_IP=<server-ip>\nDB_PASSWORD=%s\n' "$(openssl rand -base64 24)" > .env
printf 'SERVER_IP=\nDB_PASSWORD=\n' > .env.example
nano compose.yml        # zabbix-db, zabbix-server, zabbix-web (alpine-8.0-latest)
docker compose up -d
docker logs -f zabbix-server
```

- `openssl rand` generates the database password; it's only used between the containers.
- On the first start the server creates the whole database schema. With the original `mem_limit: 300m`, PostgreSQL was **killed by the kernel** in the middle of the import, and the import looped forever. Fixed by raising the limit to `768m`, wiping `/srv/zabbix/db` and starting again.
- Web interface at `http://<server-ip>:8080`, default login `Admin` / `zabbix` (changed right away).

### 4. Zabbix agent 2 on the host

Debian 13 ships agent 7.0, so I used the official Zabbix 8.0 repository to match the server:

```bash
cd /tmp
wget https://repo.zabbix.com/zabbix/8.0/release/debian/pool/main/z/zabbix-release/zabbix-release_latest+debian13_all.deb
sudo dpkg -i zabbix-release_latest+debian13_all.deb
sudo apt update
apt policy zabbix-agent2      # 2:8.0.x from repo.zabbix.com (epoch 2 wins over Debian's 1:7.0)
sudo apt install -y zabbix-agent2
```

In `/etc/zabbix/zabbix_agent2.conf`: `Server=172.16.0.0/12` (the Docker networks), `ServerActive=` (empty), `Hostname=HomeLab`. Then:

```bash
sudo ufw allow from 172.16.0.0/12 to any port 10050 proto tcp
sudo systemctl restart zabbix-agent2
```

In the web interface I created the host **HomeLab** (groups *Linux servers* and *Zabbix servers*, template *Linux by Zabbix agent*) with the agent interface on **DNS name `host.docker.internal`**, connect to DNS, port `10050`. The default "Zabbix server" host pointed to `127.0.0.1` (the container itself) and was disabled.

### 5. Alerts to Discord

1. **Alerts → Media types → Discord:** enabled.
2. **Users → Admin → Media:** type Discord, *Send to* = webhook URL, all severities, then **Update**.
3. **Administration → Macros:** `{$ZABBIX.URL}` = `http://<server-ip>:8080`. Without it every message failed with "URL value must contain a schema".
4. **Alerts → Actions → Trigger actions:** enabled "Report problems to Zabbix administrators" (disabled by default).

Test: `sudo systemctl stop zabbix-agent2` → "agent is not available" in Discord after a few minutes; start it again → resolution message.

### 6. Disk health (SMART)

The Linux template alerts when the disk fills up or slows down, but not when it starts failing physically. The **SMART by Zabbix agent 2** template replaced the disk-check script I had planned:

```bash
sudo apt install -y smartmontools
sudo visudo -f /etc/sudoers.d/zabbix-smartctl    # zabbix ALL=(ALL) NOPASSWD: /usr/sbin/smartctl
sudo -u zabbix sudo -n /usr/sbin/smartctl -H /dev/sda
sudo systemctl restart zabbix-agent2
docker exec zabbix-server zabbix_get -s host.docker.internal -k smart.disk.discovery
```

Linked the template to HomeLab and ran the discovery rule with **Execute now**. Result: self-test passed, 29 °C, 0 reallocated sectors, 4420 power-on hours.

Three useful attributes (`Current_Pending_Sector`, `Offline_Uncorrectable`, `Load_Cycle_Count`) weren't discovered by the template. Discovered items can't be the master of a regular item, so I added a separate master item (`smart.disk.get["/dev/sda",sat]`, every 5 minutes) and three dependent items with JSONPath, plus two **High** triggers for pending and uncorrectable sectors above 0. Details in the [Zabbix README](../services/zabbix/README.md).

### 7. Dashboard

A dashboard of my own, **HomeLab**: CPU with load average, disk I/O, network and VPN, gauges for memory, disk space and free swap, uptime, current problems and a row for the HDD (health, temperature, errors, power-on hours, load cycles).

### 8. Encrypting the agent traffic (PSK)

Generated a pre-shared key and enabled it on both sides:

```bash
openssl rand -hex 32 | sudo tee /etc/zabbix/zabbix_agent2.psk
sudo chown zabbix:zabbix /etc/zabbix/zabbix_agent2.psk
sudo chmod 640 /etc/zabbix/zabbix_agent2.psk
```

Agent: `TLSConnect=psk`, `TLSAccept=psk`, `TLSPSKIdentity=HomeLab-PSK`, `TLSPSKFile=/etc/zabbix/zabbix_agent2.psk`, then restart. Web: host HomeLab → **Encryption** → PSK in both directions, same identity and key.

### 9. Weekly audit

`scripts/audit.sh` (in Git, no secrets) installed to `/usr/local/bin` and run by root's cron every Monday at 08:00. It reports to Discord if:

- my user is in the `docker` group;
- `ufw` is off;
- a container publishes ports on all interfaces (`0.0.0.0` or `[::]`);
- an expected container isn't running;
- a reboot is pending;
- there are packages to update;
- SSH accepts passwords.

Root's crontab:

```
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

*/5 * * * * curl -s "https://www.duckdns.org/update?domains=<your-ddns-name>&token=$(cat /root/.duckdns-token)&ip=" > /dev/null
0 8 * * 1 /usr/local/bin/audit.sh
```

The `PATH` line matters: cron's default `PATH` doesn't include `/usr/sbin`, where `ufw` and `sshd` live, so the script would report false problems. The first run found 4 packages to update; `sudo apt full-upgrade` fixed it (`unattended-upgrades` only installs Debian security updates).

### 10. The server's own DNS

`/etc/resolv.conf` was still the file written during the Debian install (when the server was on Wi-Fi): it pointed to the router, so the server and its containers (Uptime Kuma, Zabbix, `apt`, DuckDNS) resolved names **without AdGuard** and in plain text to the ISP. Nothing manages that file now (no `resolvconf`, `systemd-resolved` or `dhcpcd` service), so I replaced it by hand:

```bash
ls -l /etc/resolv.conf                 # regular file, not a symlink
sudo cp /etc/resolv.conf /etc/resolv.conf.bak
sudo nano /etc/resolv.conf
```

```
# Static: AdGuard first, Quad9 only if AdGuard is down
nameserver <server-ip>
nameserver 9.9.9.9
options timeout:2
```

Containers copy the host's DNS when they start, so I restarted them:

```bash
sudo docker restart uptime-kuma zabbix-server zabbix-web zabbix-db
```

Blocklists could break `apt`, `docker pull` or the alerts if they ever caught a domain the server needs, so the server gets its own client in AdGuard (**Settings → Client settings → Add client**):

| Setting | Value |
| --- | --- |
| Name | HomeLab server |
| Identifiers | `<server-ip>`, `172.16.0.0/12` (the containers) |
| Use global settings for Protection | Off |
| Filter requests, Browsing security, Parental control, Safe search | Off |
| Blocked services | None |
| Logs and statistics | Kept (queries still show in the query log) |
| Upstream DNS servers | Empty (same DoH upstreams as the rest of the network) |

So the server's DNS is still encrypted and logged, but nothing it asks for is blocked.

Test: `getent hosts discord.com` resolves and shows in the query log as "HomeLab server", status *Processed*; with `docker stop adguardhome` it still resolves through Quad9; after `docker start adguardhome` the queries from `<server-ip>` and the `172.x` containers show up again in the AdGuard query log.

## Packet captures

The traffic between the Zabbix server (container) and the agent (host) never leaves the server, so it can't be captured from the PC. To avoid installing anything on the server, I used a **temporary container** that shares the network of `zabbix-server` and is removed when it finishes:

```bash
sudo docker run --rm --net=container:zabbix-server -v /tmp:/cap alpine \
  sh -c "apk add --no-cache tcpdump >/dev/null && tcpdump -i any -n -c 200 -w /cap/zbx-plain.pcap 'tcp port 10050'"
sudo chown $USER /tmp/zbx-plain.pcap
# on the PC
scp homelab:/tmp/zbx-plain.pcap ~/ && wireshark ~/zbx-plain.pcap
```

| | Before (no encryption) | After (PSK) |
| --- | --- | --- |
| Protocol in Wireshark | ZABBIX | TLS |
| Follow → TCP Stream | `ZBXD` header, `{"request":"passive checks","data":[{"key":"vm.memory.size[total]"...}]}` and the reply `{"value":"3272519680"}` in plain text | Unreadable TLS records; only the PSK identity `HomeLab-PSK` is visible in the handshake |

**Conclusion:** by default anyone on the path can read which metrics are collected and their values. With PSK the connection is encrypted and only a server that knows the key can talk to the agent. The same reason is why SNMPv3 is used instead of v2c on network devices.

Cleanup: `sudo rm /tmp/zbx-*.pcap` and `sudo docker rmi alpine`. The `.pcap` files stay out of Git.

## Lessons learned

- **One `.env` per service folder.** Compose only reads the `.env` next to `compose.yml`. Without it, `${SERVER_IP}` is empty and the port is published on **all interfaces**, bypassing `ufw`, with only a warning.
- **`latest` isn't always the newest.** `louislam/uptime-kuma:latest` still points to v1; pin the major version (`:2`). Same idea for Zabbix: `alpine-8.0-latest`, never `latest`.
- **A frozen web page after an upgrade** can be the browser's cache of the old version. Ctrl+Shift+R first.
- **Memory limits are ceilings, not reservations.** The first start of a database (schema import) needs much more memory than normal use. `dmesg | grep -i oom` shows when the kernel killed a process.
- **Containers reach the host from `172.x` addresses**, so `ufw` rules written for the LAN don't apply to them (SSH monitor from Uptime Kuma, agent port for Zabbix).
- **Zabbix alerting has four switches** (media type, user media, macro `{$ZABBIX.URL}`, trigger action) and the Action log tells which one is failing.
- **The cron `PATH` is minimal.** Scripts that call admin tools need a `PATH` line in the crontab or full paths.
- **Check the server's own DNS, not only the clients'.** `/etc/resolv.conf` kept pointing to the router since the install, so the server itself was bypassing AdGuard. A second `nameserver` keeps it working when the container is down.
- **Monitoring that runs on the server dies with the server.** If the whole machine goes down, nothing alerts; an external "dead man's switch" (e.g. healthchecks.io) is a possible next improvement.

## Next step

**Step 7:** password manager (Bitwarden) with 2FA, and moving every homelab secret into it.
