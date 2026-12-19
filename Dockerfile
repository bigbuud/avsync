# syntax=docker/dockerfile:1
#
# AVSync with a browser-based GUI (noVNC) for the Synology NAS.
# The upstream Tkinter GUI runs unchanged inside a virtual X display that
# jlesage/baseimage-gui exposes as a web page on port 5800.
#
# Change BASE_IMAGE to pin another jlesage/baseimage-gui tag if needed,
# e.g. jlesage/baseimage-gui:debian-12-v4 or ...:ubuntu-22.04-v4
ARG BASE_IMAGE=jlesage/baseimage-gui:ubuntu-24.04-v4
FROM ${BASE_IMAGE}

LABEL org.opencontainers.image.title="AVSync (web GUI)" \
      org.opencontainers.image.description="AVSync audio/video synchronization engine with a noVNC web GUI" \
      org.opencontainers.image.source="https://github.com/bigbuud/avsync" \
      org.opencontainers.image.licenses="MIT"

# System packages:
#  - python3-tk        : Tkinter, used by AVSync_GUI.py
#  - ffmpeg            : engine dependency (must be built with libsoxr, checked below)
#  - mkvtoolnix        : mkvmerge, optional but preferred for MKV output
#  - fonts-dejavu-core : fallback font for Tk
#  - fonts-inter       : modern UI font used by the themed launcher
RUN add-pkg python3 python3-venv python3-tk ffmpeg mkvtoolnix fonts-dejavu-core fonts-inter

# Python environment. opencv-python is swapped for the headless build: the
# engine never opens OpenCV windows, so no libGL/X11 libraries are needed.
COPY requirements.txt /tmp/requirements.txt
RUN python3 -m venv /opt/venv \
 && sed -E 's/^opencv-python([<>=!~].*)?$/opencv-python-headless\1/' /tmp/requirements.txt > /tmp/requirements.docker.txt \
 && grep -q '^opencv-python-headless' /tmp/requirements.docker.txt \
 && /opt/venv/bin/pip install --no-cache-dir -r /tmp/requirements.docker.txt sv-ttk \
 && rm -f /tmp/requirements.txt /tmp/requirements.docker.txt

# Application code
COPY AVSync.py AVSync_GUI.py AVSync_batch.py /opt/avsync/
# launch_gui.py starts the unmodified upstream GUI with a modern theme (sv-ttk)
COPY docker/launch_gui.py docker/progress_ui.py /opt/avsync/
COPY docker/startapp.sh /startapp.sh

# - The GUI stores its settings next to AVSync_GUI.py; point that file at /config
#   so settings survive container updates.
# - /work is the scratch area (TMPDIR) for large intermediate WAV/frame files.
RUN chmod +x /startapp.sh \
 && ln -s /config/avsync_gui_settings.json /opt/avsync/avsync_gui_settings.json \
 && mkdir -p /work && chmod 1777 /work \
 && set-cont-env APP_NAME "AVSync"

# Build-time sanity checks: fail the build instead of failing on the NAS.
RUN /opt/venv/bin/python -m py_compile /opt/avsync/AVSync.py /opt/avsync/AVSync_GUI.py /opt/avsync/AVSync_batch.py /opt/avsync/launch_gui.py /opt/avsync/progress_ui.py \
 && /opt/venv/bin/python -c "import cv2, numpy, scipy, tqdm, PIL, imagehash, tkinter, sv_ttk; print('python deps OK, opencv', cv2.__version__)" \
 && fc-list | grep -qi 'Inter' \
 && ffmpeg -hide_banner -buildconf | grep -q -- '--enable-libsoxr' \
 && ffprobe -version | head -1 \
 && LANG=C.UTF-8 mkvmerge --version

# Web GUI (HTTP). VNC on 5900 is available too but not needed.
EXPOSE 5800
