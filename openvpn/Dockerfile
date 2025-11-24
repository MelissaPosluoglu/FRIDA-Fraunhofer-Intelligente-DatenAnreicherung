# Use a lightweight base image
FROM ubuntu:24.04

# Install OpenVPN
RUN apt-get update && apt-get install -y --no-install-recommends openvpn iproute2 && rm -rf /var/lib/apt/lists/*

# Copy the configuration and credentials
COPY ca.crt /etc/openvpn/
COPY CG_Germany.conf /etc/openvpn/
COPY client.crt /etc/openvpn/
COPY client.key /etc/openvpn/
COPY user.txt /etc/openvpn/
COPY update-resolv-conf /etc/openvpn/

# Set file permissions for the credentials file
RUN chmod 600 /etc/openvpn/user.txt
RUN chmod +x /etc/openvpn/update-resolv-conf
RUN chmod 600 /etc/openvpn/client.key

# Start the OpenVPN client
CMD ["openvpn", "--config", "/etc/openvpn/CG_Germany.conf"]