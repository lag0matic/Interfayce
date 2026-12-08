# Working on Interfayce

Interfayce is a Windows SteamVR wrist overlay. The user operates it inside VR, often while VRChat, music, and tracking software are already running. A desktop preview can verify layout. Controller focus, microphone routing, and how text feels to read on the wrist need a live session.

## Find the owner of a change

| If the problem involves… | Start here |
| --- | --- |
| Wrist tabs, drawing, or controller input | [Frame loop and input dispatch](native/src/main.cpp), [shared panel layout](native/src/panel_layout.h). Follow the action into its panel or controller before adding logic to the loop. |
| Desktop capture or misplaced clicks | [Desktop surface registry](native/src/desktop_surface_registry.cpp) and [capture](native/src/desktop_capture.cpp). Trace the selected window or monitor, the capture dimensions, and the conversion into Windows screen coordinates. A second monitor can have a different origin and scale. |
| Music heard locally but missing from the virtual microphone | [Broadcast controller](native/src/broadcast_controller.cpp) and [audio engine](native/src/audio_engine_main.cpp). Follow the selected player's process through loopback capture and the output endpoint. Music transport and audio routing have separate lifecycles. |
| Speech and VRChat captions | The [native service client](native/src/local_service_client.cpp) talks to the [Python service](src/interfayce/voice_service.py). Follow a COMMS request through [capture coordination](src/interfayce/comms.py), [live recognition](src/interfayce/live_stt.py), and [chatbox delivery](src/interfayce/chatbox.py). |
| ASK replies or music commands | [Codex backend](src/interfayce/codex_backend.py) owns the ASK conversation integration. For transport and provider switching, start with [music provider selection](src/interfayce/music_provider.py) and [Pear Desktop](src/interfayce/pear_music.py). |
| Settings, credentials, or service endpoints | Start with [settings](src/interfayce/settings.py) and [the settings window](src/interfayce/settings_window.py). Trace both the save path and the consumer. Preserve settings from older installs. |
| Installation, recovery, or the remote speech server | [Recovery guide](RECOVERY.md), [installer builder](packaging/build-installer.ps1), and the [separately maintained STT server](https://github.com/lag0matic/Interfayce-Remote-STT). The `remote-stt/` snapshot here is historical. |

## Build and test on Windows

Use [README.md](README.md) for prerequisites and local assets. Run commands from the repository root. Check the branch and working tree first. The overlay on the wrist can be an installed build several commits away from the checkout.

```powershell
cmake -S native -B native/build
cmake --build native/build --config Release
ctest --test-dir native/build -C Release --output-on-failure
```

Check that CTest actually lists and runs tests. Enabling `-DINTERFAYCE_DESKTOP_TESTS=ON` at configure time adds tests that can create real windows and inject input. Run those when the desktop is free.

For a wrist layout change, build the `InterfaycePanelPreview` target in Release. Pass the repository root and an output directory to the resulting executable to render panels without starting SteamVR.

Run Python tests from a development environment with the project and test dependencies installed. Give tests a disposable settings directory. This PowerShell block scopes the override to a child process and preserves the parent shell's environment.

```powershell
powershell -NoProfile -Command {
    $env:LOCALAPPDATA = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())
    $env:PYTHONPATH = (Resolve-Path src).Path
    python -m pytest -q tests
    exit $LASTEXITCODE
}
```

The [SlimeVR protocol tests](tests/slimevr_protocol.test.cjs) run with `node --test tests/slimevr_protocol.test.cjs`. They use the pinned current and legacy protocol packages staged by the [packaging workflow](packaging/build-installer.ps1).

## Keep the wrist responsive

- Keep network calls, model startup, and blocking device operations off the VR frame loop. Give background work an owner and a bounded shutdown path.
- Treat capture, transcription, playback, and OSC delivery as separate steps. An interim transcript can change. A playback request that times out may already have started the song. Exercise both cases before adding retries.
- Preserve local-only operation where a feature supports it. Keep tokens, saved sessions, chat contents, generated models, installers, and personal settings out of Git. Use synthetic samples for regression tests.
- For changes involving OS or VR state, verify the transition that triggered the bug. Examples include switching music providers, releasing push-to-talk, moving a window between displays, and resuming audio after a pause. Record which part was tested with hardware.

## Hand off a change

Use [VERSION](VERSION) and Git history to identify the checkout. Treat dated review and handoff notes as snapshots. For a release, check the Python package and installer version declarations against `VERSION`, then use the packaging script. Building, installing, restarting, pushing source, and publishing an installer are separate actions. Report which ones happened and preserve a running VR session unless a restart was requested.
