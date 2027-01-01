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

## Files in this folder

| File | What it does |
| --- | --- |
| `compose.yml` | The container |
| `govee_scene.py` | Plays a scene of the Govee app (such as Sunrise) on the lamp over the LAN |

`govee_scene.py` is called from `configuration.yaml`:

```yaml
shell_command:
  govee_sunrise: python3 /config/scripts/govee_scene.py send "<lamp-mac>"
```

## Automations

They live in Home Assistant, not in Git. Each one is explained in Step 8, with its YAML:

- [Sunrise before the alarm](../../Step8/sunrise.md)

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
docker exec homeassistant python3 /config/scripts/govee_scene.py fetch H6022 Sunrise    # once, needs internet
docker exec homeassistant python3 /config/scripts/govee_scene.py send <lamp-mac>        # test
```

## Troubleshooting

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `curl -I` returns `405` | Home Assistant is running, it just doesn't accept that type of request | None needed |
| The phone app doesn't open on one of the Wi-Fi networks | That network isn't in the app's home list, so HTTP is blocked | Add both Wi-Fi names; turn on the phone's location |
| Lamp not found | *LAN Control* off, or UDP 4002 blocked | Check the Govee app and `ufw status`; `sudo tcpdump -ni enp5s0 udp port 4002` |
| The lamp turns on without the animation | The script doesn't find the lamp | Run the `send` command above and read the error |
| The alarm sensor shows the wrong time | Another app registers its own alarms | See [Problems found](../../Step8/sunrise.md#problems-found-and-how-they-were-fixed) |
| "Failed to connect" when adding a discovered Shelly plug | It was discovered before its IP was changed | Add it by hand with the new IP, port 80 |
| `Unknown entity` in an automation | The ID in the YAML doesn't exist | Copy it from Developer tools → States |

## Backup

Back up `/srv/homeassistant` (part of the Step 9 backup script). It contains accounts and access tokens (`.storage`), so it never goes into Git.
