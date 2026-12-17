# Step 5 — VPN (WireGuard)

## Goals

- Reach the home network and the server's services **securely from anywhere**.
- Keep everything closed to the internet **except one UDP port** for the VPN.
- Use a **fixed name** for the home connection, even though the public IP is dynamic (DuckDNS).
- Use AdGuard (Step 4) **outside home** too.
- Choose between **split tunnel** and **full tunnel** on the phone.

## Design

| Item | Value |
| --- | --- |
| VPN software | WireGuard (manual setup, `wg-quick`) |
| VPN subnet | `10.8.0.0/24` (server `10.8.0.1`, phone `10.8.0.2`, Linux PC `10.8.0.3`) |
| Port | `51820/udp`, the only port forwarded on the router |
| Endpoint | `<your-ddns-name>.duckdns.org` (DuckDNS, updated by the server) |
| VPN interface on the server | `wg0` |
| Outgoing interface for NAT | `enp5s0` |

I chose `10.8.0.0/24` because it doesn't overlap with the home network or with the usual networks in hotels, cafés and mobile operators. If the networks overlapped, the phone wouldn't know where to send the traffic.

## What was done

### 1. Turn on IP forwarding

The server has to forward packets from the VPN to the home network and the internet. Docker already turns this on when it starts, but the VPN shouldn't depend on Docker:

```bash
echo 'net.ipv4.ip_forward=1' | sudo tee /etc/sysctl.d/99-forward.conf
sudo sysctl --system
```

### 2. Install WireGuard

```bash
sudo apt install -y wireguard qrencode
```

`qrencode` creates a QR code so the phone can import its configuration.

### 3. Generate the keys

Each side has a **private key** (never leaves its owner) and a **public key** (given to the other side).

```bash
# /etc/wireguard is only accessible to root, so the whole command (including cd) runs as root:
#   cd /etc/wireguard       -> go to the WireGuard folder
#   umask 077               -> new files are readable only by root (-rw-------)
#   wg genkey               -> generate a random PRIVATE key
#   tee server.key          -> save the private key and pass it to the next command
#   wg pubkey > server.pub  -> derive the PUBLIC key from the private key and save it
sudo sh -c 'cd /etc/wireguard && umask 077 && wg genkey | tee server.key | wg pubkey > server.pub'

# Same for the phone:
sudo sh -c 'cd /etc/wireguard && umask 077 && wg genkey | tee phone.key | wg pubkey > phone.pub'
```

### 4. Server configuration

`sudo nano /etc/wireguard/wg0.conf`:

```ini
[Interface]
Address = 10.8.0.1/24
ListenPort = 51820
PrivateKey = <server-private-key>
PostUp = nft add table ip wg; nft add chain ip wg post '{ type nat hook postrouting priority 100; }'; nft add rule ip wg post ip saddr 10.8.0.0/24 oifname "enp5s0" masquerade
PostDown = nft delete table ip wg

[Peer]
# phone
PublicKey = <phone-public-key>
AllowedIPs = 10.8.0.2/32
```

- `PostUp` / `PostDown`: when the tunnel starts, create a NAT rule (`masquerade`) so traffic from the VPN leaves through `enp5s0` with the server's IP. The router and the other devices reply to the server, which sends the reply back through the tunnel. When the tunnel stops, the rule is deleted.
- `AllowedIPs` on the server: the IP this peer is **allowed to use** inside the VPN. Here it's one address (`/32`) per device.
- Comments in `.conf` files start with `#`. Everything after it is ignored, so a `#` must never be inside a value.

Protect the file, because it contains the private key:

```bash
sudo chmod 600 /etc/wireguard/wg0.conf
```

### 5. Firewall

```bash
sudo ufw allow 51820/udp                                   # WireGuard
sudo ufw allow from 10.8.0.0/24 to any port 22 proto tcp   # SSH also through the VPN
sudo ufw route allow in on wg0 out on enp5s0               # from the VPN to the home network and the internet
```

Without the `route` rule, the VPN reaches only the server itself and nothing behind it.

### 6. Start the tunnel

```bash
sudo systemctl enable --now wg-quick@wg0   # start now and on every boot
sudo wg show                               # tunnel status, peers, last handshake
```

After changing `wg0.conf`:

```bash
sudo systemctl restart wg-quick@wg0
```

### 7. Dynamic DNS with DuckDNS

