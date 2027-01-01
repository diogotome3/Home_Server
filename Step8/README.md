# Step 8 — Home Assistant and automations

> **In progress.** Home Assistant is running and the first automation is done. The others are added one by one.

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

## Automations

| Automation | Trigger | Status |
| --- | --- | --- |
| [Sunrise before the alarm](sunrise.md) | 2 minutes before the phone's alarm | Done |
| Living room plug with the TV | The TV turns on at night | To do |
| Desk tag | NFC tag: monitor and desk lamp on | To do |
| Bedside tag | NFC tag: everything off | To do |

## Lessons learned

- **Host networking brings `ufw` back.** Docker only bypasses the firewall for the ports it publishes itself.
- **The log doesn't always say it's ready.** At the default log level there is no "initialized" message; `curl` gives a clear answer.
- **Two Wi-Fi names are two networks for the phone.** Static IP, DNS and the home network setting must be repeated on each.

The lessons of each automation are in its own file.

## Next step

Finish the automations above, add Home Assistant to Uptime Kuma and to the weekly audit, and turn on its automatic backups.
