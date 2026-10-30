# Permanent home address: tinylight.local

Date: 2026-10-30. Status: approved 2026-10-31 and built. Changes while building: the key also goes into a
cookie (iOS shortcuts open the manifest start_url without ?k=); the port is not saved (80 when free at start).

## Goal

Anyone who installs tinyLight on a laptop (later an ESP32) gets a permanent phone link on the home
Wi-Fi, with no Tailscale, no account, no cloud and no agent. The link appears by itself at first start
and never changes, even when the router gives the computer a new IP.

## What the user sees

1. Start the server (`tinylight serve` or the menu app).
2. The menu app shows one QR: `http://tinylight.local/app?k=<key>`.
3. Scan it on the phone, Add to Home Screen. Done, for good.

If Tailscale is set up, the same QR card shows a second line "Away from home: copy link" with the
`https://<machine>.<tailnet>.ts.net/app` address. One QR, not two.

## Design

### 1. Name

- First start: the server wants `tinylight.local`. If another device already answers that name
  (mDNS probe), it takes `tinylight-<4 hex of its own key>.local`, for example `tinylight-3f2a.local`.
- The chosen name is saved in `config.json` (`"local_name"`). Later starts reuse it, so the link stays.
- The user can rename it in config (`"local_name": "bedroom"` gives `bedroom.local`).

### 2. Announcing the name (no new dependency)

- macOS: built-in `dns-sd -P <name> _http._tcp local <port> <name>.local <ip> path=/app`.
  Measured 2026-10-30: the name resolves on this Mac at once and on another Mac on the LAN.
- Linux: `avahi-publish -a <name>.local <ip>` plus `avahi-publish -s` for the service.
- Else: `python-zeroconf` if installed; otherwise skip the name and fall back to the IP link.
- The server watches its IP every 30 s. On a change it restarts the announcer with the new IP.
  The name stays the same, so the phone link keeps working.
- The `_http._tcp` service also lets other apps find the server without a name (browse).

### 3. Port

- Wanted: port 80, so the link has no port number. macOS lets a normal user bind port 80
  (measured on this Mac: OK as uid 501).
- If port 80 is busy (Jarvis: tinyTV holds it) the server stays on 8787 and the link becomes
  `http://tinylight.local:8787/app`. The port is saved with the name, so the link is still permanent.
- One process serves both ports when it can (80 for the link, 8787 for agents and old links).

### 4. Access key instead of the current token flow

- The bridge already has a token for non-localhost clients. The QR carries it as `?k=` (short).
- The page stores the key in localStorage on first open and drops it from the address bar.
  A home-screen shortcut opened later still works, because the key is in storage.
- Anyone on the Wi-Fi without the key gets a small "Scan the QR from the light's app" page, not 401 JSON.
- "New key" in the menu app makes old links stop working (for a lost phone).

### 5. Plain http limits and the fixes

| Feature | On http://tinylight.local | What we do |
| --- | --- | --- |
| Controls, alarms, sound playback | works | nothing |
| Screen Wake Lock (night mode) | blocked (needs HTTPS) | silent looping muted video keeps the iPhone screen on |
| Microphone (calibration by sound) | blocked | button says "Calibrate needs the away-link (HTTPS)" |
| HDR glow at ringing | works (video) | nothing |

### 6. Where it lives in code

- `tinylight/localname.py` (new, about 120 lines): pick and save the name, start and restart the
  announcer, IP watch. One public function `start(port) -> url`.
- `server.py`: call `localname.start`, bind port 80 when free, extend `/links` with `"local"`,
  friendly no-key page, `k=` accepted like `token=`.
- `web/app.html`: keep key from `?k=` in storage; Wake Lock fallback video; mic hint.
- Menu app `PhoneQR.swift`: QR = `local`; Tailscale as a copy line.
- Live Jarvis bridge gets the same through a patch script, on port 8787 (80 is tinyTV's).

### 7. ESP32 (separate sub-project, not in this build)

Same contract: `ESPmDNS` announces `tinylight.local` + `_http._tcp`, port 80, same `/app` page and API
subset, key in NVS. First start opens a Wi-Fi access point "tinyLight-setup" with a captive page to pick
the home Wi-Fi. It gets its own spec when we start it.

## Testing

1. Unit: name choice (free -> `tinylight`, taken -> `tinylight-xxxx`), saved and reused; port fallback 80 -> 8787.
2. Two Macs: start on one, resolve `tinylight.local` from the other (`dscacheutil`), open `/app`.
3. IP change: switch Wi-Fi off/on, check the name points to the new IP within 30 s.
4. Phone: scan QR, add to Home Screen, reopen without `?k=`, still works; night mode screen stays on.
5. Collision: two servers on one LAN get two different names, both stable after restart.

## Out of scope

Public internet access, HTTPS on the LAN (option B), our own DNS service (option C), ESP32 firmware.

## Open points to verify while building

- Android Chrome: `.local` names resolve on recent Android versions; not checked yet. If not, the QR card
  also prints the current IP link as a fallback.
- Windows clients need Bonjour or Windows 10+ mDNS; Windows 10+ resolves `.local` natively.
