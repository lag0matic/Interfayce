# Interfayce

<p align="center">
  <img src="assets/branding/interfayce-icon-1024.png" width="160" alt="Interfayce logo">
</p>

Interfayce is a lightweight Windows wrist interface for SteamVR and VRChat. It brings desktop windows, media controls, speech tools, SlimeVR status, playspace controls, and an optional conversational assistant into one compact overlay designed to remain readable and responsive in a headset.

The project is personal-use-first. It is developed and tested around a Valve Index with Knuckles controllers, VRChat, SlimeVR, and the maintainer's own Windows setup. It is provided as-is and is not intended to be a universal VR dashboard or a supported commercial product.

## Speech server recovery

The Windows speech server now has its own private [Interfayce Remote STT recovery repository](https://github.com/lag0matic/Interfayce-Remote-STT), with pinned dependencies, the working Whisper Turbo configuration, and restore/verification helpers. See [RECOVERY.md](RECOVERY.md) for the server recovery checkpoint. The existing `remote-stt/` folder is retained for historical releases; future server maintenance belongs in the separate repository.

## Development disclosure

Interfayce is developed with substantial AI assistance. Lag0Matic supplies the original concept, requirements, visual direction, product decisions, and live VR testing. OpenAI Codex/ChatGPT has contributed substantial implementation, refactoring, debugging, research, and documentation. This repository does not represent the project as solely hand-written by the maintainer.

## Features

### Wrist interface

- Compact Holo Glass interface that fades when the wrist is turned away.
- Music, Comms, ASK, Desk, Space, Rig, and Settings panels.
- Configurable left- or right-wrist placement.
- Persistent battery-runtime, service-health and local-clock strip with hover explanations.
- System-tray controls for Settings, restart, and clean shutdown.

### Interactive desktop surfaces

- Capture a physical display or a filtered list of visible applications.
- Move a surface with one grip and resize it by stretching with two grips.
- Left-click, drag, and scroll captured applications from VR.
- Spawn an independent, ambidextrous QWERTY keyboard with key glow, haptic feedback, copy, paste, and microphone dictation. Click a text field, tap the mic, speak after the cue, then tap again to insert the finished transcript. Dictation never presses Enter; switching fields, typing another key, or closing/hiding the desktop cancels it. Capture stops automatically after 30 seconds.
- Lock, close, return to source selection, or bring a lost surface back into view.
- Configure three application favorites; unused slots are filled by a bounded, deduplicated recent-app history.
- Desk surfaces hide when leaving the Desk panel and return when it is selected again.
- Scroll the wrist window list with the thumbstick while pointing at its rows.
- Mixed-DPI input mapping supports applications on monitors with different scaling.
- Closing an overlay surface does **not** close its underlying application.

### Music players

- Play/pause, previous, next, current-track status, and local media-session control.
- Optional Spotify OAuth with PKCE for search, volume, and natural-language requests.
- Optional OpenAI-compatible LLM control with playback context, conversational follow-ups, Spotify search-result selection, and relative volume changes.
- Optional spoken responses through an OpenAI-compatible Kokoro TTS server.
- Current-track announcements through the VRChat OSC chatbox. Announcements wait behind Interfayce chat messages for their 30-second lifetime, then display for seven seconds; your next message takes priority. Only the latest queued track is announced.
- Optional Spotify, Chrome, or YouTube Music broadcast to VRChat through VB-CABLE, with an independent gain control.

Basic transport and track status use the Windows media session and do not require Spotify OAuth. Search, direct playback requests, and Spotify volume control do.

### Speech and communication

- Push-to-listen speech transcription into the VRChat OSC chatbox.
- Push-to-talk records until release, with a 30-second maximum. The ready cue plays after the microphone opens.
- Clear-chat control and four configurable canned OSC shortcuts.
- Bundled local Parakeet speech recognition for an immediately available local engine and fallback.
- Optional remote Faster-Whisper service, recommended for the best overall speed, efficiency, and recognition of difficult artist and song names.

### ASK assistant

- Conversational, spoken questions and TTS answers from the wrist.
- Defaults to Codex using your ChatGPT sign-in and resumes its dedicated conversation. Choose the Codex model in desktop Settings > ASK.
- The alternate API backend provides tools for calculations, time, and weather.
- Optional Brave Search research for the alternate API backend.
- Concise citations and visible status feedback when web research is used.

### SlimeVR and playspace tools

- Tracker battery levels, mount readiness, reset/mount controls, and a compact body scanner view.
- Estimated remaining tracker runtime after enough battery history has been observed.
- Deduplicated spoken low- and critical-battery warnings.
- Cetra Open Wireless left/right/case percentages on MUSIC and RIG, read directly
  from the USB receiver at startup and every three minutes. Green means charging;
  yellow/red mean low/critical. Missing readings show `--`. Gear Link need not
  stay open. The readout appears after the receiver supplies a valid reading.
  Case information is whatever the receiver reports, which may be its last known
  case state; Bluetooth-only connections and other Cetra models are not supported.
- Session-only playspace movement with a configurable travel limit.
- Restores the startup playspace baseline rather than rewriting SteamVR's room calibration.

## Requirements

### Core

- Windows 10 or 11, x64.
- SteamVR/OpenVR.
- A Valve Index and Knuckles controllers for the supplied bindings.
- VRChat with OSC enabled for chatbox transcription, shortcuts, and track announcements.

### Optional integrations

| Integration | Used for |
| --- | --- |
| SlimeVR Server | Tracker batteries, mount readiness, and rig controls |
| Spotify desktop app | Music status and local transport |
| Spotify developer application | Search, direct playback, and volume through OAuth |
| Pear Desktop / YouTube Music | Optional YouTube Music playback, with API Server enabled |
| VB-CABLE | Broadcasting selected app audio into VRChat |
| Kokoro or compatible TTS server | Spoken assistant responses and warnings |
| OpenAI-compatible LLM provider | Conversational music control and the alternate ASK backend |
| Brave Search API | Web research in the alternate ASK backend |
| Interfayce Remote STT | Optional Faster-Whisper transcription on another PC |

Other controllers, operating systems, tracker systems, and OpenXR-only runtimes are not currently supported targets.

## Installing Interfayce

Interfayce does not currently publish a general public release. If you received a trusted `Interfayce-Setup-*.exe` from the maintainer:

1. Start SteamVR.
2. Run the installer. It installs per-user to `%LOCALAPPDATA%\Programs\Interfayce` and does not require elevation.
3. Launch Interfayce from the Start menu.
4. Turn the inside of the configured wrist toward the headset to reveal the panel.
5. Open the gear panel and select the desktop-settings icon to configure integrations and devices.

Upgrades preserve settings. Uninstalling also leaves personal state under `%LOCALAPPDATA%\Interfayce` so a normal reinstall does not erase the configuration.

### First-run checklist

1. Enable OSC in VRChat if Comms or music announcements will be used.
2. Open desktop Settings and select the microphone, TTS output, wrist hand, and preferred haptic strength.
3. Start SlimeVR Server before Interfayce if rig information is wanted.
4. Start Spotify before testing Music.
5. Open Diagnostics in Settings and resolve any required service marked offline.
6. Spawn one Desk surface and the keyboard, then verify clicking, typing, moving, and resizing.

## Configuration

The desktop Settings window opens only when requested from the wrist or system tray. It contains:

- audio input and TTS output devices;
- local or remote STT settings and the Comms silence timeout;
- Kokoro endpoint, model, voice, speed, and volume;
- Spotify OAuth connection;
- LLM endpoint, model, and feature toggle;
- Brave Search credentials;
- VB-CABLE broadcast gain;
- desktop favorites and Comms shortcuts;
- wrist placement, playspace limit, and haptic strength;
- diagnostics and version information.

Non-secret settings are stored in:

```text
%LOCALAPPDATA%\Interfayce\settings.json
```

Credentials and OAuth tokens are stored separately using Windows DPAPI under the current Windows account. API keys, tokens, personal endpoints, and LAN addresses are not built into the application or installer.

Music suggestions are retained for five minutes in memory, separately for Spotify
and YouTube Music. The assistant offers numbered choices in their spoken order;
follow-ups such as “the second one,” “the original,” or “the one by Feint” select
from those exact search results. A fresh search replaces pending choices, and a
playback attempt consumes them even if its response is uncertain. Expired choices
require a new request. The last five exchanges are also retained for five minutes
per player; this context is cleared when the service exits.

### YouTube Music (Pear Desktop)

Install [Pear Desktop](https://github.com/pear-devs/pear-desktop), sign in to
YouTube Music, and enable its API Server plugin on port 26538. Keep authentication
on; using hostname `127.0.0.1` confines API access to this PC. In Interfayce
Settings → Integrations, connect YouTube Music, approve the request in Pear,
select **YouTube Music (Pear)**, and click Apply. Authorization is protected with
Windows DPAPI; no YouTube credentials or browser cookies are copied.

The selected provider supplies wrist transport, artwork, track information, and
OSC song announcements. Announcements retain the existing chatbox queue and
seven-second lifetime. The first observed song establishes the baseline; later
stable song changes announce when enabled. If Pear was already playing when its
API plugin was enabled, advance a track once to populate its metadata cache.

Voice supports transport, volume, named songs, and genre/mood searches for long
mixes. Search selections are grounded in actual playable results. Playlist,
album, liked-song, shuffle, and radio parity with Spotify is not implemented.
Pear's queue is preserved; unconfirmed mutations are never retried automatically.

For YouTube Music, “lower the volume by 5%” subtracts five percentage points
from the player's current level. “Set it to 5%” sets an absolute level.
“What's the current volume?” reads the level and reports whether Pear is muted.

On the Music wrist panel, tap **PLAYER: SPOTIFY/YOUTUBE** to switch providers.
Controls, voice requests, artwork and announcements follow that selection; the
choice persists and stays synchronized with desktop Settings. Switching is
unavailable during an active voice request. The player app must already be running.

The separate **BROADCAST** button cycles Spotify → Chrome → YouTube. When changing
players, broadcast follows if its source matched the previous player. A separately
chosen source (including Chrome) stays selected. Any active broadcast stops on a
player change and remains off until explicitly enabled again. These rules also
apply when changing players in desktop Settings.
The app-specific capture, VB-CABLE output, and independent broadcast gain are
shared by all three sources. Normal listening output is still configured in
Windows. Pear must remain running for playback and control.

Tested with Pear/YouTube Music 3.12.0. Its unofficial API may change across versions.

### Spotify OAuth

Create or reuse a Spotify developer application with Web API access and register this exact redirect URI:

```text
http://127.0.0.1:8888/callback
```

Enter the client ID in Settings and complete the browser login. Interfayce uses Authorization Code with PKCE, so no Spotify client secret is required or stored. While the Spotify application is in development mode, the account using Interfayce must be included in its allowed users.

### LLM and Brave Search

Music command interpretation and the alternate ASK backend share an optional OpenAI-compatible API profile. Enter its endpoint, model, and protected API key to enable it. The default Codex ASK backend uses its own sign-in and model selection.

Brave Search is optional. Without it, the alternate ASK backend can still use its built-in calculation, time, and weather tools, but it cannot perform general current-information research.

### Kokoro TTS

Interfayce expects an OpenAI-compatible speech endpoint:

```text
POST /v1/audio/speech
```

Configure the full endpoint, model, voice, playback device, speed, and volume in Settings. The TTS server may run locally or on a trusted private LAN.

### Remote STT

The packaged app includes local Parakeet STT, so speech recognition works without a separate installation. For the best overall speed and efficiency, the recommended setup is the optional portable Windows server in [`remote-stt`](remote-stt/README.md). It exposes an OpenAI-compatible transcription endpoint and runs Faster-Whisper on another machine, keeping that workload away from the VR PC while improving recognition of difficult names.

Keep the remote server on a trusted LAN; do not expose its port directly to the internet. Enter its URL, model, and generated API key in Settings.

### Music broadcast through VB-CABLE

1. Install the production VB-CABLE driver and reboot if requested.
2. Select `CABLE Output (VB-Audio Virtual Cable)` as VRChat's microphone.
3. Use the broadcast control on the Music panel.
4. Adjust broadcast gain in Settings from -24 dB to +24 dB. Negative values reduce the broadcast; 0 dB is the unboosted level.

`CABLE Input` is the playback endpoint used by Interfayce. Broadcast gain changes only the cable feed and does not raise normal Spotify listening volume. No WDK, custom audio driver, test certificate, or Windows test mode is required.

While broadcast is on, the cable receives silence during pauses and fresh audio
when playback resumes. If the player restarts or the audio stream fails, the
helper reconnects to the selected app and cable. The wrist shows
`BROADCAST RECONNECTING` during recovery. Connection changes are recorded in
`%LOCALAPPDATA%\Interfayce\logs\broadcast.log`. VRChat manages its own mic mute.

## Controls

The supplied SteamVR bindings are designed for Knuckles controllers.

| Action | Control |
| --- | --- |
| Point at an Interfayce control | Controller aim pose |
| Activate a control or desktop click | Trigger |
| Move a surface | Grip while pointing at that surface |
| Resize a surface | Grip the same surface with both hands and stretch or compact |
| Scroll a desktop surface | Right thumbstick |
| Move the playspace | Double-tap and hold `B`, then drag |

Destructive and reset actions use a visible hold countdown to prevent accidental activation.

## Building from source

### Prerequisites

- Git
- Python 3.12
- CMake
- Visual Studio 2022 C++ Build Tools with a current Windows SDK
- Inno Setup 6 for installer packaging
- Node.js/npm access during packaging; the release script stages its pinned runtime and SolarXR dependency

The Windows Driver Kit is **not** required.

Create the Python environment:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[voice]" pytest pyinstaller
```

The four Parakeet model files are intentionally excluded from Git because they total approximately 639 MB. Restore the files listed in [`models/parakeet/MODEL-SOURCE.md`](models/parakeet/MODEL-SOURCE.md) before packaging; the document includes their expected SHA-256 hashes and upstream provenance.

Run the test suite:

```powershell
$env:PYTHONPATH = "$PWD\src"
python -m pytest -q
```

Build the native applications:

```powershell
cmake -S native -B native\build
cmake --build native\build --config Release
```

Build the installer:

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build-installer.ps1
```

The installer builds its native binaries in `packaging/.cache/native-build`, so you can package during a running session. To package an existing developer build, use `-SkipNativeBuild`. Use `-NativeBuildDirectory` to select another CMake build tree.

The installer is written beneath `packaging\out\installer`.

The model bundle is compressed once into `packaging\.cache\parakeet-model.zip`.
Later builds verify source-file hashes and the archive checksum before reusing it;
changed models or a damaged archive trigger a rebuild. The offline installer
embeds that archive without recompression and extracts it into the normal model
directory. Both pinned SolarXR protocol generations are bundled for automatic
legacy/v22 server detection.

## Troubleshooting

### SlimeVR is shown as offline

The installer bundles both the legacy SolarXR adapter and the SlimeVR 22 rewrite adapter. A read-only data request selects the matching protocol automatically, including after reverting servers. Reset commands use the detected protocol on that same connection. The Slime light requires a decoded tracker-data response, not just an open port. A raw `native\build\bin\InterfayceOverlay.exe` development launch does not include the staged dependencies and can report SlimeVR offline even while the server is healthy.

If Slime is connected but the body diagram shows `--`, check tracker assignments in SlimeVR. Unassigned, disconnected, or missing-battery trackers are not shown on the body diagram. The new server may need its roles assigned again after migrating from an older installation.

### Speech is missing or slow

- Verify the configured microphone and TTS playback device.
- Test remote STT or Kokoro directly from the VR PC.
- Confirm Windows Firewall permits trusted-LAN traffic to the server.
- Expect the first request after a model restart to be slower while it warms.
- Remove the remote STT endpoint temporarily to verify the bundled Parakeet fallback.

### Broadcast is silent

Confirm VRChat is listening to `CABLE Output`, Windows has not muted the cable input, and the selected broadcast app is playing. The broadcast control captures the selected app specifically rather than all desktop audio.

### SteamVR input changed unexpectedly

Restart Interfayce after installing a build with updated SteamVR actions or bindings. SteamVR may retain the prior action manifest for the existing process.

Logs are stored under:

```text
%LOCALAPPDATA%\Interfayce\logs
```

For clean-machine recovery, protected-setting behavior, server setup, and detailed validation steps, see [`RECOVERY.md`](RECOVERY.md).

## Security and privacy

- Spotify uses OAuth PKCE; no client secret is needed.
- API keys and OAuth tokens use Windows DPAPI and are not stored in `settings.json`.
- LLM and research features are opt-in and disabled until configured.
- Remote STT and TTS are intended for a trusted private LAN.
- Voice audio is sent to the configured STT endpoint only while a listening feature is active.
- No telemetry service is built into Interfayce.

Review the endpoint and provider privacy policies before enabling cloud services.

## Project status and scope

Interfayce is actively used and playtested, but remains a personal project. Compatibility is centered on the maintainer's setup, and no general support commitment is made. Bug reports and careful technical discussion are welcome; feature work is prioritized around real VR use.

Interfayce is available under the [PolyForm Noncommercial License 1.0.0](LICENSE). It permits personal and other non-commercial use, modification, and redistribution under its terms, while reserving commercial use. Because of that commercial restriction, Interfayce is source-available rather than OSI-approved open-source software.

Additional project references:

- [`RECOVERY.md`](RECOVERY.md) — recovery, reinstall, and integration checklist
- [`TECHNICAL-NOTES.md`](TECHNICAL-NOTES.md) — implementation notes and architecture details
- [`PROJECT-NORTH-STAR.md`](PROJECT-NORTH-STAR.md) — product direction and design principles
- [`remote-stt/README.md`](remote-stt/README.md) — portable Windows Faster-Whisper service

SPACE panel: tap **DRAG: NORMAL / ACCELERATED** to toggle speed-sensitive dragging. Slow movement stays 1:1; faster sweeps ramp to the maximum multiplier configured in desktop settings (default 4x, range 1-6x). Release stops immediately. The existing travel limit and Restore remain in effect.

## Ming spoken replies (1.2.48)

Settings > VOICE selects `kokoro` (default for new profiles) or `ming`. Ming uses the Cassia
voice at speed 1.0. Its URL accepts either a configured server base URL ending in `/v1`
or the full `/v1/audio/speech` URL. Kokoro endpoint, model, voice, and speed
remain saved separately. Both providers use the existing output, mute, and
volume controls. Ming's optional API key is stored with Windows DPAPI; the
`INTERFAYCE_MING_API_KEY` environment variable can override it.

Ming plays one continuous 24 kHz mono signed-16-bit PCM stream, with a bounded
four-second buffer and a 200 ms initial local jitter cushion. HTTP byte chunks
may split samples; a carry byte preserves alignment. Speech requests are
serialized, with up to eight waiting replies. Cancellation stops playback and
closes the request; there are no automatic retry storms or automatic provider
switches. Server-side generation may continue briefly after disconnect.

ASK can choose subtle voice/performance tags without an extra LLM request.
Music confirmations remain neutral unless an expressive reply is appropriate.
Supported delivery tags reach Ming unchanged and are stripped before Kokoro
synthesis. Existing ASK conversations retain their instructions and receive
voice-delivery guidance while Ming is selected.

The wrist TTS light checks Ming's `/health` readiness. Logs record request,
headers, first PCM, playback start, EOF, byte counts, and underruns; they do not
record audio bodies or API keys. Live tests demonstrated streaming before EOF,
correct emotion profiles, chuckle/laughter completion, and variable server
latency. Repeated long replies exposed occasional server delivery slower than
playback; the client reports underruns rather than claiming gap-free speech.

TTS readiness is checked every two minutes, or once a minute while offline;
reading the wrist status does not trigger another remote request. If connection
logs show delays before `Ming connected`, check hostname resolution. On the
current LAN, unreachable IPv6 addresses for `thearkive.local` caused three
five-second connection attempts before IPv4 succeeded. Using the configured
LAN address removed that 15-second delay without changing Ming generation.
