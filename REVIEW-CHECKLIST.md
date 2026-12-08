# Interfayce 1.2.51 maintenance pass

These results describe the 1.2.51 checkpoint. Version 1.2.52 subsequently removed private-window parking and its recovery helper. See [AGENTS.md](AGENTS.md) for current build and test guidance.

- [x] 1. Recover damaged settings without losing unrelated preferences.
- [x] 2. Keep song announcements alive through missing metadata and provider errors.
- [x] 3. Register native tests and keep Release assertions effective.
- [x] 4. Separate microphone ownership from ASK turns, music actions and caption delays.
- [x] 5. Move private-window parking waits off the wrist input loop.
- [x] 6. Report selected speech model readiness and fallback accurately.
- [x] 7. Share tab layout and coalesce wrist redraws.
- [x] 8. Build installers without stopping the running overlay.
- [x] 9. Align provider defaults, validation and documentation.
- [x] 10. Transfer artwork only when its revision changes.
- [x] Run the combined regression suite and check the final diff.

## Verification

- 290 Python application and speech-server tests passed in an isolated profile, including a follow-up dictation test that reserves the microphone during capture and frees it during decoding.
- 13 native Release tests passed with assertions enabled, including the three desktop tests. A separate live test parked its own window on the virtual display and returned it minimized.
- 13 SlimeVR protocol tests passed. All seven wrist panel previews rendered. The Release overlay, audio engine and window recovery helper built successfully.
- The installer script parsed and its native staging step copied all six expected items. Full installer generation and an in-headset session are outside the verified coverage of this pass.
- The Python 3.12 run reported one deprecation warning for the standard-library `audioop` module used by Kokoro playback.
