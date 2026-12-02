#!/bin/bash
# Starts the Kali desktop and exposes it ONLY through noVNC on port 6080.
# The raw VNC server listens on 127.0.0.1 inside the container, so nothing
# else on the lab network can talk to it directly.
set -e
export USER=kali HOME=/home/kali DISPLAY=:1

# A container that was stopped ("Save & leave") keeps /tmp, so clear stale X locks.
rm -f /tmp/.X1-lock /tmp/.X11-unix/X1

# X server + VNC in one binary. No VNC password: access control is done by the
# gateway (nginx auth_request -> Flask), and this port is bound to localhost only.
Xtigervnc :1 -geometry 1280x800 -depth 24 \
    -interface 127.0.0.1 -rfbport 5901 -SecurityTypes None \
    -AlwaysShared -desktop "Kali Lab" &

# wait for X
for i in $(seq 1 50); do [ -e /tmp/.X11-unix/X1 ] && break; sleep 0.2; done

dbus-launch --exit-with-session startxfce4 >/tmp/xfce.log 2>&1 &

# noVNC web client + websocket bridge (foreground = keeps container alive)
exec websockify --web /usr/share/novnc 6080 127.0.0.1:5901
