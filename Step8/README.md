# Step 8 — Home Assistant and automations

## Goals

- Control the lamp, the smart plugs and the NFC tags **from my own server**, without depending on any cloud.
- Keep Home Assistant reachable **only at home and through the VPN**.
- Build automations that react to what happens: an alarm, the TV turning on, a phone touching a tag.
- Document each automation in its own file.

## Design

| Item | Value |
| --- | --- |
| Software | Home Assistant Container, `<server-ip>:8123` ([README](../services/homeassistant/README.md)) |
| Network mode | `host` |
| Access | LAN and VPN only, controlled by `ufw` |
| Phone | Home Assistant app, connected by the local address |
| Lamp | Govee H6022, over its LAN API |
| Plugs | 2 × Shelly Plug M Gen3, over the LAN |

**Why `network_mode: host`:** Home Assistant finds devices by multicast and mDNS, and the lamp sends its answers to a fixed port on the server. Neither gets through Docker's NAT. There is a second effect: with no ports published by Docker, **`ufw` controls the access again** (in the other services, Docker bypasses it).

**What never goes on a smart plug:** the server and the lamp. Without power, the lamp can't receive commands and the sunrise wouldn't work.

## What was done

### 1. Run Home Assistant with Docker

Configuration in `services/homeassistant/` (see [its README](../services/homeassistant/README.md)). The version is a **fixed tag**, never `latest`, so an update only happens when I decide.

```bash
cd ~/homelab/services/homeassistant
docker compose up -d
curl -I http://localhost:8123     # any HTTP answer means it is up, even 405
```

There is no `.env`: with `network_mode: host` there is no `ports:` section and no IP to fill in.

### 2. Firewall

```bash
sudo ufw allow from <lan-subnet> to any port 8123 proto tcp comment 'Home Assistant LAN'
sudo ufw allow from 10.8.0.0/24 to any port 8123 proto tcp comment 'Home Assistant VPN'
sudo ufw allow from 172.16.0.0/12 to any port 8123 proto tcp comment 'Home Assistant from containers'
sudo ufw allow from <lan-subnet> to any port 4002 proto udp comment 'Govee LAN'
```

- **8123/tcp:** the web interface. The `172.16.0.0/12` rule lets Uptime Kuma, which runs in a container, monitor it.
- **4002/udp:** the lamp answers to this port.
- **mDNS (5353/udp)** needs no rule: `ufw` already accepts it by default, and the first Shelly plug was discovered without one.
- **Nothing was opened on the router.**

### 3. Phone app

Connected the Home Assistant app to `http://<server-ip>:8123` and set it to **block HTTP outside the home network**, so the login is never sent unencrypted on another Wi-Fi.

- The app recognises home by the Wi-Fi name, so **both** networks (2.4 and 5 GHz) are in the list. This also needs the phone's location turned on.
- Android stores the static IP and DNS **per network**, so they had to be set on both.

### 4. Smart plugs

Two Shelly Plug M Gen3, each configured in its own web page before being added to Home Assistant:

- Firmware updated, and a **password** on the web page (saved in the password manager first).
- **Cloud, Bluetooth and the plug's own access point turned off.** Home Assistant talks to them directly over the LAN.
- After a power cut, they go back to the last state.
- A **fixed IP outside the router's DHCP range**, set last.

The first plug gave "failed to connect": Home Assistant had discovered it before I changed its IP and was still trying the old one. Adding it by hand with the new IP solved it.

### 5. Monitoring and audit

- **Uptime Kuma:** HTTP monitor for `http://<server-ip>:8123`, in the Services group, with Discord alerts.
- **Weekly audit:** added `homeassistant` to the expected containers in `audit.sh`.
- **Memory**, with everything running: Home Assistant uses about 520 MB of its 800 MB limit, 1.4 GB are still available on the server, and no swap is used.

### 6. Backups

Home Assistant's automatic backups: daily, 7 copies, encrypted. The **encryption key is in the password manager**, because it would be lost together with the server. The backups are on the same disk as the data, so there is also a copy on the PC until Step 9.

## Automations

| Automation | Trigger | What it does |
| --- | --- | --- |
| [Sunrise before the alarm](sunrise_automation.md) | 2 minutes before the phone's alarm | The desk lamp rises slowly and turns off at the end |
| [Living room ambient light](living_room_light_automation.md) | The TV is on and it is dark | Turns the light on, and off again after the TV |
| [Desk tag](nfc_tags_automation.md#3-desk-tag) | NFC tag | Monitor on; alternates between two lights |
| [Bedside tag](nfc_tags_automation.md#4-bedside-tag) | NFC tag | Everything off |

## Packet capture: what the server tells the lamp

```bash
sudo tcpdump -ni enp5s0 -A 'udp port 4003'
```

Turning the lamp off and on in Home Assistant (packet headers removed):

```
20:27:09.092 <server-ip>.4002 > <lamp-ip>.4003  {"msg":{"cmd":"turn","data":{"value":0}}}
20:27:09.124 <server-ip>.4002 > <lamp-ip>.4003  {"msg":{"cmd":"devStatus","data":{}}}
20:27:16.546 <server-ip>.4002 > <lamp-ip>.4003  {"msg":{"cmd":"turn","data":{"value":1}}}
20:27:39.124 <server-ip>.4002 > <lamp-ip>.4003  {"msg":{"cmd":"devStatus","data":{}}}
```

- `turn` with `0` or `1` turns the lamp off and on.
- `devStatus`, every 30 seconds, is Home Assistant asking for the state of the lamp.

**Conclusion:** the lamp's local API has **no password and no encryption**. Any device on the home network can read these messages and control the lamp with a single UDP packet. It works well and doesn't depend on the cloud, but the only protection is the network itself. That is why IoT devices belong in their own VLAN, with firewall rules that let only Home Assistant reach them.

## Lessons learned

- **Host networking brings `ufw` back.** Docker only bypasses the firewall for the ports it publishes itself.
- **The log doesn't always say it's ready.** At the default log level there is no "initialized" message; `curl` gives a clear answer.
- **Local doesn't mean secure.** No cloud is better for privacy, but the protocols can still be wide open inside the network.
- **Discovery remembers the old address.** Set the fixed IP before adding a device.
- **A backup needs its key somewhere else.** An encrypted backup whose key died with the server is useless.
- **Two Wi-Fi names are two networks for the phone.** Static IP, DNS and the home network setting must be repeated on each.

The lessons of each automation are in its own file.

## Next step

**Step 9:** file sharing (Samba) and backups (restic).
