#!/bin/bash
# Build a standalone macOS app:  dist/Shorts Video Maker.app  (+ a .dmg)
#
# Usage:  ./build_macos.sh
#
# Optional environment variables:
#   PYTHON             Python 3.9+ to build with (default: python3)
#   CODESIGN_IDENTITY  "Developer ID Application: Name (TEAMID)". Without it the
#                      app is ad-hoc signed: it runs on this Mac, but other Macs
#                      show a Gatekeeper warning (see README).
#   NOTARY_PROFILE     notarytool keychain profile (xcrun notarytool
#                      store-credentials). Requires CODESIGN_IDENTITY. Notarized
#                      apps open on other Macs without any warning.
#   SKIP_TESTS=1       skip the test suite
set -euo pipefail
cd "$(dirname "$0")"

APP_NAME="Shorts Video Maker"
APP="dist/$APP_NAME.app"
VERSION=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' shorts_gui/__init__.py)
DMG="dist/ShortsVideoMaker-$VERSION-macOS-$(uname -m).dmg"

fail() { echo; echo "Build FAILED: $*" >&2; exit 1; }

[[ "$(uname)" == "Darwin" ]] || fail "run this on macOS"
if [[ "$(uname -m)" != "arm64" ]]; then
    echo "WARNING: Intel Mac. Recent PyTorch releases ship no Intel macOS wheels;"
    echo "         the build may fail or fall back to an old torch version."
fi
if [[ -n "${NOTARY_PROFILE:-}" && -z "${CODESIGN_IDENTITY:-}" ]]; then
    fail "NOTARY_PROFILE needs CODESIGN_IDENTITY (notarization requires a Developer ID)"
fi

# --- 1. build environment ---------------------------------------------------
PYTHON=${PYTHON:-python3}
if [[ ! -x .venv-build/bin/python ]]; then
    "$PYTHON" -m venv .venv-build || fail "could not create a virtual environment"
fi
PY=.venv-build/bin/python
# pyenv/source-built Pythons sometimes lack optional stdlib modules (built
# without xz, openssl...). torchvision needs lzma: without it PyInstaller
# silently drops torchvision and detection fails in the app.
"$PY" -c "import lzma, bz2, ssl, sqlite3, ctypes" 2>/dev/null || fail \
    "$("$PY" -V) lacks lzma/bz2/ssl/sqlite3 support. Use the python.org or Homebrew
    Python (e.g. PYTHON=/opt/homebrew/bin/python3.12 ./build_macos.sh), or for pyenv:
    brew install xz openssl readline sqlite && pyenv install --force <version>,
    then delete gui/.venv-build and run again."
"$PY" -m pip install --upgrade pip
"$PY" -m pip install -r requirements-dev.txt   # macOS torch wheels include MPS (Apple GPU)
"$PY" -c "import torchvision.ops" || fail "torchvision does not import (see above)"

# --- 2. tests -----------------------------------------------------------------
if [[ "${SKIP_TESTS:-0}" != "1" ]]; then
    QT_QPA_PLATFORM=offscreen "$PY" -m pytest -q || fail "tests"
fi

# --- 3. bundle (PyInstaller signs every binary and the .app) ---------------------
rm -rf "$APP" "$DMG"
"$PY" -m PyInstaller --noconfirm --clean shorts_video_maker.spec || fail "PyInstaller"
[[ -d "$APP" ]] || fail "$APP was not created"
codesign --verify --deep --strict "$APP" || fail "code signature is invalid"

# --- 4. self-test inside the bundle (model, tracker, YOLO, ffmpeg) -------------
# Clean PATH: the bundled ffmpeg must be used, not a Homebrew one.
SELFTEST_DIR=$(mktemp -d)
env -i HOME="$HOME" PATH=/usr/bin:/bin SHORTS_APP_DATA="$SELFTEST_DIR" \
    "$APP/Contents/MacOS/ShortsVideoMaker" --self-test || fail "self-test"
rm -rf "$SELFTEST_DIR"

# --- 5. notarization (optional) -----------------------------------------------
if [[ -n "${NOTARY_PROFILE:-}" ]]; then
    ZIP="dist/notarize.zip"
    ditto -c -k --keepParent "$APP" "$ZIP"
    xcrun notarytool submit "$ZIP" --keychain-profile "$NOTARY_PROFILE" --wait \
        || fail "notarization"
    rm -f "$ZIP"
    xcrun stapler staple "$APP" || fail "stapling"
fi

# --- 6. disk image ---------------------------------------------------------------
STAGE=$(mktemp -d)
ditto "$APP" "$STAGE/$APP_NAME.app"
ln -s /Applications "$STAGE/Applications"
hdiutil create -volname "$APP_NAME" -srcfolder "$STAGE" -ov -format UDZO "$DMG" \
    >/dev/null || fail "hdiutil"
rm -rf "$STAGE"
if [[ -n "${CODESIGN_IDENTITY:-}" ]]; then
    codesign --sign "$CODESIGN_IDENTITY" --timestamp "$DMG"
    if [[ -n "${NOTARY_PROFILE:-}" ]]; then
        xcrun notarytool submit "$DMG" --keychain-profile "$NOTARY_PROFILE" --wait \
            && xcrun stapler staple "$DMG"
    fi
fi

echo
echo "Build finished:"
echo "  $APP"
echo "  $DMG  ($(du -h "$DMG" | cut -f1))"
if [[ -z "${CODESIGN_IDENTITY:-}" ]]; then
    echo "Ad-hoc signed: on other Macs, open it once via System Settings >"
    echo "Privacy & Security > 'Open Anyway' (see README)."
fi
