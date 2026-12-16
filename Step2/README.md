# Step 2 — Networking

## Goals

- Move the server from **Wi-Fi to the Ethernet cable**.
- Give the server a **fixed IP** that never changes.
- Know what the **ISP router** can do, and check for **CGNAT**.
- Identify the **USB-Ethernet adapter** for later labs.

## What was done

### 1. Investigate the ISP router

Router: NOS **CHITA-Hub5**, managed through the NOS Net portal/app.

| Feature | Finding | Decision |
| --- | --- | --- |
| DHCP pool | Covered the whole subnet, but can be changed | Shrink it, leaving the top of the subnet for static IPs |
| DHCP reservation | Not found | Static IP configured on the server, outside the pool |
| DNS handed out by DHCP | Not configurable (router uses the ISP's DNS) | Set DNS manually on each device (Step 4) |
| Dynamic DNS (DDNS) | Available | Use it for the VPN endpoint (Step 5) |
| Port forwarding | Available | Forward only the VPN port (Step 5) |
| Bridge mode (LAN port 4) | Available | Not used for now; keep LAN 4 free for a future OPNsense router |
| DMZ | Available | **Never** use it for the server (it would expose everything) |
| IPv6 firewall | Not found in the portal | The server is protected by `ufw` (no IPv6 `ALLOW` rules) |

The server is plugged into **LAN 1–3**, never LAN 4: if bridge mode were ever turned on, a device on LAN 4 would get a public IP with no router protection.

### 2. Check for CGNAT

```bash
curl -4 ifconfig.me ; echo
```

**Result:** same IP as the router's WAN IP, so there is **no CGNAT**. The public IP is dynamic, so DDNS will be needed for the VPN.

### 3. Move from Wi-Fi to the cable

The cable interface is `enp5s0` (Wi-Fi is `wlp4s0`). Right after plugging in the cable it showed as `DOWN`, because it was not configured yet. Bring it up and check the link:

```bash
ip -brief link
sudo ip link set enp5s0 up
sudo apt install -y ethtool
sudo ethtool enp5s0 | grep -E 'Speed|Link detected'   # 1000Mb/s, Link detected: yes
```

`LOWER_UP` in `ip -brief link` means the cable has a signal.

Back up and edit the network configuration (`sudo nano /etc/network/interfaces`) to add the cable interface with DHCP:

```
allow-hotplug enp5s0
iface enp5s0 inet dhcp
```

```bash
sudo ifup enp5s0
ip -brief address
```

Connecting over SSH to the new address asks to confirm the host key again. It shows the **same key** already known under other addresses, which confirms it is the same server.

### 4. Fixed IP

1. In the router, shrink the DHCP pool so it ends at `.199`. Addresses `.200`–`.254` are now free for static IPs.
2. Check the gateway and that the chosen IP is free:

    ```bash
    ip route | grep default
    ping -c 3 <server-ip>     # must get no reply
    ```

3. Back up `/etc/network/interfaces` and replace the cable block with a static configuration:

    ```
    allow-hotplug enp5s0
    iface enp5s0 inet static
        address <server-ip>/24
        gateway <router-ip>
        dns-nameservers 1.1.1.1 9.9.9.9
    ```

4. Restart **only** the cable interface (`systemctl restart networking` would also drop Wi-Fi):

    ```bash
    sudo ifdown enp5s0 && sudo ifup enp5s0
    ip -brief address
    ```

> **Tip:** make this change over an SSH session on **Wi-Fi**. Changing the cable interface then doesn't drop the session, and Wi-Fi works as a safety net.

> **Lessons learned:**
> - Saving the DHCP settings in the router briefly dropped the network and froze the SSH session (`Enter` + `~.` closes a frozen session). Reconnecting through the cable IP worked.
> - After the change, `enp5s0` had **both** addresses (old DHCP lease + new static IP), because the DHCP client kept running. A **reboot** fixed it: on boot, only the new configuration is read.

### 5. Turn off Wi-Fi and protect the config

- Comment out (`#`) the whole `wlp4s0` block in `/etc/network/interfaces`.
- The Wi-Fi password is stored there in plain text, so only root should read the file:

```bash
sudo chmod 600 /etc/network/interfaces
sudo reboot
```

After the reboot, `ip -brief address` shows `enp5s0` with only the static IPv4 (plus IPv6 addresses, which is normal) and `wlp4s0` as `DOWN`.

On the PC, update `HostName` in `~/.ssh/config` to the new IP, so `ssh homelab` keeps working.

### 6. The firewall still applies

`ufw` rules are not tied to a network interface: the SSH rule allows port 22 from the local subnet, whichever interface the traffic arrives on. `ufw` starts automatically on every boot.

```bash
sudo ufw status verbose
```

### 7. USB-Ethernet adapter

```bash
lsusb                  # ID 0b95:1790 ASIX Electronics Corp. AX88179 Gigabit Ethernet
ip -brief link         # new interface: enx<mac-address>
sudo ethtool enx<mac-address> | grep -A4 'Supported link modes'
```

- Chip: **ASIX AX88179**, a **USB 3.0 Gigabit** adapter (best used on a blue USB 3.0 port).
- `ethtool` showed `Speed: 10Mb/s`, but that is only because **no cable was connected**: with no link, no speed is negotiated. The real maximum is the last entry under "Supported link modes" (`1000baseT/Full`).
- It has no configuration, so it gets no IP and doesn't interfere with `enp5s0`. It will be the second network port for the router lab in Step 11.

## Next step

**Step 3:** Docker, Docker Compose and infrastructure as code.
