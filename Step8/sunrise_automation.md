# Step 8 — Automation: sunrise before the alarm

Part of [Step 8](README.md), which covers the Home Assistant installation.

## Goals

- Turn on the desk lamp **2 minutes before the phone's alarm**, whatever time the alarm is set to.
- Play the lamp's own **Sunrise animation** while the brightness rises from 1% to 100%, over a duration I choose in the dashboard.
- Turn the lamp **off at the end**, and leave it off if I turn it off by hand halfway.
- Run only when I am **at home**, even with the phone in airplane mode during the night.
- Keep everything on the **local network**: no cloud and no port open on the router.

## Design

| Piece | Entity | Role |
| --- | --- | --- |
| Govee H6022 lamp | `light.bedroom_light_desk` | Controlled over the LAN (*Govee lights local* integration) |
| Next alarm | `sensor.phone_next_alarm` | Alarm time, sent by the Home Assistant app on the phone |
| Phone at home | `binary_sensor.phone_home` | Ping from the server to `<phone-ip>` |
| Duration | `input_number.sunrise_duration` | Length of the sunrise, in minutes |
| On/off switch | `input_boolean.active_sunrise` | Turns the whole automation on or off |
| Animation | `shell_command.govee_sunrise` | Runs [`govee_scene.py`](../services/homeassistant/govee_scene.py) |
| Script | `script.sunrise` | **How** the light rises and turns off |
| Automation | *Nascer do sol antes do despertador* ("sunrise before the alarm") | **When** it starts |

Example with the alarm at 08:00 and a duration of 20 minutes:

| Time | Lamp |
| --- | --- |
| 07:58 | Turns on at 1%, the animation starts |
| 08:00 | The alarm rings, about 10% |
| 08:08 | About 50% |
| 08:18 | 100%, then turns off |

**Why the script and the automation are separate:** the script can be tested at any time with *Run*, without setting an alarm, and other automations can stop it.

## What was done

### 1. The lamp, without the cloud

Turned on **LAN Control** in the Govee app and added the lamp to Home Assistant with the *Govee lights local* integration. The lamp answers on UDP 4002, so the firewall accepts that port from the home network only:

```bash
sudo ufw allow from <lan-subnet> to any port 4002 proto udp comment 'Govee LAN'
```

### 2. The Sunrise animation

The integration only offers the scenes stored in the lamp's firmware, and Sunrise isn't one of them: it is an animation that the Govee app uploads to the lamp. `govee_scene.py` downloads it once and then sends it over the LAN (UDP 4003).

```bash
sudo mkdir -p /srv/homeassistant/scripts
sudo cp services/homeassistant/govee_scene.py /srv/homeassistant/scripts/
sudo docker exec homeassistant python3 /config/scripts/govee_scene.py fetch H6022 Sunrise   # once, needs internet
sudo docker exec homeassistant python3 /config/scripts/govee_scene.py send <lamp-mac>       # test
```

In `configuration.yaml`, followed by a restart of Home Assistant:

```yaml
shell_command:
  govee_sunrise: python3 /config/scripts/govee_scene.py send "<lamp-mac>"
```

The lamp gets its IP from the router's DHCP and it can change, so the script finds the lamp by its **MAC address**, in the server's ARP table. Home Assistant polls the lamp every 30 seconds, so the entry is always there. To see the MAC: `ip neigh show <lamp-ip>` (6 pairs; the longer number that Home Assistant shows as the serial number is the Govee ID, not the MAC).

Changing the brightness keeps the animation running; changing the colour stops it. That is why the script only ever touches the brightness.

### 3. The alarm time

In the Home Assistant app: Settings → Companion app → Manage sensors → **Next alarm**. The alarms are set in **Google Clock**, and the sensor's *Allow list* contains only `com.google.android.deskclock` (the reason is in [Problems found](#problems-found-and-how-they-were-fixed)).

The time is stored on the server, so the phone doesn't need to be connected all night. It only has to be on the home Wi-Fi for a moment after the alarm is set or changed.

### 4. Knowing if I am at home

The app's Wi-Fi sensor doesn't work for this: when I leave, the app can no longer reach the server, and the last value ("home Wi-Fi") stays there. Instead, the **server looks for the phone**, with the *Ping (ICMP)* integration.

I count as being at home if the phone answers, **or** if it stopped answering less than 12 hours ago. This covers airplane mode during the night, and the lamp stays off if I slept somewhere else.

### 5. The script

```yaml
alias: Sunrise
mode: restart
sequence:
  - variables:
      passos: 30   # steps
      espera: "{{ states('input_number.sunrise_duration') | int * 60 // passos - 2 }}"   # wait per step
  - action: light.turn_on
    target:
      entity_id: light.bedroom_light_desk
    data:
      brightness_pct: 1
  - delay:
      seconds: 1
  - action: shell_command.govee_sunrise
  - delay:
      seconds: 1
  - action: light.turn_on
    target:
      entity_id: light.bedroom_light_desk
    data:
      brightness_pct: 1
  - repeat:
      count: "{{ passos }}"
      sequence:
        - delay:
            seconds: "{{ espera }}"
        - action: homeassistant.update_entity
          data:
            entity_id:
              - light.bedroom_light_desk
        - delay:
            seconds: 2
        - if:
            - condition: state
              entity_id: light.bedroom_light_desk
              state: "off"
          then:
            - stop: Lâmpada desligada à mão   # lamp turned off by hand
        - action: light.turn_on
          target:
            entity_id: light.bedroom_light_desk
          data:
            brightness_pct: "{{ (repeat.index * 100 / passos) | int }}"
  - action: light.turn_off
    target:
      entity_id: light.bedroom_light_desk
```

