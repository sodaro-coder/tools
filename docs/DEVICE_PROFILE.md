# Device and compatibility baseline

This file records only non-sensitive compatibility information supplied for this project. It is not a device fingerprint and is not a compatibility certification.

## Xbox console

| Field | Recorded value | Evidence |
|---|---|---|
| Platform family | Xbox Series X|S | User's established platform |
| Exact model | Not confirmed | The supplied System Console info screen does not identify the model |
| OS version | 10.0.26100.9691 | Transcribed from the supplied photo |
| Shell version | 2610.0.2612.1001 | Transcribed from the supplied photo |

The following identifiers are intentionally excluded: serial number, console ID, Xbox network device ID and global device ID.

## Target Windows laptop

| Field | Recorded value |
|---|---|
| Operating system | Windows 11 |
| Processor | Intel Celeron N5095 |
| Memory | 4 GB RAM |
| Graphics | Integrated graphics; no dedicated GPU assumed |
| Application design | Python + Tkinter, no Electron, Docker, local AI model or mandatory third-party runtime dependency |
| Distribution | Windows x64 standalone executable |

## Engineering implications

- Keep idle memory use low and avoid background polling.
- Do not load entire save files into memory for comparisons; use bounded-size chunks.
- Keep the UI responsive and avoid expensive disk-wide discovery.
- Never require GPU acceleration.
- Do not assume the console OS build proves that a particular exploit, save-transfer route or mod is compatible.
- Test the packaged executable on the actual 4 GB laptop before calling the release verified.

## Evidence handling

The Xbox photo contained device identifiers. They are not copied into the app, repository or experiment records. When collecting future screenshots, crop or obscure serial and device identifiers before sharing them.
