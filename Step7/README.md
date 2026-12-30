# Step 7 — Password manager (Bitwarden)

## Goals

- Keep every password, token and key of the homelab (and my personal accounts) in **one encrypted vault**, available on the PC and on the phone.
- Protect the vault with a strong master password and **2FA**.
- Have a **recovery plan** for a lost phone, a broken PC or a forgotten password.
- Replace the weak and exposed secrets (default passwords, the Discord webhook).
- Keep an **offline, encrypted copy** of the vault.

## Design

| Item | Value |
| --- | --- |
| Password manager | Bitwarden, free plan |
| Region | EU (`vault.bitwarden.eu`) |
| Key derivation | Argon2id |
| 2FA | TOTP in Aegis, recovery code on paper |
| Clients | Browser extension (Firefox and Chrome), Android app with autofill |
| Offline copy | Monthly encrypted export (`.json (Encrypted)`, password protected) on the PC and a USB |

**Why in the cloud and not on the server:** the vault holds what I need to rebuild the server (router, GitHub, DuckDNS, keys). If it lived on the server, a dead disk would take the passwords *and* the way to recover them. Self-hosting comes later (Vaultwarden), once backups are tested and there is HTTPS.

**How zero-knowledge works:** the master password never leaves my devices. The client derives a key from it with Argon2id and encrypts and decrypts the vault locally. Bitwarden's servers only store encrypted data, so nobody can recover a forgotten master password, not even Bitwarden.

## What was done

### 1. Aegis for 2FA

Installed **Aegis Authenticator** on the phone, protected with its own password and biometric unlock, with **automatic encrypted backups** to a folder on the phone.

### 2. Master password

A passphrase of **6 random words**, generated (not chosen by me), used nowhere else and with no hint. Each word from the EFF list is worth about 13 bits, so 6 words give about 77 bits: out of reach of brute force, especially with Argon2id slowing down every guess.

### 3. Account in the EU region

Created the account at `vault.bitwarden.eu`. An account can't change region, and every client must be set to **bitwarden.eu** at login: with the wrong region, the login fails as if the password were wrong.

### 4. Hardening the account

- **KDF:** confirmed **Argon2id** in Settings → Security → Keys. Changing the KDF logs out every session, so I did it before installing the clients.
- **2FA:** Settings → Security → Two-step login → Authenticator app, QR code scanned in Aegis, and the **recovery code written on paper** right away.

### 5. Clients

- **Browser extension** in Firefox and Chrome, logged in on bitwarden.eu, with a vault timeout and *Lock* as the timeout action. Unlock with a PIN during the day; the master password is still required after a browser restart.
- **Android app** with Android's autofill service set to Bitwarden, inline suggestions, biometric unlock and, in Chrome, *Autofill using another service*.
- **Imported** the passwords saved in Google (CSV export → Tools → Import data), deleted the CSV, then deleted the passwords from Google and Firefox and turned off their password managers. Only one copy of each password remains.

### 6. Organising the vault

Folders **Homelab**, **Rede** (network), **Pessoal** (personal) and **Recuperação** (recovery), with consistent names (`homelab · <service>`).

| What | Item type |
| --- | --- |
| Debian user (`sudo`), AdGuard Home, Uptime Kuma, Zabbix | Login |
| ISP account (router management, login by SMS code) | Login with several URIs |
| Home Wi-Fi | Login |
| DuckDNS token, Zabbix DB password, Zabbix PSK, WireGuard server keys, Discord webhook | Secure note |
| 2FA recovery codes (GitHub, Discord, email) | Recovery folder |

The homelab services all live on `<server-ip>` and differ only by port, so their URIs use **Host** match detection (it includes the port). Otherwise Bitwarden would suggest all of them on every service.

Secrets were copied from the server with `sudo cat <file>`, pasted into the vault, and the terminal cleared with `clear`. A secret is never typed inside a command (`echo token > file`), because it would stay in the bash history.

### 7. Rotating secrets

- **Discord webhook:** I deleted it and created a new one, then updated the three places that use it: `/root/.discord-webhook`, Uptime Kuma and the Zabbix media. Tested with `audit.sh`.
- **Weak passwords:** new generated passwords for Zabbix, Uptime Kuma and AdGuard Home, saved in the vault **before** changing them in each service.

How each one was changed:

| Service | How |
| --- | --- |
| Zabbix | User settings → Profile → Change password |
| Uptime Kuma | Settings → Security, or `docker exec -it uptime-kuma npm run reset-password` |
| AdGuard Home | No button: bcrypt hash generated with `htpasswd -nB` (temporary `httpd:alpine` container) and pasted into `AdGuardHome.yaml` **with the container stopped** (AdGuard rewrites the file on shutdown) |
| Debian user | `passwd`, tested in a second window with `sudo -k && sudo true` before closing the session |

### 8. Emergency sheet and recovery plan

The vault and Aegis protect each other (the 2FA code is in Aegis, Aegis' password can be in the vault), so a paper sheet kept at home breaks the circle: account email and region, master password, 2FA recovery code, Aegis password and the export password. The master password and the vault's own recovery code are **never** stored inside the vault.

| If this happens | Recovery |
| --- | --- |
| Phone lost or broken | Master password + recovery code on the PC, restore Aegis from its backup, set up 2FA again |
| PC broken | Phone app; on a new PC, install the extension and log in with the master password + Aegis |
| Master password forgotten | No recovery possible: the emergency sheet |
| Bitwarden down | The apps keep an encrypted local copy and keep working read-only |
| Account compromised | Change the master password, review logged-in devices, rotate the important passwords |

### 9. Encrypted export

Tools → Export vault → **`.json (Encrypted)`** → **Password protected**, saved on the PC and a USB stick. The *Password protected* type can be imported into any Bitwarden or Vaultwarden account (the *Account restricted* type only into the same account), which is what the future migration needs. The file starts with `"encrypted": true` and `"passwordProtected": true`. The plain `.json` and `.csv` exports are never used: they contain every password in plain text.

## Packet capture: what Bitwarden actually receives

In the web vault, **F12 → Network**, reload, open the `sync` request and look at the response: item names, usernames, passwords and URIs all appear as encrypted strings like `2.Ab1C...|xYz...|...` (AES-256 with an HMAC). Only the browser decrypts them, with the key derived from the master password.

**Conclusion:** an attacker who steals Bitwarden's database gets encrypted blobs. To read them they would need my master password, and guessing it offline is slowed down by Argon2id on every attempt. 2FA doesn't protect a stolen copy of the vault (it only protects the login), so the strength of the master password is what really matters. The realistic risks are on my side: phishing for the master password, malware on a device that has the vault unlocked, or losing the emergency sheet.

## Lessons learned

- **The region matters.** An account on bitwarden.eu doesn't exist on bitwarden.com; logging in on the wrong server looks exactly like a wrong password.
- **Change the KDF before setting up the clients.** It logs out every session.
- **Save the new password before changing it.** If something fails halfway, the new password is already safe.
- **Services on the same IP need Host matching** in the URI, or autofill suggests every login everywhere.
- **Some services have no "change password" button.** AdGuard needs a bcrypt hash in its config file, and the container must be stopped first, or it overwrites the change on shutdown.
- **A browser that "logs in by itself" isn't a password test.** It reuses a session cookie; private windows show what really happens.
- **"Export" doesn't mean "backup".** Only the encrypted, password-protected export is safe to keep and usable for a migration.
- **2FA protects the login, not the data.** Against a stolen vault, only the master password counts.

## Next step

**Step 8:** Home Assistant and automations (Govee lamp, Shelly plugs, NFC tags).
