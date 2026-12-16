#!/usr/bin/env bash
# ZatLann Studio — secure a fresh Ubuntu/Debian server, then install the app.
#
#   curl -fsSL https://raw.githubusercontent.com/itzS8E1N/zatlann-studio/main/secure-setup.sh | sudo bash
#
# Only harden (no app install), e.g. for the bot server:
#   curl -fsSL https://raw.githubusercontent.com/itzS8E1N/zatlann-studio/main/secure-setup.sh | sudo SKIP_APP=1 bash
#
# What it does:
#   1. Refuses to continue unless root already logs in with an SSH key (so you can't be locked out)
#   2. Turns OFF password login for SSH (keys only) — this is what got the last server hacked
#   3. Firewall: only SSH (22), HTTP (80), HTTPS (443) open
#   4. fail2ban: bans IPs that keep failing SSH logins
#   5. Automatic security updates
#   6. 2 GB swap (Whisper needs memory)
#   7. Installs ZatLann Studio (install.sh)
set -euo pipefail

ok()   { printf '\033[1;32m✅ %s\033[0m\n' "$*"; }
info() { printf '\033[1;36m== %s\033[0m\n' "$*"; }
die()  { printf '\033[1;31m❌ %s\033[0m\n' "$*"; exit 1; }

[ "$(id -u)" -eq 0 ] || die "Run as root:  sudo bash secure-setup.sh"
export DEBIAN_FRONTEND=noninteractive

# ---------------------------------------------------------------- 1) key check
info "1/7 Checking that you log in with an SSH key"
KEYS=/root/.ssh/authorized_keys
if ! [ -s "$KEYS" ] || ! grep -qE '^(ssh-(ed25519|rsa)|ecdsa-sha2-|sk-)' "$KEYS"; then
  die "No SSH key found in $KEYS.
   Turning off passwords now would lock you out, so nothing was changed.
   Create the server again in Hetzner with your SSH key selected (Server → SSH keys), then run this again."
fi
ok "SSH key found ($(grep -cE '^(ssh-|ecdsa-|sk-)' "$KEYS") key(s))"

# ---------------------------------------------------------------- 2) updates
info "2/7 Installing security updates (takes a few minutes)"
apt-get update -y
apt-get -y -o Dpkg::Options::=--force-confold upgrade
apt-get install -y ufw fail2ban unattended-upgrades curl git ca-certificates
dpkg-reconfigure -f noninteractive unattended-upgrades >/dev/null 2>&1 || true
cat > /etc/apt/apt.conf.d/20auto-upgrades <<'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
EOF
ok "Automatic security updates on"

# ---------------------------------------------------------------- 3) SSH keys only
info "3/7 SSH: keys only, no passwords"
mkdir -p /etc/ssh/sshd_config.d
# "00-" sorts before Hetzner/cloud-init's "50-cloud-init.conf", and sshd uses the first value it reads
cat > /etc/ssh/sshd_config.d/00-zatlann-hardening.conf <<'EOF'
PasswordAuthentication no
KbdInteractiveAuthentication no
ChallengeResponseAuthentication no
PermitEmptyPasswords no
PubkeyAuthentication yes
PermitRootLogin prohibit-password
MaxAuthTries 3
LoginGraceTime 30
X11Forwarding no
EOF
# make sure the main file actually reads the drop-in folder
grep -qE '^\s*Include\s+/etc/ssh/sshd_config.d/\*\.conf' /etc/ssh/sshd_config \
  || sed -i '1i Include /etc/ssh/sshd_config.d/*.conf' /etc/ssh/sshd_config
sshd -t || die "SSH config test failed — nothing reloaded. Tell Claude the message above."
systemctl reload ssh 2>/dev/null || systemctl reload sshd 2>/dev/null || systemctl restart ssh
if sshd -T 2>/dev/null | grep -qi '^passwordauthentication no'; then
  ok "Password login is OFF (keys only)"
else
  die "Password login still looks ON. Tell Claude: $(sshd -T | grep -i passwordauthentication)"
fi
# the root password is no longer usable over SSH, but lock it too
passwd -l root >/dev/null 2>&1 || true

# ---------------------------------------------------------------- 4) firewall
info "4/7 Firewall"
ufw --force reset >/dev/null
ufw default deny incoming >/dev/null
ufw default allow outgoing >/dev/null
ufw limit 22/tcp >/dev/null        # SSH, with rate limiting
ufw allow 80/tcp >/dev/null
ufw allow 443/tcp >/dev/null
ufw allow 443/udp >/dev/null
ufw --force enable >/dev/null
ok "Only 22, 80, 443 open"

# ---------------------------------------------------------------- 5) fail2ban
info "5/7 fail2ban"
cat > /etc/fail2ban/jail.d/zatlann.local <<'EOF'
[DEFAULT]
bantime  = 1d
findtime = 10m
maxretry = 4
backend  = systemd

[sshd]
enabled = true
EOF
systemctl enable --now fail2ban >/dev/null 2>&1
systemctl restart fail2ban
ok "fail2ban watching SSH"

# ---------------------------------------------------------------- 6) swap
info "6/7 Swap"
if ! swapon --show | grep -q .; then
  fallocate -l 2G /swapfile 2>/dev/null || dd if=/dev/zero of=/swapfile bs=1M count=2048
  chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
  ok "2 GB swap added"
else
  ok "Swap already there"
fi

# ---------------------------------------------------------------- 7) app
if [ "${SKIP_APP:-0}" = "1" ]; then
  info "7/7 Skipping ZatLann install (SKIP_APP=1)"
else
  info "7/7 Installing ZatLann Studio"
  curl -fsSL https://raw.githubusercontent.com/itzS8E1N/zatlann-studio/main/install.sh | bash
fi

echo
ok "Server secured."
echo "   • SSH: keys only (passwords can't log in any more)"
echo "   • Firewall: 22 / 80 / 443"
echo "   • fail2ban: bad IPs banned for 1 day"
echo "   • Security updates: automatic"
echo
echo "   Keep THIS window open and test in a NEW terminal:  ssh root@$(curl -4 -fsS --max-time 5 https://api.ipify.org 2>/dev/null || hostname -I | awk '{print $1}')"
