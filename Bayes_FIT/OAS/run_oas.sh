#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
APPIMAGE="$SCRIPT_DIR/OAS-2026-01-28_e005e079b1-x86_64.AppImage"
EXTRACTED_DIR="$SCRIPT_DIR/squashfs-root"
LOCAL_LIBS_DIR="$SCRIPT_DIR/local_libs"
LOADER="$EXTRACTED_DIR/runtime/default/lib64/ld-linux-x86-64.so.2"
BIN="$EXTRACTED_DIR/usr/bin/OAS"

ensure_extracted() {
    if [ -x "$BIN" ] && [ -x "$LOADER" ]; then
        return
    fi

    if [ ! -f "$APPIMAGE" ]; then
        echo "Missing OAS AppImage: $APPIMAGE" >&2
        echo "Restore it from the external BayesFit data package before running simulations." >&2
        exit 1
    fi

    chmod +x "$APPIMAGE"
    (
        cd "$SCRIPT_DIR"
        "$APPIMAGE" --appimage-extract >/dev/null
    )
}

ensure_libomp() {
    mkdir -p "$LOCAL_LIBS_DIR"

    if [ -e "$LOCAL_LIBS_DIR/libomp.so.5" ]; then
        return
    fi

    for candidate in /usr/lib/libomp.so.5 /lib64/libomp.so.5 /usr/lib/libomp.so /lib64/libomp.so; do
        if [ -e "$candidate" ]; then
            ln -sf "$candidate" "$LOCAL_LIBS_DIR/libomp.so.5"
            return
        fi
    done

    echo "Unable to locate libomp.so or libomp.so.5 on this system." >&2
    echo "Install an OpenMP runtime package, then rerun this wrapper." >&2
    exit 1
}

ensure_extracted
ensure_libomp

LIBS="$LOCAL_LIBS_DIR:$EXTRACTED_DIR/lib:/usr/lib:/lib64"
exec "$LOADER" --library-path "$LIBS" "$BIN" "$@"
