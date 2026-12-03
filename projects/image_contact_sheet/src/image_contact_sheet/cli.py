import argparse
import sys
from pathlib import Path

from image_contact_sheet.sheet import build_contact_sheet


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create a labeled PNG contact sheet.")
    parser.add_argument("directory", type=Path, help="folder of JPEG, PNG, or WebP images")
    parser.add_argument("output", type=Path, help="path to a new PNG file")
    parser.add_argument("--columns", type=int, default=4, metavar="N", help="columns (1–12)")
    args = parser.parse_args(argv)
    if args.output.suffix.lower() != ".png":
        parser.error("Output filename must end in .png.")
    if not 1 <= args.columns <= 12:
        parser.error("Columns must be between 1 and 12.")

    try:
        result = build_contact_sheet(args.directory, args.columns)
        for name, error in result.skipped:
            print(f"Skipped {name!r}: {error}", file=sys.stderr)
        if result.image is None:
            print("No readable JPEG, PNG, or WebP images found.", file=sys.stderr)
            return 1

        with result.image:
            try:
                with args.output.open("xb") as output:
                    try:
                        result.image.save(output, format="PNG")
                        output.flush()
                    except OSError:
                        output.close()
                        args.output.unlink()
                        raise
            except FileExistsError:
                print(f"Output already exists: {args.output}", file=sys.stderr)
                return 1
    except (OSError, ValueError) as error:
        print(error, file=sys.stderr)
        return 1

    print(f"Wrote {args.output} ({result.count} images, {len(result.skipped)} skipped).")
    return 0
