FROM debian:bookworm-slim
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends openssh-server \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /run/sshd \
    && ssh-keygen -A \
    && sed -i 's/^#\?PermitRootLogin.*/PermitRootLogin no/' /etc/ssh/sshd_config \
    && sed -i 's/^#\?PasswordAuthentication.*/PasswordAuthentication yes/' /etc/ssh/sshd_config \
    && useradd -m -s /bin/bash jdoe   && echo 'jdoe:starfish'     | chpasswd \
    && useradd -m -s /bin/bash asmith && echo 'asmith:winter2025' | chpasswd \
    && useradd -m -s /bin/bash rhelms && echo 'rhelms:copper44'   | chpasswd
EXPOSE 22
CMD ["/usr/sbin/sshd", "-D", "-e"]
