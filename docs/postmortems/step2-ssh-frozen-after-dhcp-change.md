# Postmortem — SSH session froze after changing the router's DHCP range

| Field | Value |
| --- | --- |
| Date | 2026-12-07 |
| Duration | About 15–20 minutes |
| Severity | Medium (lost remote access to the server, no data loss) |
| Affected | SSH access to the server |
| Phase | Step 2, while moving the server to a fixed IP |
| Status | Resolved |

## Summary

While I was shrinking the router's DHCP range to free addresses for static IPs, my SSH session to the server stopped responding. The server was fine. The address my session was using stopped being valid, and the network configuration was left half-applied with two IPs on the cable interface. I recovered by killing the frozen session, reconnecting to the server's other address, and rebooting to clean up the configuration.

## Impact

- The SSH session froze and accepted no input.
- No services were running yet, so nothing else was affected.
- No data lost.

## Timeline

| Time | Event |
| --- | --- |
| T+0 | Changed the DHCP range on the router (NOS portal) while connected to the server over SSH |
| T+1 min | The SSH terminal stopped responding |
| T+3 min | Closed the frozen session with the SSH escape sequence `~.` |
| T+5 min | Found the server's current address with `ip -brief address` and reconnected through it |
| T+10 min | `sudo ifdown enp5s0` failed with "Address not found"; the interface had both the old DHCP IP and the new static IP |
| T+15 min | Rebooted the server; it came back with only the static IP |
| T+17 min | SSH to `<server-ip>` working, configuration confirmed |

## Root cause

- I changed the addressing of the network **over the same connection** that depended on it. When the DHCP range changed, the address my session used was no longer valid, and the TCP connection silently stopped (no error, it just hangs until a timeout).
- Bringing the interface down and up while the old DHCP lease and the new static address were both active left `ifupdown` out of sync with the real state of the interface. It tried to remove an address it didn't recognise ("Address not found").

## Detection

The terminal stopped responding. Nothing told me why. A frozen SSH session looks the same as a crashed server, so I had to check from another path before assuming the worst.

## Resolution

```bash
# in the frozen terminal: Enter, then ~ then .   (closes the SSH client)
~.

# from the server's console or the other address
ip -brief address        # showed two IPv4 addresses on enp5s0
sudo reboot              # cleanest way to apply /etc/network/interfaces from scratch

# after the reboot
ip -brief address        # only <server-ip>
ssh homelab
```

## What went well

- The server itself never stopped. The problem was only the connection.
- Knowing the `~.` escape sequence avoided closing the whole terminal.
- I had a backup of `/etc/network/interfaces` before editing it.
- Keyboard and screen access to the server was available as a fallback.

## What went wrong

- I made a network change over a connection that depended on that change.
- I didn't have a written plan with the order of the steps and how to roll back.
- `ifdown`/`ifup` on a half-applied configuration made things more confusing instead of fixing them.

## Action items

| Action | Type | Status |
| --- | --- | --- |
| Make network changes from the console, or from a connection that doesn't depend on the change | Prevent | Done |
| Order: configure the static IP on the server first, then change the router | Prevent | Done |
| Write a short change plan (steps, validation, rollback) before network changes | Prevent | To do |
| After changing `/etc/network/interfaces`, prefer a reboot (with console access) over `ifdown`/`ifup` on an active interface | Prevent | Done |
| Document `~.` and the recovery steps in the Step 2 README | Document | Done |

## Lessons learned

- **Never cut the branch you are sitting on:** a network change over SSH can lock you out. Always have a second path (console, another IP, a VPN).
- **A frozen SSH session isn't a dead server.** Close it with `~.` and check from another path.
- **Two IPs on one interface** after changing from DHCP to static is a classic sign of a half-applied configuration. A reboot gives a clean state.
