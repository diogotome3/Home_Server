# Uptime Kuma

Simple "is it up?" monitoring: checks the internet, the router and the services from the outside (ping, DNS, HTTP) and sends alerts to Discord.

Set up in [Step 6](../../Step6/README.md).

## Quick reference

| Item | Value |
| --- | --- |
| Image | `louislam/uptime-kuma:2` (not `latest`: it still points to v1) |
| Web interface | `http://<server-ip>:3001` |
| Database | SQLite (embedded), chosen in the v2 first-run setup |
| Data | `/srv/uptime-kuma` |
| Environment | `.env` with `SERVER_IP` (not in Git); template in `.env.example` |
| Restart policy | `unless-stopped` |
| Alerts | Discord webhook (notification "Discord homelab", enabled by default on all monitors) |

The port is published **only on `${SERVER_IP}`**. If `.env` is missing, Compose only warns ("variable not set") and publishes the port on **all interfaces**, bypassing `ufw`. Always create `.env` before the first `docker compose up -d`.

## Monitors

| Group | Monitor | Type | Target | Why |
| --- | --- | --- | --- | --- |
| Network | Internet (1.1.1.1) | Ping | `1.1.1.1` | Tells "the internet is down" apart from "a service is down" |
| Network | Router NOS | Ping | `<router-ip>` | Nothing works without the router |
| Services | AdGuard DNS | DNS | `google.com` via resolver `<server-ip>:53`, record `A` | If DNS fails, every device loses names |
| Services | AdGuard web | HTTP(s) | `http://<server-ip>:8053`, codes `200-299` | Container and dashboard are up |
| Services | Home Assistant | HTTP(s) | `http://<server-ip>:8123`, codes `200-299` | The automations depend on it. Needs the `ufw` rule for `172.16.0.0/12` ([why](../../Step8/README.md#2-firewall)) |

Common settings for all monitors:

| Setting | Value |
| --- | --- |
| Heartbeat interval | 60 s |
| Retries | 2 |
| Heartbeat retry interval | 30 s |
| Resend notification if down X times | 0 (one alert when down, one when back up) |
| Domain name expiry notification | Off (no domains of my own) |

Type-specific settings:

- **Ping:** max packets 3, per-ping timeout 2 s, global timeout 10 s, numeric output on.
- **HTTP:** request timeout 10 s, IP family IPv4, **`http://`** (the dashboard has no TLS).

With these values a real failure is reported in about 2 minutes, without alerts for a single lost packet.

## Common tasks

Start, stop and logs (from this folder):

```bash
docker compose up -d
docker compose down
docker compose logs -f --tail 50
```

Update (within v2):

```bash
docker compose pull && docker compose up -d
docker image prune -f
```

Test the alerts:

```bash
docker stop adguardhome     # ~2 min later: AdGuard DNS and AdGuard web DOWN in Discord
docker start adguardhome    # UP messages
```

## Troubleshooting

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `"SERVER_IP" variable not set` | No `.env` in this folder (each service folder needs its own) | Copy `.env` / `.env.example` from another service; check `sudo ss -tulpn \| grep 3001` |
| Page freezes on "Create" after an upgrade | Browser cached the v1 page while v2 waits for the database setup | Reload with Ctrl+Shift+R (or a private window), choose SQLite |
| HTTP monitor: `SSL ... wrong version number` | Monitor URL uses `https://` on an HTTP-only service | Change the URL to `http://` |
| TCP monitor on port 22 always DOWN | Requests come from the Docker network (`172.x`); `ufw` only allows SSH from the LAN and the VPN | Not monitored here; Zabbix checks `sshd` from inside |
| No alerts when the internet is down | Discord needs the internet | Alerts arrive when the connection is back |

## Backup

Back up `/srv/uptime-kuma` (SQLite database with monitors, history and settings). Stop the container before copying for a consistent copy, or use Settings → Backup.

