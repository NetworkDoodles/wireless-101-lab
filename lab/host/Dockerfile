# The lab's web server: a small Linux computer with nginx and the everyday network tools.
FROM alpine:3.22
RUN apk add --no-cache bash iproute2 iputils traceroute curl nginx ethtool \
 && echo 'PS1="\h:\w# "' > /root/.bashrc
COPY nginx.conf /etc/nginx/nginx.conf
COPY start.sh /usr/local/bin/start
CMD ["sleep", "infinity"]
