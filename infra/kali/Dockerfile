# ---------------------------------------------------------------
# HackStreet CTF - Kali Linux lab image  ("FRESH" state)
# Whatever this file installs/copies IS the fresh state.
# Rebuild with:  docker build -t ctf-kali:fresh docker/kali
# ---------------------------------------------------------------
FROM kalilinux/kali-rolling

ENV DEBIAN_FRONTEND=noninteractive \
    LANG=C.UTF-8

# 1) Desktop + in-browser VNC stack
# 2) Lab tools from the requirements doc (Brute Force, Forensics, Network Traffic)
RUN apt-get update && apt-get install -y --no-install-recommends \
        xfce4 xfce4-terminal dbus-x11 xauth x11-xserver-utils \
        tigervnc-standalone-server novnc websockify \
        sudo procps iproute2 iputils-ping net-tools curl nano less file \
        nmap hydra john sleuthkit wireshark tcpdump \
        kali-defaults kali-themes \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

# Non-root lab user. Passwordless sudo is OPTIONAL (lets students apt/tcpdump);
# delete the sudoers line if your challenges must not have root.
RUN useradd -m -s /bin/bash kali \
    && echo 'kali ALL=(ALL) NOPASSWD:ALL' > /etc/sudoers.d/kali \
    && chmod 0440 /etc/sudoers.d/kali \
    && mkdir -p /tmp/.X11-unix && chmod 1777 /tmp/.X11-unix \
    && ln -sf /usr/share/novnc/vnc.html /usr/share/novnc/index.html

# Challenge content (flags, wordlists, disk images...) -> lands in the fresh home dir
COPY --chown=kali:kali challenges/ /home/kali/challenges/
COPY --chmod=0755 start.sh /usr/local/bin/start.sh

USER kali
WORKDIR /home/kali
EXPOSE 6080
CMD ["/usr/local/bin/start.sh"]
