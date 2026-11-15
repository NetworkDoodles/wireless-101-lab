#!/bin/sh
# Sets a host up when the lab starts (containerlab runs `start <role>` on it).
# The hosts have no management port: eth1 is their only network card, as on a real computer.
set -e
sysctl -qw net.ipv6.conf.all.disable_ipv6=1 net.ipv6.conf.default.disable_ipv6=1 2>/dev/null || true
for a in $(ip -o link show eth1 | grep -o 'altname [^ ]*' | cut -d' ' -f2); do ip link property del dev eth1 altname "$a"; done
ethtool -K eth1 tso off gso off gro off 2>/dev/null || true
ip link set eth1 up
case "$1" in
  web)
    ip addr add 10.10.50.10/24 dev eth1
    ip route add default via 10.10.50.1
    mkdir -p /srv/www
    echo "Hello from web, 10.10.50.10. If you can read this, your wireless client is on the network." > /srv/www/index.html
    nginx
    ;;
esac
