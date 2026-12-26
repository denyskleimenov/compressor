<img src="assets/icon.svg" width="64" height="64" alt="">

# Compressor for macOS

Shrink PDFs and images directly in Finder. Choose a maximum file size for an upload, or compress in one click without resizing. Your original stays untouched.

<img src="assets/quick-actions.png" width="452" alt="Finder’s Quick Actions menu showing Compress Automatically and Compress to Size…">

**Compression runs locally.** No account, uploads, or network connection are needed after installation. If you keep files in iCloud Drive, Dropbox, or another synced folder, that service may still sync both copies.

## Install

You’ll need a Mac and Python 3.15. The installer uses Automator and downloads pinned Python dependencies into a dedicated environment for your user account.

1. Install [Python 3.15 for macOS](https://www.python.org/downloads/macos/) if you don’t already have it.
2. [Download Compressor as a ZIP](https://github.com/denyskleimenov/compressor/archive/refs/heads/main.zip) and unzip it in Downloads.
3. Open **Terminal** and run the following commands.

```sh
cd ~/Downloads/compressor-main
python3.15 install.py
```

If you moved the folder, type `cd ` in Terminal, drag the extracted folder into the window, and press Return before running the installer. You can delete the downloaded folder afterward. Keep Python installed.

## Use it in Finder

Select one or more files, right-click, and open **Quick Actions** or **Services**.

| Action | When to use it |
| --- | --- |
| **Compress Automatically** | You want a smaller copy at the original resolution. |
| **Compress to Size…** | You have an upload limit. Enter `3` for under 3 MB or `1.5` for under 1.5 MB. The limit applies to each file separately. |

Look beside the original for `Application compressed.pdf`. Repeating the action creates `Application compressed 2.pdf` and so on. If the actions are missing, check **Finder → Services** with a supported file selected. Try relaunching Finder after installation.

## Quality and limits

- **PDFs** retain text and vector graphics. For a size target, Compressor first tries lossless repacking, then adjusts JPEG quality on eligible RGB and grayscale scans. It reduces resolution only if needed. Encrypted PDFs and detected digital signatures are skipped.
- **Images** can be JPEG, PNG, HEIC, HEIF, WebP, or TIFF. Opaque images may become JPEGs. Transparent PNGs receive lossless optimization only. Some color modes and multi-frame images are unsupported. Metadata may be removed.
- **Size targets are best effort.** One MB means 1,000,000 bytes. If the target is unreachable, Compressor alerts you and keeps the smallest result it found if it beats the original. Review small print and fine details before submitting a lossy copy.
- **Storage** must support hard links. If saving fails on a network share or external drive, try a local APFS folder.

## Update or uninstall

To update, download the latest version and rerun the installer. This also refreshes the Finder actions.

To uninstall, use **Finder → Go → Go to Folder** (Shift-Command-G) to locate and move these items to the Trash.

- `~/Library/Services/Compress Automatically.workflow`
- `~/Library/Services/Compress to Size….workflow`
- `~/Library/Application Support/LocalCompressor`

## Development

From the repository root, create an isolated environment and run the tests. The tests generate synthetic files locally.

```sh
python3.15 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest -v
```

You can also run the compressor directly without installing the Finder actions.

```sh
.venv/bin/python compress.py --mb 3 "Application.pdf"
.venv/bin/python compress.py "Photo.jpg"
```

## License

[MIT](LICENSE)
