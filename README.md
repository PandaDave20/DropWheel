<div align="center">

# DropWheel

**Convert and edit files by dropping them on a wheel.**

Start dragging a file, press **Shift**, and drop it on what you want done.

[![Windows build](https://github.com/PandaDave20/DropWheel/actions/workflows/windows.yml/badge.svg)](https://github.com/PandaDave20/DropWheel/actions/workflows/windows.yml)
[![Latest release](https://img.shields.io/github/v/release/PandaDave20/DropWheel)](https://github.com/PandaDave20/DropWheel/releases/latest)
[![License: AGPL v3](https://img.shields.io/badge/license-AGPL--3.0-blue)](LICENSE)

**[Download for Windows](https://github.com/PandaDave20/DropWheel/releases/latest)**

<img src="images/demo.gif" alt="A photo is dragged over the DropWheel and dropped on WEBP" width="640">

</div>

## What it does

The wheel changes with the file you drag. The inner ring converts to another format, and the outer ring runs an action.

| File | Convert to | Actions |
|---|---|---|
| **Images** | PNG, JPG, WEBP, PDF, ICO | Rotate, flip, half size, upscale 2×, square crop, compress, grayscale, add frame, strip metadata, combine into one PDF |
| **Video** | MP4, GIF, MP3, thumbnail | Compress, half size, mute |
| **Audio** | MP3, WAV, M4A, FLAC, OGG | Compress, normalize, mono |
| **PDF** | PNG, JPG, TXT, extracted images | Compress, rotate, split pages, merge |
| **Anything else** | | Zip, and unzip for ZIP files |

![The wheel for video, audio and PDF files](images/file-types.png)

- **Your original is never changed.** The result is saved next to it under a new name.
- **Files stay on your computer.** The only thing DropWheel does online is check GitHub for a new version.
- **Several files at once.** Drag a group to convert them all, merge PDFs or zip them together.

## Install

Requires Windows 10 or 11, 64-bit.

1. Download `DropWheel-Setup-….exe` from the [latest release](https://github.com/PandaDave20/DropWheel/releases/latest).
2. Run it. No administrator rights are needed.
3. DropWheel appears next to the clock and starts with Windows.

Windows may show "Windows protected your PC", because the installer is not digitally signed. Click **More info**, then **Run anyway**.

To remove it, open **Settings → Apps → Installed apps** and uninstall DropWheel.

## How to use it

1. Start dragging one or more files in File Explorer.
2. **While dragging**, press **Shift**. The wheel opens under the pointer.
3. Drop the files on a slice. A check mark shows when the work is done.

Drop on the center to cancel. To quit, right-click the DropWheel icon next to the clock.

## Good to know

- Animated GIFs keep only their first frame when they are edited as images.
- Upscale 2× makes an image larger, but does not add detail.
- Long video jobs continue in the background, and a notification tells you when they finish.

## Updates

Shortly after it starts, DropWheel checks for a new version and lets you choose **Update now** or **Later**. An update runs only if the file matches the SHA-256 checksum published by GitHub.

## Run from source

Python 3.12 on Windows:

```
pip install -r requirements.txt
python dropwheel.pyw
```

`python dropwheel.pyw --selftest` runs every conversion on small test files.

## Problems and ideas

Please [open an issue](https://github.com/PandaDave20/DropWheel/issues). Include your Windows version, the type of file and the slice you used.

## License

DropWheel is free software under the [GNU AGPL v3](LICENSE). It uses [PyMuPDF](https://github.com/pymupdf/PyMuPDF), [FFmpeg](https://ffmpeg.org), [Qt for Python](https://doc.qt.io/qtforpython-6/) and [Pillow](https://github.com/python-pillow/Pillow). See [NOTICE.txt](NOTICE.txt) for their licenses.
