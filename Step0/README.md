# Step 0 — Installing Debian

## Goals

- Replace Windows with a **headless Debian** (lightweight, terminal only).
- **Access the server over SSH** from the PC.
- Confirm the **disk is healthy**.
- Keep the server **running with the lid closed**.

## What was done

### 1. Prepare the installation USB drive (on the Linux PC)

Download the Debian netinst image and the checksum list:

```bash
wget -r -np -nd -A 'debian-*-amd64-netinst.iso' https://cdimage.debian.org/debian-cd/current/amd64/iso-cd/
wget https://cdimage.debian.org/debian-cd/current/amd64/iso-cd/SHA512SUMS
```

Check that the image is not corrupted (must print `OK`):

```bash
sha512sum -c --ignore-missing SHA512SUMS
```

Write the image to the USB drive. `sdX` is the drive's name, shown by `lsblk` (in my case, `sda`):

```bash
sudo umount /dev/sdX* 2>/dev/null
sudo dd if=debian-*-amd64-netinst.iso of=/dev/sdX bs=4M status=progress conv=fsync
sync
lsblk
```

> **Lesson learned:** `sdX` must be replaced with the real device name. Typed literally, `dd` creates a regular file in `/dev` instead of writing to the drive.

### 2. Configure the BIOS

- Enter the BIOS: hold **F2** while powering on.
- **SVM Mode** (virtualization): not shown in this BIOS. Check later in Debian with `lscpu | grep -i virtual`.
- **Fast Boot:** `Disabled`, so the BIOS detects the USB drive.
- **Secure Boot Control:** `Disabled`, because this 2012 BIOS rejected the Debian installer's signature ("Secure Boot Violation").

### 3. Install Debian

| Step | Choice |
| --- | --- |
| Boot | USB drive plugged in; boot from it via **Save & Exit** |
| Locale | `en_US.UTF-8` |
| Network | Wireless (no cable yet), **WPA/WPA2 PSK**, IP via DHCP |
| Hostname / domain | `HomeLab` / domain left empty |
| Root password | Left empty, so the user gets `sudo` |
| Partitioning | Guided — use entire disk and set up LVM, **All files in one partition** |
| Mirror | `deb.debian.org`, no proxy |
| Software selection | Only **SSH server** and **standard system utilities** (no desktop) |
| GRUB | Installed on the main disk (`/dev/sda`) |
| End | Remove the USB drive when asked and reboot |

### 4. Find the server's IP

```bash
ip -brief address
```

The server's IP is on the Wi-Fi interface line (its name starts with `wl`). Over Wi-Fi with DHCP, the IP can change after a reboot (it happened right after the first one), so it must be checked after each boot. A fixed IP will be set up in Step 2, with the cable.

### 5. Check the disk's health

The laptop is old, so I checked the HDD with `smartmontools`:

```bash
sudo smartctl -H /dev/sda
sudo smartctl -A /dev/sda | grep -Ei 'reallocated|pending|uncorrectable|power_on'
```

**Result:** `PASSED`, with 0 reallocated, pending or uncorrectable sectors, and about 4,082 power-on hours.

Full surface test (about 1–2 hours):

```bash
sudo smartctl -t long /dev/sda       # start the test
sudo smartctl -l selftest /dev/sda   # see the result
```

The `smartd` service is enabled and monitors the disk in the background. Discord alerts will be set up later, in the monitoring step.

### 6. Don't suspend when the lid closes

```bash
sudo mkdir -p /etc/systemd/logind.conf.d
printf '[Login]\nHandleLidSwitch=ignore\nHandleLidSwitchExternalPower=ignore\nHandleLidSwitchDocked=ignore\n' | sudo tee /etc/systemd/logind.conf.d/lid.conf
sudo systemctl restart systemd-logind
```

With the lid closed, the screen turns off but the server keeps running.

### 7. SSH access

```bash
ssh <user>@<server-ip>
```

Let the user read system logs without `sudo` (takes effect after logging out and back in):

```bash
sudo usermod -aG systemd-journal,adm $USER
```

Connection tests:

```bash
hostname              # should show HomeLab
uptime                # uptime and CPU load
ip -brief address     # IP and Wi-Fi interface
free -h               # used and free RAM
df -h /               # disk space
systemctl status ssh  # should be "active (running)"
journalctl -u ssh -n 20   # latest SSH logins
```

### 8. Shut down safely

The laptop has no battery, so unplugging the charger is a power cut. Before moving it:

```bash
sudo poweroff
```

Unplug the charger only after the screen and lights are off.

## Next step

**Step 1:** basic security (SSH key login, disable password login, `ufw` firewall and automatic updates).
