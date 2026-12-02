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

### 7. Close the physical console session

The server does not need anyone logged in to work: services start at boot on their own. A login left open on the physical console (`tty1`) gives anyone with physical access a shell as the user, with no password.

Check open sessions with `w` (or `uptime` for just the count):

- `tty1`, `tty2`… are logins on the **physical console**.
- `pts/0`, `pts/1`… are **SSH** sessions (the `FROM` column shows the IP).

Close a leftover console session (works from SSH):

```bash
sudo pkill -KILL -t tty1
```

The console goes back to the `login:` prompt. Run `w` again to confirm only the SSH session remains.

**Auto-logout on the console only**, so it doesn't happen again:

```bash
sudo tee /etc/profile.d/tty-timeout.sh > /dev/null <<'EOF'
# Automatic logout after 10 min of inactivity, physical console only
case "$(tty)" in
  /dev/tty[0-9]*) TMOUT=600; readonly TMOUT; export TMOUT ;;
esac
EOF
```

- Files in `/etc/profile.d/` are read at **login**, so this applies from the next console login onwards (not to sessions already open).
- `TMOUT` — bash closes the shell after this many seconds of inactivity at the prompt.
- `readonly` — the user can't turn it off in that session.
- SSH sessions use `/dev/pts/N`, which doesn't match the pattern, so they have no timeout.

> **Note:** the load average shown by `uptime`/`w` (e.g. `0.07, 0.09, 0.05`) is the average number of processes running or waiting for the CPU (or disk) over the last 1, 5 and 15 minutes. Compare it with the number of cores (`nproc`): below it means spare capacity, above it means processes are queuing.

## Next step

**Step 2:** networking — move from Wi-Fi to the Ethernet cable, set a fixed IP, investigate the ISP router and check for CGNAT.
