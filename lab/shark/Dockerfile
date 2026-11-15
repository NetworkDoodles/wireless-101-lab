# tshark and tcpdump for the lab: Wireshark's command-line twin, the same dissectors as the desktop app.
# Alpine 3.23 ships tshark 4.6 (the dev container's Debian has only 4.0). plugins/capeos-air.lua decodes the
# lab's air link (802.11 frames inside Ethernet) as 802.11.
FROM alpine:3.23
RUN apk add --no-cache tshark tcpdump
COPY plugins/capeos-air.lua /usr/share/wireshark/capeos-air.lua
ENV HOME=/tmp
ENTRYPOINT ["tshark", "-X", "lua_script:/usr/share/wireshark/capeos-air.lua"]
