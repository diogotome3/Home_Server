# Step 1 — Basic Security

## Goals

- Log in to the server **only with an SSH key** (no passwords).
- **Block all incoming traffic** except SSH from the local network.
- Install **security updates automatically**.

## What was done

### 1. A dedicated SSH key for the server (on the PC)

A separate key just for the server, so it can be revoked without affecting any other key:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/id_ed25519_homelab -C "pc-homelab"
ssh-copy-id -i ~/.ssh/id_ed25519_homelab.pub <user>@<server-ip>
```

- `-t ed25519` — key algorithm (modern and secure; the name is not tied to any specific key).
- `-f` — custom file name, so no existing key is **overwritten**.
- `-C` — a comment/label to identify the key.
- `ssh-copy-id -i` — appends the public key to `~/.ssh/authorized_keys` on the server.

This creates a **private key** (`id_ed25519_homelab`, never leaves the PC) and a **public key** (`id_ed25519_homelab.pub`, goes to the server).

### 2. SSH shortcut on the PC

`~/.ssh/config` (permissions `600`):

```
Host homelab
    HostName <server-ip>
    User <user>
    IdentityFile ~/.ssh/id_ed25519_homelab
    IdentitiesOnly yes
```

- `IdentitiesOnly yes` — use **only** this key for this host. Without it, SSH offers every known key, which can hit the server's attempt limit ("Too many authentication failures").

Now it's just `ssh homelab`. Check what SSH will actually use:

```bash
ssh -G homelab | grep -E '^(hostname|user|identityfile) '
```

### 3. Disable password login (on the server)

`/etc/ssh/sshd_config.d/10-hardening.conf`:

```
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
PubkeyAuthentication yes
```

```bash
sudo sshd -t && sudo systemctl reload ssh
```

- Every `.conf` file in `sshd_config.d/` is loaded automatically; in sshd **the first value read wins**, so the low number (`10-`) gives these rules priority.
- `sshd -t` validates the config before applying it.

Test from a **second terminal**, keeping the first one open:

```bash
ssh homelab                              # works, with the key
ssh -o PubkeyAuthentication=no homelab   # must fail: "Permission denied (publickey)"
```

> **Note:** `sudo` still asks for the **user's password**. That is expected: the installer locked the root account and added the user to the `sudo` group, which grants permission, not password-free access. The password is a second barrier on top of the key.

### 4. Firewall with ufw

```bash
sudo apt install -y ufw
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow from <lan-subnet> to any port 22 proto tcp   # e.g. 192.168.x.0/24
sudo ufw enable
sudo ufw status numbered
```

- All incoming traffic is blocked; SSH is allowed **only from the local network** (IPv4 and IPv6 rules for "anywhere" were removed).
- Outgoing traffic and replies to it (updates, DNS, downloads) keep working.
- The SSH rule is added **before** `ufw enable`, so the current SSH session is not cut off.
- The server gets a **public IPv6 address** from the ISP (no NAT in IPv6), which is one more reason to keep the firewall strict.

> **Note:** Docker bypasses ufw. This becomes relevant in Step 3.

### 5. Automatic security updates

```bash
sudo apt install -y unattended-upgrades apt-listchanges
sudo dpkg-reconfigure -plow unattended-upgrades   # answer "Yes"
sudo unattended-upgrade --dry-run --debug         # check it works
```

### 6. Check what is exposed

```bash
sudo ss -tulpn
```

- `-t` TCP, `-u` UDP, `-l` listening only, `-p` show process, `-n` numeric ports.
- Expected result: only `sshd` on port 22, plus the DHCP client (`dhcpcd`, UDP 68/546), which is normal.

`ss` and `ufw` look at **different layers**:

| Tool | Answers | Layer |
| --- | --- | --- |
| `ss -tulpn` | Which programs are listening, on which ports? | Applications |
| `ufw status` | Which traffic is allowed in? | Kernel packet filter, before the applications |

A port is reachable from another machine only if **both** agree. The firewall rules don't change the `ss` output.

## Next step

**Step 2:** networking — move from Wi-Fi to the Ethernet cable, set a fixed IP, investigate the ISP router and check for CGNAT.
