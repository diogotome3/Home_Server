# Step 8 — Automation: living room ambient light with the TV

Part of [Step 8](README.md), which covers the Home Assistant installation.

## Goals

- Turn on an ambient light in the living room when the **TV is on and it is dark**.
- Turn it off by itself after the TV is turned off.
- Know whether the TV is on **without a cloud account** and without installing anything on it.

## Design

| Piece | Entity | Role |
| --- | --- | --- |
| Shelly Plug M Gen3 | `switch.living_room_tomada_sala` | Powers the ambient light |
| Hisense TV (VIDAA) | `binary_sensor.tv_sala` | On if the TV answers on TCP port `36669` |
| Sun | `sun.sun` | Built into Home Assistant; tells if it is dark |

What happens after the TV is turned off:

| Time | What happens |
| --- | --- |
| 0 min | TV turned off with the remote |
| About 5 min | The TV leaves the network and the port stops answering |
| Up to 30 s later | The sensor changes to `off` |
| 1 min later | The light turns off |

**Why the plug is called "sala" (living room) and not after the light:** whatever is connected to it can change without touching the automations.

## What was done

### 1. Fixed IP for the TV

Set by hand in the TV's network settings, outside the router's DHCP range: `<tv-ip>`, gateway and DNS `<router-ip>`. The TV keeps using the router's DNS, so nothing changes for its apps.

### 2. Finding a way to see the TV

The plan was to ping it, as I do with the phone, but the TV ignores pings. A port scan showed what it does answer to:

```bash
nmap -Pn -p 6466,6467,7000,8008,8009,36669 <tv-ip>
```

```
6466/tcp  filtered unknown
6467/tcp  filtered unknown
7000/tcp  open     afs3-fileserver
8008/tcp  filtered http
8009/tcp  filtered ajp13
36669/tcp open     unknown
```

Port `36669` is the remote control service of VIDAA, Hisense's system. I don't use the service itself: I only check whether the port accepts a connection.

### 3. Making it leave the network when it's off

In the TV's settings, turned off everything that keeps the network alive in standby:

- **Fast Start**
- **Espera ativa** (active standby)
- **Activação por LAN** (Wake on LAN)
- **Configure a internet sem fios**, which is *Wake on Wi-Fi* badly translated. The description on the screen gives it away: it talks about turning on the TV over a wireless connection.

Then watched the port with the TV turned off:

```bash
while true; do date +%T; nc -z -w 2 <tv-ip> 36669 && echo ON || echo OFF; sleep 10; done
```

It changed to `OFF` after about 5 minutes.

### 4. The sensor

In `configuration.yaml`, followed by a restart of Home Assistant:

```yaml
command_line:
  - binary_sensor:
      name: TV sala
      unique_id: tv_sala
      command: "nc -z -w 2 <tv-ip> 36669 && echo ON || echo OFF"
      scan_interval: 30
```

### 5. Turning the light on

```yaml
alias: Acender luz da sala com a TV   # turn on the living room light with the TV
mode: single
triggers:
  - trigger: state
    entity_id: binary_sensor.tv_sala
    to: "on"
  - trigger: state
    entity_id: sun.sun
    to: below_horizon
conditions:
  - condition: state
    entity_id: binary_sensor.tv_sala
    state: "on"
  - condition: state
    entity_id: sun.sun
    state: below_horizon
actions:
  - action: switch.turn_on
    target:
      entity_id: switch.living_room_tomada_sala
```

There are **two triggers** because either thing can happen last: the TV is turned on after dark, or the sun sets while the TV is already on. The two conditions make sure that both are true.

### 6. Turning the light off

```yaml
alias: Apagar luz da sala sem a TV   # turn off the living room light without the TV
mode: single
triggers:
  - trigger: state
    entity_id: binary_sensor.tv_sala
    to: "off"
    for: "00:01:00"
  - trigger: state
    entity_id: sun.sun
    to: above_horizon
actions:
  - action: switch.turn_off
    target:
      entity_id: switch.living_room_tomada_sala
```

The one-minute wait means that a single failed check doesn't turn the light off while I'm watching TV.

## Problems found and how they were fixed

### 1. The TV didn't answer to ping

| | |
| --- | --- |
| **Symptom** | No reply to `ping`, even with the TV on |
| **Two possible causes** | Wrong IP, or a TV that ignores pings |
| **Test** | `nmap -Pn` (which doesn't depend on ping) found the host up, with two open ports |
| **Fix** | Check a TCP port instead of using ping |

### 2. The TV looked on even when it was off

| | |
| --- | --- |
| **Symptom** | Port `36669` kept answering after the TV was turned off |
| **Cause** | In standby, the TV stays on the network for a while, so that a phone can wake it up |
| **Fix** | Turned off the standby options above and waited longer: the port closes after about 5 minutes |
| **Not proven** | I did both things at once, so I don't know how much each one counted |

## Verification

| Test | Result |
| --- | --- |
| TV turned off | The light turns off a few minutes later |
| TV turned on after dark | The light turns on |

**Known limit:** if the TV is turned off and on again within about 5 minutes, the sensor doesn't notice, and the light stays as it was.

## Lessons learned

- **No reply to ping doesn't mean that nothing is there.** Many devices drop ICMP and still have open ports.
- **"Off" is rarely off.** A device in standby can look exactly like one that is on.
- **Change one thing at a time.** I fixed it, but can't say which change did it.
- **Read the description, not only the name.** A bad translation was hiding the right option.
- **Design for the delay.** The TV takes 5 minutes to disappear, so the automation waits only one more.

## Next step

The [NFC tags](nfc_tags_automation.md). The bedside tag also turns off this light.
