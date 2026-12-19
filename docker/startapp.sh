#!/bin/sh
# Started by jlesage/baseimage-gui as the unprivileged "app" user.

export PYTHONUNBUFFERED=1
export PYTHONUTF8=1

# Keep big temporary files (WAV intermediates, frame caches) on the /work
# volume when it is mounted, instead of in the container's writable layer.
if [ -d /work ] && [ -w /work ]; then
    export TMPDIR=/work
fi

# Tk file dialogs open in the working directory: start in the media folder.
cd /storage 2>/dev/null || cd /config

exec /opt/venv/bin/python /opt/avsync/AVSync_GUI.py
