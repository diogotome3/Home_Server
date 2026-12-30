# Step 3 — Docker and Infrastructure as Code

## Goals

- Install **Docker** and **Docker Compose** from the official repository.
- Keep Docker **from filling the disk** with logs.
- Keep the **same Git repository** on the PC and on the server, so every service's configuration lives in Git.
- Understand how Docker **interacts with the firewall**.

## What was done

### 1. Install Docker (official repository)

```bash
sudo apt install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/debian/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/debian $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null
sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo docker run --rm hello-world
sudo docker compose version
```

### 2. Docker with `sudo` (no `docker` group)

Adding the user to the `docker` group would let it run Docker without `sudo`, but anyone in that group can become **root without a password** (for example, by mounting the whole disk into a container). That would cancel the `sudo` password barrier from Step 1, so the user was **not** added to the group.

To avoid typing `sudo` every time, an alias was added to `~/.bashrc` on the server:

```bash
# docker
alias docker='sudo docker'
```

```bash
source ~/.bashrc
type docker    # docker is aliased to 'sudo docker'
```

- `sudo` still asks for the password (cached for about 15 minutes).
- Aliases only work in an interactive terminal. In **scripts and cron jobs**, write `sudo docker` in full (root's crontab doesn't need `sudo`).

### 3. Limit Docker logs

So container logs never fill the disk (each container keeps at most 3 files of 10 MB):

```bash
sudo tee /etc/docker/daemon.json > /dev/null <<'EOF'
{
  "log-driver": "json-file",
  "log-opts": { "max-size": "10m", "max-file": "3" }
}
EOF
sudo systemctl restart docker
```

### 4. Docker and the firewall

Docker writes its own firewall rules, so a published port is reachable even if `ufw` blocks it. The server also has a **public IPv6 address**, so a port published as `"53:53"` would listen on IPv6 too and could be reachable from the internet.

Rules for every service from now on:

- Publish only what really needs direct access, and **always on the LAN IPv4 address**: `"${SERVER_IP}:53:53/udp"`, never `"53:53/udp"`.
- Services behind the reverse proxy (Step 10) won't publish ports at all.
- Always check with `sudo ss -tulpn`: container ports must not show `0.0.0.0` or `[::]`.

Right now, `ss -tulpn` shows only `sshd` on port 22. The Docker daemon doesn't open network ports: it uses a local socket (`/var/run/docker.sock`).

### 5. Same repository on the PC and the server

One repository holds both the documentation (`StepN/README.md`, written on the PC) and the service configuration (`services/`, edited on the server).

A dedicated key on the server, added to the GitHub repository as a **Deploy key** with write access (repository **Settings** → **Deploy keys**). Unlike a key on the account, a deploy key only gives access to **this** repository.

```bash
ssh-keygen -t ed25519 -f ~/.ssh/id_ed25519_github -C "homelab-deploy"
cat ~/.ssh/id_ed25519_github.pub
```

Tell SSH to use that key for GitHub, then clone:

```bash
printf 'Host github.com\n    IdentityFile ~/.ssh/id_ed25519_github\n    IdentitiesOnly yes\n' >> ~/.ssh/config
chmod 600 ~/.ssh/config
ssh -T git@github.com     # should answer with the repository name

git clone git@github.com:<github-user>/Home_Server.git ~/homelab
cd ~/homelab
git config user.name "<name>"
git config user.email "<id>+<github-user>@users.noreply.github.com"
```

- The GitHub **noreply** email keeps the personal email out of the commit history, while commits still show on the GitHub profile.
- `git config` without `--global` only applies to this repository (stored in `.git/config`). With `--global` it would apply to every repository on the machine.

`.gitignore`, so secrets never reach Git:

```
# Secrets (in any folder)
.env
.env.*
!.env.example
```

Check it:

```bash
git check-ignore -v services/adguard/.env           # .gitignore:6:.env  -> ignored
git check-ignore -v services/adguard/.env.example   # .gitignore:8:!.env.example  -> NOT ignored
```

With `-v`, `check-ignore` prints the **last matching rule**, even when it is an exception: a rule starting with `!` means the file is **not** ignored. Without `-v`, the exit code tells it directly (`0` = ignored, `1` = not ignored):

```bash
git check-ignore services/adguard/.env.example; echo $?   # 1
```

### 6. Folder structure and workflow

```
~/homelab/                  ← the repository, cloned on the server
├── README.md
├── .gitignore
├── Step0/ … StepN/         ← documentation (written on the PC)
└── services/               ← service configuration (edited on the server)
    └── <service>/
        ├── compose.yml
        ├── .env.example    ← in Git, no real values
        └── .env            ← not in Git (SERVER_IP, passwords)
/srv/<service>/             ← persistent data (volumes), backed up later
```

Workflow for every new service:

1. `cd ~/homelab && git pull` (always pull first, on the PC and on the server).
2. Create `services/<service>/compose.yml`.
3. Create `.env` (`SERVER_IP=<server-ip>`) and `.env.example` (`SERVER_IP=`). Docker Compose reads `.env` automatically, and `compose.yml` uses `${SERVER_IP}`, so neither IPs nor passwords end up on GitHub.
4. `docker compose up -d`, then `docker compose logs -f`.
5. Check the ports with `sudo ss -tulpn`.
6. `git add services/<service> && git commit -m "Add <service>" && git push`.

## Next step

**Step 4:** AdGuard Home (network-wide DNS and ad blocking).
