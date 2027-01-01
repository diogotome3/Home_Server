#!/bin/bash
# Weekly homelab audit: sends a Discord alert if something is not as expected.
WEBHOOK="$(cat /root/.discord-webhook)"
USER_NAME="$(getent passwd 1000 | cut -d: -f1)"   # your user (UID 1000)
EXPECTED_CONTAINERS="adguardhome uptime-kuma zabbix-db zabbix-server zabbix-web homeassistant"                  # add new services here
problems=()

# 1. User in the docker group
id -nG "$USER_NAME" | grep -qw docker && problems+=("$USER_NAME is in the docker group")

# 2. Firewall active
ufw status | grep -q "Status: active" || problems+=("ufw is disabled")

# 3. Containers with ports published on all interfaces
bad=$(docker ps --format '{{.Names}}: {{.Ports}}' | grep -E '0\.0\.0\.0:|\[::\]:|:::')
[ -n "$bad" ] && problems+=("Docker ports on all interfaces: $bad")

# 4. Expected containers running
for c in $EXPECTED_CONTAINERS; do
  [ "$(docker inspect -f '{{.State.Running}}' "$c" 2>/dev/null)" = "true" ] || problems+=("container $c is not running")
done

# 5. Reboot pending
[ -f /var/run/reboot-required ] && problems+=("reboot pending")

# 6. Packages to update
apt-get update -qq
n=$(apt list --upgradable 2>/dev/null | grep -c upgradable)
[ "$n" -gt 0 ] && problems+=("$n packages to update")

# 7. SSH password login
sshd -T | grep -qi '^passwordauthentication yes' && problems+=("SSH accepts passwords")

# Report
if [ ${#problems[@]} -gt 0 ]; then
  msg="homelab: weekly audit found ${#problems[@]} problem(s):\n"
  for p in "${problems[@]}"; do msg+="- $p\n"; done
else
  msg="homelab: weekly audit OK"
fi
curl -s -H "Content-Type: application/json" -d "{\"content\":\"$msg\"}" "$WEBHOOK" > /dev/null
