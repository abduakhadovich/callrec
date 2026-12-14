#!/bin/bash
# Serverning LAN IP manzilini almashtiradi (enp0s3). Ishlatish: sudo bash set-lan-ip.sh 192.168.0.250
#  1) manzil bo'shligini ARP (arping -D) bilan tekshiradi — band bo'lsa to'xtaydi
#  2) netplan'dagi manzilni almashtiradi (eski fayl zaxiralanadi)
#  3) HTTPS sertifikatini yangi IP bilan qayta yaratadi (eski sertifikat zaxiralanadi)
#  4) IP to'qnashuvini har 5 daqiqada tekshiradigan timer o'rnatadi (callrec-ipcheck)
# Boshqaruv kanali 192.168.56.10 (enp0s8) o'zgarmaydi — shu orqali ishga tushiring.
set -euo pipefail
NEW=${1:?yangi IP kerak}
NIC=enp0s3
PLAN=/etc/netplan/50-cloud-init.yaml
command -v arping >/dev/null || DEBIAN_FRONTEND=noninteractive apt-get install -y -q iputils-arping >/dev/null

if arping -D -q -I $NIC -c 3 -w 4 "$NEW"; then echo "ARP: $NEW bo'sh"; else echo "XATO: $NEW band (ARP javob berdi)"; exit 1; fi

OLD=$(grep -oP '^\s*-\s*"?\K[0-9.]+(?=/24)' $PLAN | head -n1)
cp -a $PLAN "$PLAN.bak-$(date +%F_%H%M%S)"
mv /etc/netplan/50-cloud-init.yaml.bak-* /root/ 2>/dev/null || true   # netplan .bak fayllarni o'qimasin
sed -i "s#\"\?$OLD/24\"\?#\"$NEW/24\"#" $PLAN
chmod 600 $PLAN

D=/etc/ssl/callrec
install -d -m 700 /root/callrec-cert-old
cp -a $D/callrec.crt $D/callrec.key /root/callrec-cert-old/ 2>/dev/null || true
openssl req -x509 -newkey rsa:2048 -sha256 -days 3650 -nodes -keyout $D/callrec.key -out $D/callrec.crt \
  -subj "/CN=callrec-server" -addext "subjectAltName=IP:$NEW,IP:192.168.56.10,DNS:callrec-server" 2>/dev/null
chmod 600 $D/callrec.key
echo "$NEW" > /etc/callrec-lan-ip

cat > /usr/local/sbin/callrec-ipcheck <<'EOF'
#!/bin/bash
# LAN dagi boshqa qurilma bizning IP ni ishlatyaptimi? (ARP DAD). Topilsa jurnalga xato yoziladi.
IP=$(cat /etc/callrec-lan-ip)
if ! arping -D -q -I enp0s3 -c 2 -w 3 "$IP"; then
  echo "IP_CONFLICT: $IP manzilini boshqa qurilma ham ishlatyapti: $(arping -I enp0s3 -c 1 -w 2 "$IP" 2>/dev/null | grep -oE '\[[0-9A-Fa-f:]{17}\]' | head -n1)" | systemd-cat -t callrec-ipcheck -p err
fi
EOF
chmod 755 /usr/local/sbin/callrec-ipcheck
cat > /etc/systemd/system/callrec-ipcheck.service <<'EOF'
[Unit]
Description=CallRec LAN IP to'qnashuvini tekshirish
[Service]
Type=oneshot
ExecStart=/usr/local/sbin/callrec-ipcheck
EOF
cat > /etc/systemd/system/callrec-ipcheck.timer <<'EOF'
[Unit]
Description=CallRec LAN IP to'qnashuvi tekshiruvi (har 5 daqiqa)
[Timer]
OnBootSec=1min
OnUnitActiveSec=5min
[Install]
WantedBy=timers.target
EOF
systemctl daemon-reload

netplan apply
sleep 3
arping -U -q -I $NIC -c 3 "$NEW" || true   # tarmoqqa yangi manzilni e'lon qilish (gratuitous ARP)
systemctl enable --now callrec-ipcheck.timer >/dev/null
systemctl reload nginx
ip -br -4 addr show $NIC
ip route | grep default
openssl x509 -in $D/callrec.crt -noout -ext subjectAltName | tail -n1
echo "SET-LAN-IP-FINISHED: $OLD -> $NEW"
