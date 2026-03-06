#!/usr/bin/env bash
set -euo pipefail

# Resolve project root (this script's directory)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Ensure PyInstaller is available (and project deps if needed)
python3 -m pip install --user pyinstaller >/dev/null
# Optional: install runtime deps for a clean environment
# python3 -m pip install --user -r requirements.txt >/dev/null

# Output directories under KayıtApp/
OUT_DIR="$SCRIPT_DIR/KayıtApp"
BUILD_DIR="$OUT_DIR/build"
SPEC_DIR="$OUT_DIR"
mkdir -p "$BUILD_DIR"

# Clean previous build artifacts (optional)
rm -rf "$BUILD_DIR" "$OUT_DIR/KayitApp" "$SPEC_DIR/KayitApp.spec" || true
mkdir -p "$BUILD_DIR"

# Build single-file, windowed (no console) binary
pyinstaller \
  --name KayitApp \
  --onefile \
  --noconsole \
  --distpath "$OUT_DIR" \
  --workpath "$BUILD_DIR" \
  --specpath "$SPEC_DIR" \
  "$SCRIPT_DIR/main.py"

# Show result
echo "Build completed. Binary at: $OUT_DIR/KayitApp"
