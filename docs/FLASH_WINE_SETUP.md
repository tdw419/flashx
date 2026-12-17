# FLASH_WINE_SETUP.md — reference environment receipt (PROJECT-SPECIFIC)

Receipt of symptom->fix chains for standing up Macromedia Flash MX under
Wine. Local troubleshooting evidence, not universal fixes. Label applies
to every entry below.

## Environment

- Wine prefix: shared `wine-dwmx` prefix (the one Dreamweaver MX uses).
- Flash MX installed to `Program Files/Macromedia/Flash MX/` in that
  prefix (Flash.exe present; ships Players/, Lessons/, Samples/,
  Tutorials/, License.htm).
- Display :1, virtual desktop named FLASH at 1200x800 logical (2x HiDPI
  scale -> captures come out 2560x1600).

## Launch command shape

```
WINEPREFIX=<prefix> DISPLAY=:1 \
  wine explorer /desktop=FLASH,1200x800 'C:\Program Files\Macromedia\Flash MX\Flash.exe'
```

Window lands as a child of the "FLASH - Wine desktop" managed window; the
app window itself is titled "Macromedia Flash MX - [Untitled-1]".

## Install-phase symptoms (from the 2026-12-17 installer session)

1. `wine: could not open working directory` + empty virtual desktop ->
   InstallShield installer staged spaceless under `drive_c/mxsetup/`
   (`flash_mx_installer.exe`); wine cannot cd into a source dir whose name
   contains a space, and the exe then silently never starts.
2. `dosdevices/d::` (raw block device) re-appears before every Macromedia
   installer run -> delete it before each run; wineboot recreates it.
3. Serial screen: Next stays gray until the serial validates; the wizard
   checks the PRODUCT PREFIX of the serial (Dreamweaver's DWW600 prefix is
   rejected by Flash's installer). Acceptance test = dark-pixel count in
   the Next button box (<100 luma = enabled).
4. Wine edit controls double text when typing into filled fields (their
   selection does not replace); clear = triple-click + ~25 BackSpace with
   --clearmodifiers, verify field empty by dark-pixel count before
   proceeding.

## Runtime quirks (observation session, same day)

- App boots straight to an empty document "Untitled-1" — no modal
  blocking; the document settings (550x400 px, 12 fps, Flash Player 6
  publish target) are visible in the bottom Properties inspector.
- benign log noise in the wine console (display-settings init warnings)
  does not block the app.

## Capture toolchain

- Window enumeration: wmctrl -l; identify by owner process before capture.
- Activate before capture: `wmctrl -i -a <winid>` (xwd on an obscured
  window grabs the region BEHIND it).
- Capture: `xwd -id <winid>` -> ImageMagick convert -> PNG.
- Text: vision_analyze when its backend is up; otherwise tesseract with
  preprocessing (crop region, 3-4x LANCZOS upscale, binarize; INVERT for
  light-on-dark panel title bars; psm 11 for sparse panel text).