- **30 steps**, each lasting the duration divided by 30. The `- 2` makes up for the 2-second delay inside each step.
- **`update_entity` before each step:** the integration asks the lamp for its state only every 30 seconds. Without this, turning the lamp off with its button could go unnoticed, and the next step would turn it on again.
- **The second `brightness_pct: 1`** keeps the start dim, in case the animation changes the brightness when it loads.

### 6. The automation

```yaml
alias: Nascer do sol antes do despertador
mode: single
triggers:
  - trigger: template
    value_template: >
      {% set alarme = states('sensor.phone_next_alarm') %}
      {% if alarme in ['unknown', 'unavailable', ''] %}
        false
      {% else %}
        {% set fim = as_datetime(alarme) %}
        {% set inicio = fim - timedelta(minutes=2) %}
        {{ inicio <= now() < fim }}
      {% endif %}
conditions:
  - condition: state
    entity_id: input_boolean.active_sunrise
    state: "on"
  - condition: state
    entity_id: light.bedroom_light_desk
    state: "off"
  - condition: template
    value_template: >
      {{ is_state('binary_sensor.phone_home', 'on')
         or (is_state('binary_sensor.phone_home', 'off')
             and now() - states.binary_sensor.phone_home.last_changed < timedelta(hours=12)) }}
actions:
  - action: script.sunrise
```

- **Trigger:** `now()` makes Home Assistant check the template every minute, and it fires when the 2-minute window before the alarm opens. Changing the alarm moves the window with it.
- **Lamp off:** the sunrise is still running when the alarm rings. Without this condition, pressing *snooze* could restart it at 1%.

## Problems found and how they were fixed

Short tests, with an alarm 5 minutes ahead, always worked. Both problems only showed up with a real alarm, and both came from apps that ship with the Xiaomi phone.

### 1. The lamp turned on one hour early

| | |
| --- | --- |
| **Symptom** | Alarm set for 09:30. The lamp turned on at 08:28 and did not turn on at 09:28 |
| **First guess (wrong)** | Home Assistant still had an old alarm time, because Android had stopped the app in the background |
| **Test** | A new alarm 1 h 05 min ahead appeared in Home Assistant as an alarm in **5 minutes** |
| **Cause** | Xiaomi's Clock registers its "upcoming alarm" notice, 1 hour before, as if it were an alarm. Android reports it as the next alarm, and the sensor just passes it on. Alarms less than 1 hour away have no notice, so the short tests looked fine |
| **Fix** | Set the alarms in **Google Clock** and allow only `com.google.android.deskclock` in the sensor |

Turning off the notice in Xiaomi's Clock was not a safe fix: other users report a second hidden one, 15 minutes before the alarm, that stays even with the option off.

### 2. A cancelled alarm stayed in Home Assistant

| | |
| --- | --- |
| **Symptom** | A new alarm appeared right away, but after turning it off the old time stayed in the sensor, so the lamp would still turn on |
| **Investigation** | In the app's source code (`NextAlarmManager.kt`), no alarm at all sends `unavailable`, but if the next alarm belongs to an app **outside the allow list**, nothing is sent and the old value stays |
| **Cause** | Another app always had an alarm waiting: **Xiaomi's Calendar**, known for registering a hidden one at midnight. It could also hold back a morning alarm set in the evening until after midnight |
| **Fix** | Uninstalled Xiaomi's Calendar |

## Verification

| Test | Result |
| --- | --- |
| Alarm a few minutes ahead | The lamp turns on before the alarm |
| Lamp turned off by hand during the sunrise | Stays off |
| No alarm set | The sensor shows `unavailable` |
| Alarm set for the next morning | The right time appears immediately |
| That alarm turned off | The sensor goes back to `unavailable` |

If the lamp doesn't turn on, **Traces** (at the top of the automation) shows which condition failed. No trace at all means that the trigger never fired, which usually points to the alarm sensor.

## Lessons learned

- **Test with realistic values.** An alarm 5 minutes ahead could never show a problem that starts 1 hour before.
- **"Next alarm" doesn't mean "my alarm".** Android reports the next alarm of any app, including hidden ones.
- **A filter can hide a problem instead of solving it.** The allow list ignored the calendar, but also kept the old value in place.
- **A sensor that stops updating looks the same as one that is right.** Check when it last changed, not only what it says.
- **Ask the server, not the phone, if the phone is at home.** A phone that has left can't report that it left.
- **Read the source code.** It answered in minutes what the interface didn't show.

## Next step

The next automations of [Step 8](README.md#automations): the [living room ambient light](living_room_light_automation.md) and the [NFC tags](nfc_tags_automation.md).
