#!/bin/sh
# Started by jlesage/baseimage-gui as the unprivileged "app" user.

export PYTHONUNBUFFERED=1
export PYTHONUTF8=1

# The base image defaults to LANG=en_US.UTF-8, a locale that is not generated
# here. mkvmerge (C++) aborts on an unknown locale, so use the built-in one.
export LANG=C.UTF-8
unset LC_ALL LANGUAGE

# Keep big temporary files (WAV intermediates, frame caches) on the /work
# volume when it is mounted, instead of in the container's writable layer.
if [ -d /work ] && [ -w /work ]; then
    export TMPDIR=/work
fi

# Tk file dialogs open in the working directory: start in the media folder.
cd /storage 2>/dev/null || cd /config

exec /opt/venv/bin/python /opt/avsync/AVSync_GUI.py