The public IP changes from time to time. DuckDNS gives a **fixed name** that always points to it, and the server updates it.

1. Create a subdomain on [duckdns.org](https://www.duckdns.org) and copy the token.
2. Save the token in a file only root can read. The command starts with a **space**, so it isn't saved in the bash history:

   ```bash
    sudo sh -c 'echo "<duckdns-token>" > /root/.duckdns-token && chmod 600 /root/.duckdns-token'
   ```

3. Test the update and the name:

   ```bash
   sudo sh -c 'curl -s "https://www.duckdns.org/update?domains=<your-ddns-name>&token=$(cat /root/.duckdns-token)&ip="; echo'   # OK
   dig +short <your-ddns-name>.duckdns.org   # must return the same IP as:
   curl -4 ifconfig.me ; echo
   ```

   With `ip=` empty, DuckDNS uses the IP the request came from, which is the home public IP.

4. Update it every 5 minutes in **root's** crontab (`sudo crontab -e`):

   ```
   */5 * * * * curl -s "https://www.duckdns.org/update?domains=<your-ddns-name>&token=$(cat /root/.duckdns-token)&ip=" > /dev/null
   ```

I chose DuckDNS over the router's DDNS because the server controls it and it doesn't depend on the ISP router.

### 8. Port forwarding on the router (NOS)

| Field | Value |
| --- | --- |
| Destination IP | `<server-ip>` (the server) |
| Protocol | UDP |
| External port | 51820 |
| Internal port | 51820 |

Only this port. **No DMZ**, and never SSH or the web interfaces.

### 9. Phone configuration

`sudo nano /etc/wireguard/phone.conf`:

```ini
[Interface]
PrivateKey = <phone-private-key>
Address = 10.8.0.2/32
DNS = <server-ip>

[Peer]
PublicKey = <server-public-key>
Endpoint = <your-ddns-name>.duckdns.org:51820
AllowedIPs = <lan-subnet>, 10.8.0.0/24   # split tunnel
PersistentKeepalive = 25
```

- `DNS = <server-ip>`: the phone uses AdGuard while connected.
- `Endpoint`: the **full** DuckDNS name with the port. Only the subdomain doesn't resolve.
- `AllowedIPs` on the phone: which traffic **goes into the tunnel**.
- `PersistentKeepalive = 25`: sends a small packet every 25 s, so the connection stays open on mobile networks.

Show the QR code in the terminal and scan it in the **WireGuard** app:

```bash
sudo sh -c 'qrencode -t ansiutf8 < /etc/wireguard/phone.conf'
```

### 10. Two tunnels: split and full

| | Split tunnel | Full tunnel |
| --- | --- | --- |
| `AllowedIPs` (phone) | `<lan-subnet>, 10.8.0.0/24` | `0.0.0.0/0, ::/0` |
| Server and home services | Yes | Yes |
| Internet traffic | Goes directly through the current network | Goes through home (home public IP) |
| Good for | Daily use | Public Wi-Fi, or when I need a Portuguese IP |
| Cost | Almost none | Speed limited by the home upload, more latency and battery |

Both live **only on the phone**; the server stays the same:

1. In the app: **+** → scan the QR → name it `HomeLab-split`.
2. Scan the same QR again → name it `HomeLab-full`.
3. In `HomeLab-full`: edit (pencil) → Peer → **Allowed IPs** = `0.0.0.0/0, ::/0` → save. Leave **"Exclude private IPs" off**, otherwise the home network leaves the tunnel.

Both use the same key and IP, so only one can be active at a time.

Then delete the phone's private key and config from the server:

```bash
sudo rm /etc/wireguard/phone.conf /etc/wireguard/phone.key
```

### 11. Test

Always test with **mobile data** (Wi-Fi off). At home on Wi-Fi the server is reachable anyway, and the router may not support connecting to its own public IP from inside (hairpin NAT).

- WireGuard app: recent "Latest handshake", and data received/sent increasing.
- Server: `sudo wg show` shows the peer with a recent `latest handshake` and growing `transfer`.
- Browser: `http://<server-ip>:8053` opens the AdGuard dashboard, and doesn't open with the VPN off.
- AdGuard **Query Log** shows queries from `10.8.0.2`.
- `ifconfig.me`: the mobile IP with `HomeLab-split`, the home public IP with `HomeLab-full`.

## Adding more devices

Each device gets **its own keys** and **its own VPN IP**. I keep a list of the IPs in my notes so none is repeated.

| VPN IP | Device |
| --- | --- |
| `10.8.0.1` | Server (`wg0`) |
| `10.8.0.2` | Phone |
| `10.8.0.3` | Linux PC |
| `10.8.0.4` – `.254` | Free |

### Linux PC (NetworkManager)

The key is generated **on the PC**, so the private key never leaves it.

On the PC:

```bash
sudo apt install -y wireguard-tools
umask 077
wg genkey | tee pc.key | wg pubkey > pc.pub
cat pc.pub
```

On the server, add the peer to `wg0.conf` and reload:

```bash
sudo nano /etc/wireguard/wg0.conf
```

```ini
[Peer]
# pc
PublicKey = <pc-public-key>
AllowedIPs = 10.8.0.3/32
```

```bash
sudo systemctl reload wg-quick@wg0   # applies the change without dropping the other peers
sudo wg show                         # the new peer is listed
sudo cat /etc/wireguard/server.pub   # needed for the PC config
```

On the PC, create `homelab.conf` (the file name becomes the connection name, max 15 characters):

```ini
[Interface]
PrivateKey = <pc-private-key>
Address = 10.8.0.3/32
DNS = <server-ip>

[Peer]
PublicKey = <server-public-key>
Endpoint = <your-ddns-name>.duckdns.org:51820
AllowedIPs = <lan-subnet>, 10.8.0.0/24
PersistentKeepalive = 25
```

Import it and turn off autoconnect:

```bash
sudo nmcli connection import type wireguard file homelab.conf
sudo nmcli connection modify homelab connection.autoconnect no
nmcli connection down homelab
```

Without `autoconnect no`, NetworkManager brings the tunnel up by itself, also at home. There `<lan-subnet>` is already the local network, and routing it through the tunnel can cut access to the server.

Test from outside: at home the PC is already on the LAN, so connect it to the **phone's hotspot** (mobile data, phone Wi-Fi off):

```bash
nmcli connection up homelab          # connect (only when away from home)
ping 10.8.0.1                        # the server through the VPN
ssh homelab                          # SSH through the VPN
nmcli connection down homelab        # disconnect
```

On the server, `sudo wg show` lists a recent *latest handshake* for the PC peer.

Clean up (the key is now stored by NetworkManager):

```bash
rm homelab.conf pc.key pc.pub
```

### Another phone

On the server:

```bash
sudo sh -c 'cd /etc/wireguard && umask 077 && wg genkey | tee phone2.key | wg pubkey > phone2.pub'
sudo cat /etc/wireguard/phone2.pub
sudo nano /etc/wireguard/wg0.conf    # add a [Peer] with phone2's public key and AllowedIPs = 10.8.0.4/32
sudo systemctl reload wg-quick@wg0
sudo nano /etc/wireguard/phone2.conf # same as phone.conf, with phone2's private key and Address = 10.8.0.4/32
sudo sh -c 'qrencode -t ansiutf8 < /etc/wireguard/phone2.conf'
```

Scan the QR in the WireGuard app (and create the split/full tunnels if needed), test with mobile data, then:

```bash
sudo rm /etc/wireguard/phone2.conf /etc/wireguard/phone2.key
```

### Removing a device

Delete its `[Peer]` block from `wg0.conf` and run `sudo systemctl reload wg-quick@wg0`. It can't connect anymore.

## Lessons learned

- **"Unable to resolve host" in the app:** the endpoint needs the full name, `<your-ddns-name>.duckdns.org:51820`, not just the subdomain.
- **Tunnel names** in the Android app can't have spaces and have a 15-character limit (`HomeLab-split`, not `HomeLab split`).
- **`AllowedIPs` means different things on each side:** on the server, the IPs a peer may use; on the client, the traffic that goes into the tunnel.
- **Test from outside:** at home on Wi-Fi the test proves nothing, and it may even fail because of hairpin NAT.
- **With `DNS = <server-ip>`**, if the server or the home internet is down, the phone can't resolve names while the VPN is on. Turning the VPN off fixes it.
- **Private keys never go into Git**, and neither does the DuckDNS token. The real DuckDNS name stays out of the repository too, because it points directly to my home IP.

## Next step

**Step 6:** monitoring (Zabbix, Uptime Kuma) and Discord alerts.
