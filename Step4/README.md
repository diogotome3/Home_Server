# Step 4 — AdGuard Home (DNS and ad blocking)

## Goals

- Run my own **DNS server** that blocks ads, trackers and malicious domains.
- Send DNS queries to the internet **encrypted** (DNS-over-HTTPS).
- Point my **devices** at it, even though the ISP router can't hand it out automatically.
- Make sure it **survives a reboot**.

## What was done

### 1. Check that port 53 is free

```bash
sudo ss -tulpn | grep ':53 '
```

No output means nothing else is using the DNS port.

### 2. Run AdGuard Home with Docker

Configuration in `services/adguard/` (see [its README](../services/adguard/README.md)):

- `compose.yml`: ports published **only on the server's LAN IP** (`${SERVER_IP}`), never on `0.0.0.0` or IPv6.
- `.env`: `SERVER_IP=<server-ip>` (not in Git); `.env.example` is in Git.

```bash
cd ~/homelab/services/adguard
docker compose up -d
sudo ss -tulpn | grep ':53 '    # must show only <server-ip>:53 (tcp and udp)
```

### 3. Initial setup wizard

Opened `http://<server-ip>:3000` on the PC:

| Setting | Choice | Why |
| --- | --- | --- |
| Admin web interface | **All interfaces**, port **80** | These are the container's interfaces. Binding to the container IP (`172.18.0.x`) would break if Docker assigns a new one. Exposure is controlled by `ports:` in `compose.yml` |
| DNS server | **All interfaces**, port **53** | Same reason |
| Static IP warning | Ignored | AdGuard only sees the container's internal IP. The server already has a static IP (Step 2) |
| Device setup page | Skipped | It only shows instructions; the router can't hand out a custom DNS |

After the wizard, the web interface is at `http://<server-ip>:8053`. Port 3000 is only needed for the wizard and can be removed from `compose.yml`.

### 4. Upstream DNS (encrypted)

**Settings → DNS settings:**

| Setting | Value |
| --- | --- |
| Upstream DNS servers | `https://dns.quad9.net/dns-query` and `https://cloudflare-dns.com/dns-query` |
| Upstream mode | Parallel requests |
| Bootstrap DNS | `9.9.9.9` and `1.1.1.1` |

- **Upstreams:** where AdGuard forwards queries it doesn't block. DNS-over-HTTPS hides them from the ISP. Two providers give redundancy, and Quad9 also blocks known malware domains.
- **Bootstrap DNS:** plain DNS used **only** to find the IPs of the upstream hostnames (`dns.quad9.net`, `cloudflare-dns.com`). One IP from each provider keeps the redundancy at this level too.

### 5. Blocklists

**Filters → DNS blocklists:** the default **AdGuard DNS filter** is enabled (about 200,000 rules). Start with one well-maintained list; too many lists break websites.

### 6. Point devices at AdGuard

The ISP router can't change the DNS it hands out through DHCP, so DNS is set **manually on each device**.

**Linux PC** (NetworkManager, connection settings):

- IPv4: turn off automatic DNS, set DNS to `<server-ip>`. The IP itself stays automatic (DHCP).
- IPv6: keep the method automatic, but turn off automatic DNS and leave the DNS field empty. Otherwise the PC also gets the router's IPv6 DNS and bypasses AdGuard (AdGuard only listens on IPv4).

**Android phone:**

- Wi-Fi IP settings → **Static** (on this Android the DNS can only be changed this way):
  - IP address: a free IP **outside the router's DHCP range**, so it never conflicts with another device.
  - Gateway: the router; prefix length: `24`.
  - DNS 1: `<server-ip>`; DNS 2: **empty** (a second DNS would let the phone bypass AdGuard).
- **Private DNS: Off**, otherwise Android may ignore the Wi-Fi DNS.

Rule of thumb: **DHCP IP + manual DNS** → leave the IP alone. **Static IP** → always pick one outside the DHCP range.

### 7. Survive a reboot

Docker publishes the ports on the server's LAN IP, so it must start **after** `enp5s0` has that IP. With `allow-hotplug`, boot doesn't wait for the interface, and AdGuard could fail with "cannot assign requested address". Servers should use `auto`:

```bash
sudo cp /etc/network/interfaces /etc/network/interfaces.bak3
sudo sed -i 's/^allow-hotplug enp5s0/auto enp5s0/' /etc/network/interfaces
grep enp5s0 /etc/network/interfaces    # auto enp5s0
sudo reboot
```

With `auto`, the network only counts as ready once `enp5s0` has its IP, and Docker starts after that. After the reboot:

```bash
docker ps                          # adguardhome: Up
sudo ss -tulpn | grep ':53 '       # <server-ip>:53
dig homelab.home.arpa +short       # from the PC, if a DNS rewrite exists
```

## Lessons learned

- **Dashboard counters:** "Blocked adult websites" and "Blocked threats" only count when Parental control and Safe browsing are enabled (both off by default). Sites blocked by blocklists are counted under "Blocked ads".
- **Incognito mode doesn't bypass DNS by itself.** If something is blocked in a normal window but not in incognito, either a browser extension (disabled in incognito) was doing the blocking, or the browser uses its own "Secure DNS". Check the Query Log and turn off the browser's secure DNS.
- **`dig @<server> name`:** the `@` chooses **which DNS server to ask**; the answer is what is printed. Useful to test AdGuard before configuring any device.

## Next step

**Step 5:** VPN (WireGuard), to reach the home network securely from anywhere.
