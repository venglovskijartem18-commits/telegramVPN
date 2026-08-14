#!/bin/bash
# WireGuard server setup script for VPS
set -euo pipefail

WG_INTERFACE="${WG_INTERFACE:-wg0}"
WG_PORT="${WG_PORT:-51820}"
WG_NETWORK="${WG_NETWORK:-10.8.0.0/24}"

echo "=== TelegramVPN WireGuard Setup ==="

if ! command -v wg &>/dev/null; then
    apt-get update && apt-get install -y wireguard iptables
fi

mkdir -p /etc/wireguard
chmod 700 /etc/wireguard

if [ ! -f /etc/wireguard/${WG_INTERFACE}.conf ]; then
    PRIVATE_KEY=$(wg genkey)
    PUBLIC_KEY=$(echo "$PRIVATE_KEY" | wg pubkey)

    cat > /etc/wireguard/${WG_INTERFACE}.conf <<EOF
[Interface]
Address = $(echo $WG_NETWORK | sed 's/0\//1\//') 
ListenPort = ${WG_PORT}
PrivateKey = ${PRIVATE_KEY}
PostUp = iptables -A FORWARD -i %i -j ACCEPT; iptables -t nat -A POSTROUTING -o eth0 -j MASQUERADE
PostDown = iptables -D FORWARD -i %i -j ACCEPT; iptables -t nat -D POSTROUTING -o eth0 -j MASQUERADE

EOF

    echo "Public Key: ${PUBLIC_KEY}"
    echo "Add to .env: WG_SERVER_PUBLIC_KEY=${PUBLIC_KEY}"
    echo "Add to .env: WG_SERVER_PRIVATE_KEY=${PRIVATE_KEY}"
fi

echo "net.ipv4.ip_forward=1" >> /etc/sysctl.conf
sysctl -p

systemctl enable wg-quick@${WG_INTERFACE}
systemctl start wg-quick@${WG_INTERFACE}

echo "WireGuard is running on port ${WG_PORT}"
