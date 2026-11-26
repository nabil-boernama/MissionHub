#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
BUILD_DIR="$BACKEND_DIR/build/lambda"
DIST_DIR="$ROOT_DIR/dist"

ZIP_FILE="$DIST_DIR/missionhub-lambda.zip"
REQUIREMENTS_FILE="$BACKEND_DIR/build/requirements-lambda.txt"

echo "=================================="
echo "MissionHub Lambda Build"
echo "=================================="

echo "[1/5] Preparing build directories..."

rm -rf "$BUILD_DIR"

mkdir -p "$BUILD_DIR"
mkdir -p "$DIST_DIR"

cd "$BACKEND_DIR"

echo "[2/5] Exporting production dependencies..."

uv export \
    --locked \
    --no-dev \
    --no-emit-project \
    --format requirements-txt \
    --output-file "$REQUIREMENTS_FILE"

echo "[3/5] Installing Lambda-compatible dependencies..."

uv pip install \
    --python-version 3.12 \
    --python-platform x86_64-manylinux_2_28 \
    --only-binary :all: \
    --require-hashes \
    --target "$BUILD_DIR" \
    -r "$REQUIREMENTS_FILE"

echo "[4/5] Copying application source..."

cp -r "$BACKEND_DIR/app" "$BUILD_DIR/app"

find "$BUILD_DIR" -type d \
    -name "__pycache__" \
    -prune -exec rm -rf {} +

find "$BUILD_DIR" -type f \
    -name "*.pyc" \
    -delete

echo "[5/5] Creating deployment archive..."

python3 - "$BUILD_DIR" "$ZIP_FILE" <<'PY'
import shutil
import sys
from pathlib import Path

build_dir = Path(sys.argv[1])
zip_file = Path(sys.argv[2])

shutil.make_archive(
    str(zip_file.with_suffix("")),
    "zip",
    root_dir=build_dir,
)
PY

echo "=================================="
echo "Build completed successfully!"
echo "=================================="

ls -lh "$ZIP_FILE"
du -sh "$BUILD_DIR"
