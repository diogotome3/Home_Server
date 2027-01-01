# HomeServer

A home lab built on an old laptop to gain hands-on experience in **networking**, **Linux system administration**, **cybersecurity** and **development**. Everything is documented step by step in this repository.

## Project goals

- Run a headless Linux server, managed only over SSH.
- Host real network services at home: DNS, VPN, file sharing, monitoring and backups.
- Apply security best practices (hardening, firewall, logging, intrusion detection).
- Use Docker and infrastructure as code, so the server can be rebuilt at any time.
- Automate the home locally (no cloud) with Home Assistant.
- Host and deploy my own projects.

## Hardware

| Component | Details |
| --- | --- |
| Machine | ASUS F550DP (X550DP family), 2014 |
| CPU | AMD A6-5350M, 2 cores, AMD-V |
| RAM | 4 GB DDR3 (about 3.2 GB usable) |
| Disk | 500 GB HGST HDD, 5400 rpm (SMART: `PASSED`) |
| Network | Gigabit Ethernet + USB 3.0 Gigabit adapter (ASIX AX88179) + Atheros Wi-Fi |
| Battery | Removed |
| OS | Debian 13 (trixie), headless |
| Hostname | `HomeLab` |

## Network

![Homelab network overview](docs/diagrams/homelab-network.svg)

- ISP router (NOS), private local network.
- The server sits next to the router; accessed over SSH from a Linux PC.
- Connected by Ethernet with a fixed IP; Wi-Fi disabled.
- Remote access only through a WireGuard VPN (one UDP port forwarded on the router, DuckDNS for the dynamic public IP).

## Principles

- **The server is disposable:** configuration lives in Git and data lives in `/srv`, with backups. Reinstalling is routine, not a disaster.
- **Nothing exposed to the internet** except the VPN.
- **Secrets never go into Git** (passwords, keys, tokens and webhooks stay in ignored `.env` files or in root-only files on the server, with a copy in an encrypted password manager).
- **Document every step:** what was done, why, and what went wrong.

## Steps

| Step | Topic | Status |
| --- | --- | --- |
| [Step 0](Step0/README.md) | Install Debian, SSH, disk health | Done |
| [Step 1](Step1/README.md) | Basic security: SSH keys, `ufw`, automatic updates | Done |
| [Step 2](Step2/README.md) | Networking: move to Ethernet, fixed IP, ISP router, CGNAT | Done |
| [Step 3](Step3/README.md) | Docker and infrastructure as code | Done |
| [Step 4](Step4/README.md) | AdGuard Home (DNS and ad blocking) | Done |
| [Step 5](Step5/README.md) | WireGuard VPN, DuckDNS, split and full tunnel | Done |
| [Step 6](Step6/README.md) | Monitoring: Uptime Kuma, Zabbix, SMART, Discord alerts, weekly audit | Done |
| [Step 7](Step7/README.md) | Password manager (Bitwarden) with 2FA | Done |
| [Step 8](Step8/README.md) | Home Assistant and automations (lamp, smart plugs, NFC tags) | In progress |
| Step 9 | File sharing (Samba) and backups (restic) | To do |
| Step 10 | Caddy (internal HTTPS), Gitea and deploying an app | To do |
| Step 11 | Vaultwarden (self-hosted password manager) | To do |
| Step 12 | Advanced security and router lab | To do |

## Planned upgrades

- **2.5" SATA SSD:** a much faster system and services.
- **RAM:** 8 GB (official) or 16 GB (2 × 8 GB DDR3L, to be tested), to move to Proxmox with virtual machines.
- **Optical bay caddy:** the current HDD becomes a data and backup disk.
- **Later:** UPS, managed switch with VLANs, mini PC running OPNsense, Active Directory lab.

## Repository structure

```
HomeServer/
├── README.md        ← this file
├── Step0/           ← Debian installation
│   └── README.md
├── Step1/           ← basic security
│   └── README.md
├── Step2/           ← networking
│   └── README.md
├── Step3/           ← Docker and repository workflow
│   └── README.md
├── Step4/           ← AdGuard Home
│   └── README.md
├── Step5/           ← WireGuard VPN
│   └── README.md
├── Step6/           ← monitoring and alerts
│   └── README.md
├── Step7/           ← password manager
│   └── README.md
├── Step8/           ← Home Assistant
│   ├── README.md    ← installation and list of automations
│   └── sunrise.md   ← one file per automation
├── docs/
│   ├── diagrams/    ← network diagrams (draw.io and SVG)
│   └── postmortems/ ← incident write-ups (TEMPLATE.md + one file per incident)
├── services/        ← service configuration
│   ├── adguard/     ← compose.yml, .env.example, README.md
│   ├── homeassistant/ ← compose.yml, govee_scene.py, README.md
│   ├── uptime-kuma/ ← compose.yml, .env.example, README.md
│   └── zabbix/      ← compose.yml, .env.example, README.md
├── scripts/
│   └── audit.sh     ← weekly security audit (Discord report)
└── ...
```
