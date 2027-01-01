# Step 8 — Automation: NFC tags on the desk and the bedside table

Part of [Step 8](README.md), which covers the Home Assistant installation.

## Goals

- **Desk tag:** one touch with the phone turns on the monitor and the lamp; touching it again switches between two kinds of light.
- **Bedside tag:** one touch turns everything off before going to sleep.
- Leave the [sunrise](sunrise_automation.md) ready for the next morning.

## Design

| Piece | Entity | Role |
| --- | --- | --- |
| NFC tags (NTAG215) | Tag ID | Stick-on tags read by the phone |
| Monitor plug (Shelly Plug M Gen3) | `switch.bedroom_tomada_monitor` | Powers the monitor |
| Living room plug (Shelly Plug M Gen3) | `switch.living_room_tomada_sala` | Powers the [living room ambient light](living_room_light_automation.md) |
| Govee H6022 lamp | `light.bedroom_light_desk` | Desk lamp |
| Lamp animation | `shell_command.govee_scene` | Plays a scene by name with [`govee_scene.py`](../services/homeassistant/govee_scene.py) |

What each touch of the **desk tag** does:

| Touch | Monitor | Lamp |
| --- | --- | --- |
| 1st | Turns on | *Ocean* animation at 40%, for working on the PC |
| 2nd | Stays on | White, 5000 K at 100%, for writing |
| 3rd and after | Stays on | Alternates between the two |

**How it works:** the tag only stores an identifier. The phone reads it, the Home Assistant app tells the server which tag it was, and the server runs the automation. The phone has to be unlocked and able to reach the server (home Wi-Fi or VPN).

**Why one tag and not two for the desk:** there is no need to remember which is which, and the lamp itself tells the automation which light is on.

## What was done

### 1. Writing the tags

In the Home Assistant app: Settings → Tags → Add tag, give it a name, choose to write it and hold the tag against the back of the phone. The ID of each tag appears in the same list.

### 2. Playing any scene on the lamp

The Home Assistant integration offers only a few built-in effects for this lamp, and *Ocean* isn't one of them. `govee_scene.py` already played *Sunrise*, so I extended it to **keep several scenes and play them by name**:

```bash
sudo docker exec homeassistant python3 /config/scripts/govee_scene.py fetch H6022 Ocean    # once, needs internet
sudo docker exec homeassistant python3 /config/scripts/govee_scene.py list                 # 1 Sunrise, 2 Ocean
```

In `configuration.yaml`, followed by a restart of Home Assistant:

```yaml
shell_command:
  govee_sunrise: python3 /config/scripts/govee_scene.py send "<lamp-mac>"
  govee_scene: python3 /config/scripts/govee_scene.py send "<lamp-mac>" "{{ scene }}"
```

### 3. Desk tag

```yaml
alias: Etiqueta da secretária   # desk tag
mode: single
triggers:
  - trigger: tag
    tag_id: <desk-tag-id>
actions:
  - action: script.turn_off
    target:
      entity_id: script.sunrise
  - if:
      - condition: state
        entity_id: switch.bedroom_tomada_monitor
        state: "on"
      - condition: numeric_state
        entity_id: light.bedroom_light_desk
        attribute: brightness
        below: 200
    then:
      # white light, for writing
      - action: light.turn_on
        target:
          entity_id: light.bedroom_light_desk
        data:
          brightness_pct: 100
          color_temp_kelvin: 5000
    else:
      # monitor and Ocean
      - action: switch.turn_on
        target:
          entity_id: switch.bedroom_tomada_monitor
      - action: light.turn_on
        target:
          entity_id: light.bedroom_light_desk
        data:
          brightness_pct: 40
      - delay:
          seconds: 1
      - action: shell_command.govee_scene
        data:
          scene: Ocean
      - delay:
          seconds: 1
      - action: light.turn_on
        target:
          entity_id: light.bedroom_light_desk
        data:
          brightness_pct: 40
```

- **The brightness says which light is on.** Home Assistant uses a scale of 0 to 255, so `below: 200` means under about 80%. The dim light has to stay below that.
- **The sunrise is stopped first.** If it were still running, it would turn the lamp off when it finished.
- **The brightness is set again after the scene**, in case the animation changes it when it starts.

### 4. Bedside tag

```yaml
alias: Etiqueta da mesa de cabeceira   # bedside tag
mode: single
triggers:
  - trigger: tag
    tag_id: <bedside-tag-id>
actions:
  - action: script.turn_off
    target:
      entity_id: script.sunrise
  - action: switch.turn_off
    target:
      entity_id:
        - switch.bedroom_tomada_monitor
        - switch.living_room_tomada_sala
  - action: light.turn_off
    target:
      entity_id: light.bedroom_light_desk
```

It doesn't touch `input_boolean.active_sunrise`, so the next sunrise stays scheduled. It also leaves the lamp off, which the sunrise needs in order to start.

The living room light isn't blocked either: its automation reacts when the TV **changes** to on, so it turns on again the next time the TV is turned on after dark.

## Problem found and how it was fixed

| | |
| --- | --- |
| **Symptom** | The tag only alternated between bright and dim white, without the animation |
| **Test** | Ran `govee_scene.py send` by hand on the server, which showed the error that the automation was hiding: `Name has no usable address` |
| **Cause** | The address in `configuration.yaml` had **8 pairs**. It was the lamp's Govee ID, which Home Assistant shows as the serial number. A MAC address has 6 |
| **Fix** | Took the real MAC from `ip neigh show <lamp-ip>` and corrected both commands |

The same wrong address was a risk for the sunrise: the light would have risen without its animation.

## Security

An NFC tag like these is **an identifier, not a key**: it can be read and copied by anyone who gets close to it. That is fine for a lamp or a monitor, but not for opening a door or turning off an alarm.

## Verification

| Test | Result |
| --- | --- |
| Desk tag, repeated touches | Monitor on, lamp alternates between *Ocean* and white |
| Bedside tag | Monitor, lamp and living room light off |

## Lessons learned

- **Run the command by hand.** The automation failed without a visible error; the terminal showed it at once.
- **Count the pairs.** A MAC address always has 6. Not every number with colons is one.
- **Use the state that already exists.** The brightness of the lamp was enough to know the mode, without an extra helper.
- **Automations affect each other.** The desk tag has to stop the sunrise, and the bedside tag must not cancel the next one.

## Next step

Back to [Step 8](README.md).
