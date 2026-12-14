#!/bin/bash
# Ikkinchi (host-only) tarmoq kartasi: 192.168.56.10/24 — faqat shu Windows kompyuteri bilan VM o'rtasidagi
# boshqaruv kanali (LAN dagi IP to'qnashuvlariga bog'liq emas). Shlyuz yo'q, internet faqat enp0s3 orqali.
set -euo pipefail
NIC=$(ls /sys/class/net | grep -v -e lo -e enp0s3 | head -n1)
[ -n "$NIC" ] || { echo "ikkinchi tarmoq kartasi topilmadi"; exit 1; }
cat > /etc/netplan/60-hostonly.yaml <<EOF
network:
  version: 2
  ethernets:
    $NIC:
      dhcp4: false
      dhcp6: false
      addresses: [192.168.56.10/24]
EOF
chmod 600 /etc/netplan/60-hostonly.yaml
netplan apply
sleep 2
ip -br addr show "$NIC"
