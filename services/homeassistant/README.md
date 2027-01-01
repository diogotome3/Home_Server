# Home Assistant

Home automation without the cloud: controls the lamp and the smart plugs over the LAN and runs the automations.

Set up in [Step 8](../../Step8/README.md).

## Quick reference

| Item | Value |
| --- | --- |
| Image | `ghcr.io/home-assistant/home-assistant:2026.12.4` (fixed tag, not `latest`) |
| Web interface | `http://<server-ip>:8123` |
| Network | `network_mode: host` (needed for multicast, mDNS and the lamp's answers) |
| Data | `/srv/homeassistant` (`/config` inside the container) |
| Main configuration | `/srv/homeassistant/configuration.yaml` (not in Git) |
| Scripts | `/srv/homeassistant/scripts` |
| Environment | No `.env`: there are no published ports |
| Memory limit | 800m |
| Restart policy | `unless-stopped` |

Home Assistant listens on all interfaces, so **`ufw` is what protects it**. With host networking, Docker doesn't bypass the firewall.

## Firewall

| Port | From | Why |
| --- | --- | --- |
| `8123/tcp` | LAN, VPN (`10.8.0.0/24`) | Web interface and phone app |
| `8123/tcp` | `172.16.0.0/12` | Uptime Kuma (container) |
| `4002/udp` | LAN | Answers from the Govee lamp |

## Integrations

| Integration | Device | Notes |
| --- | --- | --- |
| Govee lights local | H6022 lamp | *LAN Control* must be on in the Govee app |
| Ping (ICMP) | Phone | `binary_sensor.phone_home`; tells if I am at home |
| Mobile App | Phone | `sensor.phone_next_alarm`; only Google Clock in the allow list |
| Shelly | 2 × Plug M Gen3 | Added by IP, with user `admin` and password |
| Command line | Hisense TV | `binary_sensor.tv_sala`; on if TCP port `36669` answers |

## Files in this folder

| File | What it does |
| --- | --- |
| `compose.yml` | The container |
| `govee_scene.py` | Plays scenes of the Govee app (such as Sunrise or Ocean) on the lamp over the LAN |

## Added to `configuration.yaml`

```yaml
shell_command:
  govee_sunrise: python3 /config/scripts/govee_scene.py send "<lamp-mac>"
  govee_scene: python3 /config/scripts/govee_scene.py send "<lamp-mac>" "{{ scene }}"

command_line:
  - binary_sensor:
      name: TV sala
      unique_id: tv_sala
      command: "nc -z -w 2 <tv-ip> 36669 && echo ON || echo OFF"
      scan_interval: 30
```

## Automations

They live in Home Assistant, not in Git. Each one is explained in Step 8, with its YAML:

- [Sunrise before the alarm](../../Step8/sunrise_automation.md)
- [Living room ambient light with the TV](../../Step8/living_room_light_automation.md)
- [NFC tags on the desk and the bedside table](../../Step8/nfc_tags_automation.md)

## Common tasks

Start, stop and logs (from this folder):

```bash
docker compose up -d
docker compose down
docker compose logs -f --tail 50
```

Update: read the release notes, change the tag in `compose.yml`, then:

```bash
docker compose pull && docker compose up -d
docker image prune -f
```

Check `configuration.yaml` before restarting:

```bash
docker exec homeassistant python3 -m homeassistant --script check_config -c /config
docker restart homeassistant
```

Install or update the lamp script:

```bash
sudo mkdir -p /srv/homeassistant/scripts
sudo cp govee_scene.py /srv/homeassistant/scripts/
docker exec homeassistant python3 /config/scripts/govee_scene.py fetch H6022 Sunrise    # once per scene, needs internet
docker exec homeassistant python3 /config/scripts/govee_scene.py list                   # saved scenes
docker exec homeassistant python3 /config/scripts/govee_scene.py send <lamp-mac> Ocean  # test
```

## Troubleshooting

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `curl -I` returns `405` | Home Assistant is running, it just doesn't accept that type of request | None needed |
| The phone app doesn't open on one of the Wi-Fi networks | That network isn't in the app's home list, so HTTP is blocked | Add both Wi-Fi names; turn on the phone's location |
| Lamp not found | *LAN Control* off, or UDP 4002 blocked | Check the Govee app and `ufw status`; `sudo tcpdump -ni enp5s0 udp port 4002` |
| The lamp turns on without the animation | The script doesn't find the lamp, or the address isn't a MAC (6 pairs) | Run the `send` command above and read the error; `ip neigh show <lamp-ip>` gives the MAC |
| `tv_sala` is always `on` | The TV stays on the network in standby | Turn off Fast Start and the Wake on LAN / Wi-Fi options; wait 5 minutes |
| The alarm sensor shows the wrong time | Another app registers its own alarms | See [Problems found](../../Step8/sunrise_automation.md#problems-found-and-how-they-were-fixed) |
| "Failed to connect" when adding a discovered Shelly plug | It was discovered before its IP was changed | Add it by hand with the new IP, port 80 |
| `Unknown entity` in an automation | The ID in the YAML doesn't exist | Copy it from Developer tools → States |

## Backup

**Automatic backups** are on (Settings → System → Backups): daily, 7 copies, encrypted, in `/srv/homeassistant/backups`. The encryption key is in the password manager: without it, the backups can't be restored. They are on the same disk, so I also keep a copy on the PC until Step 9 sends them off the server.

Back up `/srv/homeassistant` (part of the Step 9 backup script). It contains accounts and access tokens (`.storage`), so it never goes into Git.
