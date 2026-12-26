# DropWheel

Drag a file, press **Shift** and drop it on a slice of the wheel. It is converted or edited right there.

## Features
- **Images, video, audio, PDF and ZIP:** convert to another format (inner ring) or run a quick action (outer ring).
- The result is saved next to the original file. The original is never changed.
- Runs next to the clock and starts with Windows.

## How to use it
1. Start dragging one or more files.
2. Press **Shift**. The wheel appears.
3. Drop the files on the slice you want.

## Install
1. Open **Releases** on the right side of this page and download `DropWheel-Setup-….exe`.
2. Run the file. If Windows shows "Windows protected your PC", click **More info → Run anyway**. The message appears because the installer has no paid digital signature.
3. Follow the steps, then open the app from the Start menu.

## Updates
Shortly after it starts, the app checks for a newer version and asks: **Update now** or **Later**. This works only once this repository is public, because a private repository cannot be read without an account.

## Making a new version
1. Raise the version number in `dropwheel.pyw` and describe the changes in `RELEASE_NOTES.md`.
2. Push to `main`. GitHub Actions builds the installer, tests it and creates the release.

## License
DropWheel contains PyMuPDF, so it is distributed under the **GNU AGPL v3**. The other components are listed in `NOTICE.txt`.
