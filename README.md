# tinyLight

[Little helpers](https://github.com/edwin0912-00/little-helpers) · Light and wake-up routines

One Mac holds the Bluetooth connection to a Nanlite lamp. Set the light from Apple Home, a phone, the Mac menu bar or an MCP client. The bridge also runs sunrise alarms and a daily brightness and color temperature curve.

[Connect a light](#quick-start-macos) · [Write a driver](docs/connect-any-light.md) · [Nanlite protocol notes](docs/nanlite-mesh.md)

## From the desk to the bedside

<table>
<tr><td width="38%"><img src="docs/phone.png" alt="Phone controls, saved scenes and separate alarm times for weekdays and weekends"></td>
<td valign="top">

**Reading after dark**<br>
Keep the light low and warm. Save the settings as a scene so you can recall them from your phone.

<img src="docs/temperature.gif" alt="Brightness and white temperature rising together, then returning to the reading setting">

**Working at a desk**<br>
Raise the brightness and move the white temperature toward daylight. The schedule can follow sunset.

**Waking up**<br>
Use a 07:15 weekday alarm, then let the weekend start at 09:00. Choose the sound for each alarm separately.

</td></tr></table>

*Phone interface captured with sample settings. The animation shows control values, not a luminance measurement.*

## Try it without a lamp

With Python 3.10 or later, run these from the checkout.

```sh
PYTHONPATH=. python3 tests/test_core.py
python3 tests/test_homekit_listener.py
```

The [bridge test](tests/test_core.py) starts a temporary server with a dummy driver, sets brightness to 40% at 3000 K, then switches to hue and saturation. It checks that a phone without a key gets a pairing prompt. The [listener test](tests/test_homekit_listener.py) checks that HomeKit can listen across interfaces when the Mac changes address. Neither check needs a paired accessory.

## What you get

| Piece | What it does |
|---|---|
| **Bridge** (`tinylight.server`) | Owns the Bluetooth link, keeps it warm (commands in ~0.1-0.2 s), HTTP API, push events (`/events`) |
| **Drivers** (`tinylight/drivers`) | One file per light family behind one interface. `nanlite_mesh` (works), `dummy` (no hardware), `template` |
| **Scenes** | Named light settings, from any client |
| **Daily curve** | 24 h brightness + warmth curve with After Effects style easing; points can follow sunset/sunrise |
| **Sunrise alarm** | 5 modes (30/60/15 min dawn, light-only, backup), morning only, same sound on every Mac in sync, auto-stop |
| **Menu bar app** (`app/`) | Brightness, white/color, scenes, curve editor, alarm editor, sound sync calibration |
| **Phone page** (`/app`) | Big Stop/Snooze when the alarm rings, light controls; add it to the iPhone Home Screen |
| **MCP connector** (`tinylight.mcp`) | 16 tools for any agent (Claude, Codex, …), stdio or HTTP (`POST /mcp`), rules built in |
| **Apple Home** (`tinylight.homekit`) | "Room light" lightbulb + "Light schedule" and "Alarm" switches; Siri and Shortcuts |
| **Helper** (`tinylight`) | `scan`, `connect`, `probe`, `new-driver`, `try`, `install`, `doctor` |

## Quick start (macOS)

```bash
git clone https://github.com/edwin0912-00/tinyLight && cd tinyLight
python3 -m venv .venv && .venv/bin/pip install -e '.[homekit]'
.venv/bin/tinylight connect     # run in Terminal.app: it needs Bluetooth permission
.venv/bin/tinylight install     # bridge + Apple Home at login
```

Then:

- Agents: `claude mcp add -s user room-light -- $PWD/.venv/bin/python -m tinylight.mcp`
  (from another machine: `--transport http http://<bridge>.local:8787/mcp --header "Authorization: Bearer <token>"`).
- Phone: scan the QR in the menu bar app (`http://tinylight.local/app?k=<key>`) and *Add to Home Screen*.
  The bridge announces `tinylight.local` over mDNS (dns-sd on macOS, avahi on Linux), so the link survives a new IP;
  a second bridge on the same Wi-Fi takes `tinylight-xxxx.local`. Port 80 when free, else 8787. The key is in
  `~/.tinylight/token`; the page keeps it in a cookie. Calibration needs HTTPS (Tailscale link).
- Apple Home: *Add Accessory → More options → Room light*, code in `~/.tinylight/homekit/PAIRING.txt`.
- Menu bar app: `app/build.sh`, then copy `app/build/tinyLight.app` to `~/Applications`.
  On another Mac put `{"url": "http://<bridge>.local:8787", "token": "<token>"}` into
  `~/Library/Application Support/tinyLight/config.json`.

## Connect a new light

`tinylight connect` scans, fingerprints each device against the drivers and pairs a known one.
For an unknown light it saves the GATT table and points to the next steps:
[docs/connect-any-light.md](docs/connect-any-light.md). The Nanlite story, with every dead end, is in
[docs/nanlite-mesh.md](docs/nanlite-mesh.md).

## Field notes

- macOS gives Bluetooth only to Terminal.app or a LaunchAgent with permission; over SSH bleak fails.
- A light that holds a connection stops advertising, so scans do not see it while the bridge runs.
- HTTP keep-alive on the bridge cut clock-sync error from about ±70 ms to about ±8 ms over Wi-Fi.
- `AVAudioEngine` hung for >6 s on a Mac whose default output was a virtual device; the app plays with
  `AVAudioPlayer` pinned to the built-in speakers instead.
- Ad-hoc signed apps lose microphone/Bluetooth permission on every rebuild; sign with a stable local identity
  (`SIGN_ID=... app/build.sh`).

## Safety

The bridge listens on your LAN. Requests from other hosts need the token; `/raw` (protocol probes) is
localhost only. Keys, token and state live in `$TINYLIGHT_HOME` and are git-ignored.

## License

MIT. Nanlite driver code derives from nicholasmullikin/nanlite (MIT); credits for protocol notes, the
TEA key and the CC0 sounds are in [THIRD_PARTY.md](THIRD_PARTY.md). Not affiliated with Nanlite.

**Project maintainer** · [Edwin Novak](https://github.com/edwin0912-00) · [MIT](LICENSE). Existing contributor and third-party notices remain in effect.
