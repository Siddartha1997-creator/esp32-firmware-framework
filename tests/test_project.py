import configparser
import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from esp32_firmware_framework.project import (
    _package_build,
    _prepare_build_project,
    flash_factory,
    initialize_project,
)


class ProjectScaffoldTests(unittest.TestCase):
    def test_init_creates_reusable_project_boilerplate(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            project = initialize_project(Path(temporary_directory) / "device")

            self.assertTrue((project / "platformio.ini").is_file())
            self.assertIn("esp32-s3-devkitc-1", (project / "platformio.ini").read_text())
            self.assertIn("FIRMWARE_VERSION", (project / "src" / "main.ino").read_text())
            self.assertTrue((project / ".gitignore").is_file())

    def test_init_supports_esp32_dev_module_without_s3_settings(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            project = initialize_project(
                Path(temporary_directory) / "device",
                board="esp32dev",
            )
            config = (project / "platformio.ini").read_text(encoding="utf-8")

            self.assertIn("board = esp32dev", config)
            self.assertIn("board_build.mcu = esp32", config)
            self.assertIn("board_upload.flash_size = 4MB", config)
            self.assertIn("board_build.f_flash = 40000000L", config)
            self.assertIn("board_build.flash_mode = dio", config)
            self.assertIn("board_build.partitions = default.csv", config)
            self.assertIn("upload_speed = 115200", config)
            self.assertIn("rbegamer/HLK-LD2450", config)
            self.assertIn("madhephaestus/ESP32Servo", config)
            self.assertIn("-Isrc", config)
            self.assertIn("-I../../src", config)
            self.assertNotIn("BOARD_HAS_PSRAM", config)
            self.assertNotIn("ARDUINO_USB_CDC_ON_BOOT", config)

    def test_init_rejects_unsupported_board_before_creating_project(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            project = Path(temporary_directory) / "device"

            with self.assertRaisesRegex(ValueError, "Unsupported board"):
                initialize_project(project, board="unknown")

            self.assertFalse(project.exists())

    def test_init_does_not_overwrite_existing_platformio_config(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            project = Path(temporary_directory)
            config = project / "platformio.ini"
            config.write_text("user config", encoding="utf-8")

            with self.assertRaises(FileExistsError):
                initialize_project(project)
            self.assertEqual(config.read_text(encoding="utf-8"), "user config")

    def test_init_does_not_overwrite_existing_sketch(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            project = Path(temporary_directory)
            source = project / "src"
            source.mkdir()
            sketch = source / "main.ino"
            sketch.write_text("user sketch", encoding="utf-8")

            with self.assertRaises(FileExistsError):
                initialize_project(project)
            self.assertEqual(sketch.read_text(encoding="utf-8"), "user sketch")

    def test_init_preserves_existing_readme_and_gitignore(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            project = Path(temporary_directory)
            readme = project / "README.md"
            gitignore = project / ".gitignore"
            readme.write_text("project documentation", encoding="utf-8")
            gitignore.write_text("user ignore rules", encoding="utf-8")

            initialize_project(project)

            self.assertEqual(readme.read_text(encoding="utf-8"), "project documentation")
            self.assertEqual(gitignore.read_text(encoding="utf-8"), "user ignore rules")

    def test_build_uses_the_named_sketch_without_changing_original(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            project = initialize_project(Path(temporary_directory) / "device")
            sketch = project / "src" / "sensor_demo.ino"
            sketch.write_text("#define FIRMWARE_VERSION \"2.3.4\"\n", encoding="utf-8")
            parser = configparser.ConfigParser(interpolation=None, strict=False)
            parser.read(project / "platformio.ini", encoding="utf-8")

            build_project = _prepare_build_project(project, sketch, parser)

            self.assertEqual(
                (build_project / "src" / "main.ino").read_text(encoding="utf-8"),
                sketch.read_text(encoding="utf-8"),
            )
            self.assertEqual(sketch.name, "sensor_demo.ino")
            self.assertIn("board_build.flash_mode = dio", (build_project / "platformio.ini").read_text())

    def test_packaging_creates_factory_image_and_hash_manifest(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            project = initialize_project(Path(temporary_directory) / "device")
            sketch = project / "src" / "main.ino"
            sketch.write_text('#define FIRMWARE_VERSION "3.2.1"\n', encoding="utf-8")
            parser = configparser.ConfigParser(interpolation=None, strict=False)
            parser.read(project / "platformio.ini", encoding="utf-8")
            build_project = _prepare_build_project(project, sketch, parser)
            build_dir = build_project / ".pio" / "build" / "esp32"
            build_dir.mkdir(parents=True)
            for name in ("bootloader.bin", "partitions.bin", "firmware.bin"):
                (build_dir / name).write_bytes(name.encode("ascii"))

            def merge(args, **kwargs):
                Path(args[args.index("-o") + 1]).write_bytes(b"factory image")
                return subprocess.CompletedProcess(args, 0)

            factory = _package_build(
                project,
                build_project,
                "esp32",
                parser,
                sketch,
                merge,
            )

            manifest = json.loads((project / "dist" / "version.json").read_text(encoding="utf-8"))
            self.assertEqual(factory.name, "factory_firmware_16MB.bin")
            self.assertEqual(manifest["version"], "3.2.1")
            self.assertEqual(
                manifest["firmware_sha256"],
                hashlib.sha256(b"firmware.bin").hexdigest(),
            )

    def test_flash_uses_selected_port_and_project_flash_settings(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            project = initialize_project(Path(temporary_directory) / "device")
            dist = project / "dist"
            dist.mkdir()
            factory = dist / "factory_firmware_16MB.bin"
            factory.write_bytes(b"factory image")
            calls = []

            def fake_esptool(args, **kwargs):
                calls.append(args)
                return subprocess.CompletedProcess(args, 0)

            flash_factory(project, "/dev/mock-port", 460800, erase=True, runner=fake_esptool)

            self.assertEqual(len(calls), 2)
            self.assertEqual(calls[0][-1], "erase_flash")
            self.assertIn("--flash_freq", calls[1])
            self.assertIn("80m", calls[1])
            self.assertIn(str(factory), calls[1])

    def test_flash_uses_board_upload_speed_when_baud_is_not_overridden(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            project = initialize_project(
                Path(temporary_directory) / "device",
                board="esp32dev",
            )
            dist = project / "dist"
            dist.mkdir()
            (dist / "factory_firmware_4MB.bin").write_bytes(b"factory image")
            calls = []

            def fake_esptool(args, **kwargs):
                calls.append(args)
                return subprocess.CompletedProcess(args, 0)

            flash_factory(project, "/dev/mock-port", runner=fake_esptool)

            self.assertEqual(len(calls), 1)
            self.assertEqual(calls[0][calls[0].index("--baud") + 1], "115200")


if __name__ == "__main__":
    unittest.main()
