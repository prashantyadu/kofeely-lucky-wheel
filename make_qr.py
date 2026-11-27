"""Make the QR code for the customer page (Page 1).

Usage:
    python make_qr.py https://your-name.pythonanywhere.com

It writes two files in this project folder:
    qr.png   a big picture, good for printing
    qr.svg   a sharp vector version (also good for printing, any size)

The QR code contains ONLY the web address of Page 1. It never contains the Spin PIN,
so you can print it, stick it on the cart and change the PIN whenever you like.
"""
import argparse
import math
import sys
from pathlib import Path
from urllib.parse import urlsplit

import segno

PROJECT_DIR = Path(__file__).resolve().parent
TARGET_PIXELS = 2000        # the PNG is about 2000 x 2000 pixels (10 cm at 500 dpi)
BORDER = 4                  # the empty "quiet zone" around the code (4 squares is the standard)
DARK = "#2B1409"            # a very dark coffee brown: still reads as high contrast for scanners
LIGHT = "#FFFFFF"


def clean_url(raw):
    """Turn what the owner typed into the exact Page 1 address, or raise ValueError."""
    raw = raw.strip()
    if not raw:
        raise ValueError("Please give the web address of your site.")
    if "://" not in raw:
        raw = "https://" + raw                      # "kofeely.pythonanywhere.com" is fine too
    parts = urlsplit(raw)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError("That does not look like a web address. Example: https://your-name.pythonanywhere.com")
    if parts.username or parts.password:
        raise ValueError("The address must not contain a username or password.")
    if parts.query or parts.fragment:
        raise ValueError("The address must not contain anything after the site name "
                         "(no ?something and no #something). The QR code must never carry the PIN.")
    if parts.path not in ("", "/"):
        raise ValueError("The QR code must open Page 1 (the home page), so use only the site address, "
                         "without /wheel or any other path.")
    return "%s://%s/" % (parts.scheme, parts.netloc)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Make qr.png and qr.svg for Page 1 of the Kofeely Lucky Wheel.")
    parser.add_argument("url", help="the public address of your site, e.g. https://your-name.pythonanywhere.com")
    parser.add_argument("--out", default=str(PROJECT_DIR), help="folder for qr.png and qr.svg (default: this folder)")
    args = parser.parse_args(argv)

    try:
        url = clean_url(args.url)
    except ValueError as error:
        print("Error: %s" % error, file=sys.stderr)
        return 2

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    # error="h": the code still scans if up to 30% of it is dirty or scratched.
    code = segno.make(url, error="h", micro=False)
    modules = code.symbol_size(border=BORDER)[0]
    scale = max(10, math.ceil(TARGET_PIXELS / modules))
    png_path, svg_path = out_dir / "qr.png", out_dir / "qr.svg"
    code.save(str(png_path), scale=scale, border=BORDER, dark=DARK, light=LIGHT)
    # The SVG is a vector: it stays sharp at any size, so a normal nominal size is enough.
    code.save(str(svg_path), scale=10, border=BORDER, dark=DARK, light=LIGHT)

    print("QR code made for: %s" % url)
    print("  %s  (%d x %d pixels)" % (png_path, modules * scale, modules * scale))
    print("  %s" % svg_path)
    host = (urlsplit(url).hostname or "").lower()
    if host == "localhost" or host.startswith(("127.", "10.", "192.168.")):
        print("Note: this is a local address. Phones can only open it on the same Wi-Fi as this computer.\n"
              "      Use your real public address (from your hosting) for the QR code on the cart.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
