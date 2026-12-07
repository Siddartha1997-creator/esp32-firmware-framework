# ESP32 Firmware Framework

A reusable, installable CLI for scaffolding PlatformIO Arduino projects, building
a selected `.ino` file, packaging a factory image and manifest, and flashing an
ESP32. The starter profile follows the 16 MB flash, DIO flash, Octal PSRAM
ESP32-S3 setup used by QueueRX; edit the generated `platformio.ini` for other
boards.

Project links: [GitHub](https://github.com/Siddartha1997-creator/esp32-firmware-framework)
· [PyPI](https://pypi.org/project/esp32-firmware-framework/)
· [Issues](https://github.com/Siddartha1997-creator/esp32-firmware-framework/issues).

## Install

Install the CLI in an isolated environment with pipx:

```sh
pipx install esp32-firmware-framework
```

Or run it without a persistent install using uv:

```sh
uvx --from esp32-firmware-framework esp32fw --help
```

The package requires Python 3.10 or newer. To install into the active Python
environment directly:

```sh
python -m pip install esp32-firmware-framework
```

For framework development from a source checkout:

```sh
python -m pip install -e .
```

## Start a project

```sh
mkdir my-device
cd my-device
esp32fw init
```

Or scaffold a project with uv without installing the CLI:

```sh
uvx --from esp32-firmware-framework esp32fw init my-device
```

The command creates `platformio.ini`, `src/main.ino`, and a `.gitignore`.
Add your sketch anywhere accessible and pass its path to the command:

```sh
esp32fw build src/main.ino
esp32fw build ../sensor-demo.ino
```

The selected sketch is staged as `main.ino` under `.esp32fw/build/`; your
original sketch is not modified. PlatformIO compiles it, then the framework
copies the bootloader, partition table, and application into `dist/`, merges a
factory image with esptool, and writes `dist/version.json` with SHA-256 hashes.
Define `FIRMWARE_VERSION` in the sketch to set its manifest version; otherwise
the version defaults to `0.1.0`.

Flash in one step (builds and packages first):

```sh
esp32fw flash src/main.ino
esp32fw flash src/main.ino --port /dev/cu.usbmodem101
esp32fw flash src/main.ino --port COM3 --baud 460800 --erase
```

If `--port` is omitted, the framework selects a port only when exactly one
serial port is detected. For boards with multiple connected serial devices,
pass the correct port explicitly.

## Board settings

By default, the starter configuration targets an ESP32-S3 development board
with 16 MB flash, DIO flash mode, and Octal PSRAM. To scaffold for a classic
ESP32 Dev Module instead, select PlatformIO's `esp32dev` board ID:

```sh
esp32fw init --board esp32dev
```

This profile uses the classic ESP32 MCU, 4 MB flash at 40 MHz in DIO mode,
115200 upload speed, and the project's HLK-LD2450 and ESP32Servo dependencies.
Wi-Fi and BLE are provided by the Arduino-ESP32 framework. The default ESP32-S3
profile is unchanged. PlatformIO's `espressif32` platform provides the board
definitions; other ESP32 boards may be configured by editing the generated
`platformio.ini`. Board-specific flash and PSRAM settings should be checked
against your hardware before flashing.

Edit the generated `platformio.ini` to select a different PlatformIO board,
flash capacity, flash mode/frequency, partition table, PSRAM settings, build
flags, or libraries. The factory image merge and flash commands use the
environment's `board_build.mcu`, `board_upload.flash_size`, and
`board_build.flash_mode` values. Flashing uses the environment's `upload_speed`
unless overridden with `--baud`.

The default sketch profile also sets these build dependencies through
PlatformIO and installs them on the first build. Use `pio` or the generated
project's `platformio.ini` for additional PlatformIO workflows.

## Develop and test this package

```sh
python -m unittest discover -s tests
```

## Publish to PyPI with GitHub Actions

The release workflow uses PyPI Trusted Publishing (OIDC), so no PyPI API token
is stored in GitHub. Configure a trusted publisher in the PyPI project settings
with:

- Owner: `Siddartha1997-creator`
- Repository: `esp32-firmware-framework`
- Workflow: `publish.yml`
- Environment: `pypi`

After configuring the publisher, create and publish a GitHub Release. The
workflow builds and publishes the package automatically. Increment the version
in `pyproject.toml` and `src/esp32_firmware_framework/__init__.py` before each
release.
