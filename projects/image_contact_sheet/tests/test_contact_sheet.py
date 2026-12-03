import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from PIL import Image

from image_contact_sheet.cli import main
from image_contact_sheet.sheet import build_contact_sheet


class ContactSheetTests(unittest.TestCase):
    def setUp(self):
        self.workspace = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.photos = self.workspace / "photos"
        self.photos.mkdir()

    def save_image(self, name, size, color, mode="RGB", **options):
        with Image.new(mode, size, color) as image:
            image.save(self.photos / name, **options)

    def test_grid_is_sorted_and_thumbnails_keep_their_aspect_ratio(self):
        self.save_image("z-wide.png", (400, 100), "red")
        self.save_image("B-tall.png", (100, 400), "blue")
        self.save_image("a-small.PNG", (10, 10), "lime")
        (self.photos / "notes.txt").write_text("ignored", encoding="utf-8")
        (self.photos / "subfolder.jpg").mkdir()

        result = build_contact_sheet(self.photos, columns=2)
        self.assertEqual(result.count, 3)
        self.assertEqual(result.skipped, ())
        with result.image as sheet:
            self.assertEqual(sheet.size, (436, 376))
            self.assertEqual(sheet.getpixel((112, 82)), (0, 255, 0))
            self.assertEqual(sheet.getpixel((100, 82)), (255, 255, 255))
            self.assertEqual(sheet.getpixel((324, 20)), (0, 0, 255))
            self.assertEqual(sheet.getpixel((300, 20)), (255, 255, 255))
            self.assertEqual(sheet.getpixel((20, 264)), (255, 0, 0))
            label = sheet.crop((12, 152, 212, 182))
            self.assertTrue(any(channel[0] < 255 for channel in label.getextrema()))

    def test_applies_exif_orientation_before_positioning(self):
        exif = Image.Exif()
        exif[274] = 6  # Rotate 90 degrees clockwise.
        self.save_image("phone.jpg", (80, 20), "red", exif=exif)
        result = build_contact_sheet(self.photos)
        with result.image as sheet:
            self.assertGreater(sheet.getpixel((112, 48))[0], 240)
            self.assertLess(sheet.getpixel((112, 48))[1], 10)
            self.assertEqual(sheet.getpixel((80, 82)), (255, 255, 255))

    def test_transparent_pixels_and_long_label_stay_on_their_tile(self):
        self.save_image(f"{'W' * 100}.png", (30, 30), (255, 0, 0, 0), mode="RGBA")
        result = build_contact_sheet(self.photos)
        with result.image as sheet:
            self.assertEqual(sheet.getpixel((112, 82)), (255, 255, 255))
            left_gutter = sheet.crop((0, 152, 12, 182))
            self.assertEqual(left_gutter.getcolors(), [(360, (231, 234, 240))])
            right_gutter = sheet.crop((212, 152, 224, 182))
            self.assertEqual(right_gutter.getcolors(), left_gutter.getcolors())

    def test_cli_writes_png_and_reports_unreadable_images(self):
        self.save_image("ok.webp", (20, 20), "blue")
        (self.photos / "corrupt.jpg").write_bytes(b"unreadable")
        output = self.workspace / "sheet.png"
        stdout, stderr = StringIO(), StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            status = main([str(self.photos), str(output), "--columns", "2"])
        self.assertEqual(status, 0)
        self.assertIn("1 images, 1 skipped", stdout.getvalue())
        self.assertIn("Skipped 'corrupt.jpg'", stderr.getvalue())
        with Image.open(output) as sheet:
            self.assertEqual(sheet.format, "PNG")
            self.assertEqual(sheet.size, (224, 194))

    def test_no_readable_input_leaves_no_output(self):
        (self.photos / "broken.png").write_bytes(b"unreadable")
        output = self.workspace / "sheet.png"
        stderr = StringIO()
        with redirect_stderr(stderr):
            self.assertEqual(main([str(self.photos), str(output)]), 1)
        self.assertIn("No readable", stderr.getvalue())
        self.assertFalse(output.exists())

    def test_existing_output_is_preserved(self):
        self.save_image("ok.png", (20, 20), "blue")
        output = self.workspace / "sheet.png"
        output.write_bytes(b"existing data")
        with redirect_stderr(StringIO()) as stderr:
            self.assertEqual(main([str(self.photos), str(output)]), 1)
        self.assertIn("Output already exists", stderr.getvalue())
        self.assertEqual(output.read_bytes(), b"existing data")

    def test_failed_encoding_removes_incomplete_output(self):
        self.save_image("ok.png", (20, 20), "blue")
        output = self.workspace / "sheet.png"
        with redirect_stderr(StringIO()), patch.object(Image.Image, "save", side_effect=OSError):
            self.assertEqual(main([str(self.photos), str(output)]), 1)
        self.assertFalse(output.exists())

    def test_invalid_columns_return_usage_error(self):
        output = self.workspace / "sheet.png"
        with redirect_stderr(StringIO()) as stderr, self.assertRaises(SystemExit) as error:
            main([str(self.photos), str(output), "--columns", "0"])
        self.assertEqual(error.exception.code, 2)
        self.assertIn("Columns must be between 1 and 12", stderr.getvalue())
