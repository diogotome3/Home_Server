# AdGuard Home
 
Network DNS server: blocks ads, trackers and malicious domains, and forwards everything else to encrypted upstreams (DNS-over-HTTPS).
 
Set up in [Step 4](../../Step4/README.md).
 
## Quick reference
 
| Item | Value |
| --- | --- |
| Image | `adguard/adguardhome:latest` |
| Web interface | `http://<server-ip>:8053` |
| DNS | `<server-ip>:53` (TCP and UDP), IPv4 only |
| Setup wizard | `<server-ip>:3000` (only for the first setup; remove afterwards) |
| Data | `/srv/adguard/work` and `/srv/adguard/conf` (config: `conf/AdGuardHome.yaml`) |
| Environment | `.env` with `SERVER_IP` (not in Git); template in `.env.example` |
| Restart policy | `unless-stopped` (starts on boot, restarts on failure) |
 
Ports are published **only on `${SERVER_IP}`**, never on `0.0.0.0` or IPv6. Docker bypasses `ufw`, and the server has a public IPv6 address.
 
## Configuration summary
 
- **Upstreams:** `https://dns.quad9.net/dns-query`, `https://cloudflare-dns.com/dns-query` (parallel requests)
- **Bootstrap DNS:** `9.9.9.9`, `1.1.1.1`
- **Blocklists:** AdGuard DNS filter
- **Listen interfaces (inside the container):** all interfaces
 
## Common tasks
 
Start, stop and logs (from this folder):
 
```bash
docker compose up -d
docker compose down
docker compose logs -f --tail 50
```
 
Update to the latest image:
 
```bash
docker compose pull && docker compose up -d
docker image prune -f
```
 
Health checks:
 
```bash
docker ps --filter name=adguardhome      # Up
sudo ss -tulpn | grep ':53 '             # <server-ip>:53 only
dig @<server-ip> example.com +short      # resolves
dig @<server-ip> doubleclick.net +short  # 0.0.0.0 (blocked)
```
 
Unblock a site that broke: **Query Log** → find the domain → **Unblock** (adds it to the allowlist).
 
## Adding a new device
 
The ISP router can't hand out this DNS, so each device is configured manually:
 
- **Linux (NetworkManager):** IPv4 DNS → `<server-ip>` with automatic DNS off; IPv6 → automatic DNS off, DNS field empty.
- **Android:** Wi-Fi → static IP **outside the DHCP range**, DNS 1 → `<server-ip>`, DNS 2 empty; **Private DNS: Off**.
- **iPhone:** Wi-Fi → (i) → Configure DNS → Manual → only `<server-ip>`.
- **Browsers:** turn off "Secure DNS" / "DNS over HTTPS", or they bypass AdGuard.
 
Check it works: the device's IP should appear in the **Query Log**.
 
## Troubleshooting
 
| Symptom | Likely cause | Fix |
| --- | --- | --- |
| No internet on configured devices | Container stopped | `docker compose up -d`; check `docker compose logs` |
| Container fails after boot with "cannot assign requested address" | Docker started before `enp5s0` had its IP | Use `auto enp5s0` (not `allow-hotplug`) in `/etc/network/interfaces` |
| A device's queries don't show in the Query Log | Device uses another DNS (IPv6 DNS from the router, Private DNS, browser Secure DNS) | Check the device settings above |
| A website stopped working | Domain on a blocklist | Unblock it from the Query Log |
 
## Backup
 
Back up `/srv/adguard` (configuration and query statistics). Restoring = copying the folder back and running `docker compose up -d`.
 
