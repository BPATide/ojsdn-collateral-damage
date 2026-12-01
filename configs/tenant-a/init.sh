#!/bin/sh
ip addr add 192.168.10.100/24 dev eth1
ip route add default via 192.168.10.1

# Background service 1: Tenant A HTTP Health Service (port 8080)
while true; do
  echo -e "HTTP/1.1 200 OK\r\nContent-Length: 13\r\n\r\nTenant-A-OK" | nc -l -p 8080 -q 1
done &

# Background service 2: Tenant A UDP Echo Service (port 5000)
nc -u -l -p 5000 &

exec tail -f /dev/null
