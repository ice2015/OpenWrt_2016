# NX30 Pro 24.10 — LUCI 源码目录清单

核查日期：2026-12-08；锁定 commit：`cc142cd196d425d9f14f9c18f072913730b642ce`。

这是 feed 中可供选择的源码配方/组件目录，不是已选择安装的固件 manifest，也不保证全部可为 NX30 Pro 编译。
一个 Makefile 可能生成多个二进制包，中文翻译也可能自动生成，因此目录数量不等于 OPKG 包数量。

依据：GitHub Git Trees API，先读取锁定 commit 根树，再读取六个组件分类的非递归子树；不包含自动生成的翻译包。

总目录数：**232**。

| 分类 | 数量 |
|---|---:|
| applications | 167 |
| collections | 6 |
| libs | 15 |
| modules | 11 |
| protocols | 28 |
| themes | 5 |

## applications

```text
luci-app-3cat
luci-app-3ginfo-lite
luci-app-acl
luci-app-acme
luci-app-adblock
luci-app-adblock-fast
luci-app-advanced-reboot
luci-app-airplay2
luci-app-amule
luci-app-antiblock
luci-app-apinger
luci-app-appfilter
luci-app-argon-config
luci-app-aria2
luci-app-arpbind
luci-app-attendedsysupgrade
luci-app-autoreboot
luci-app-babeld
luci-app-banip
luci-app-bcp38
luci-app-bitsrunlogin-go
luci-app-bmx7
luci-app-cd8021x
luci-app-chrony
luci-app-cifs-mount
luci-app-clamav
luci-app-cloudflared
luci-app-commands
luci-app-coovachilli
luci-app-cpufreq
luci-app-cpulimit
luci-app-crowdsec-firewall-bouncer
luci-app-cshark
luci-app-dae
luci-app-daed
luci-app-dawn
luci-app-dcwapd
luci-app-ddns
luci-app-ddns-go
luci-app-diskman
luci-app-docker
luci-app-dockerman
luci-app-dufs
luci-app-dump1090
luci-app-dynapoint
luci-app-email
luci-app-eoip
luci-app-eqos
luci-app-example
luci-app-filebrowser
luci-app-filebrowser-go
luci-app-filemanager
luci-app-firewall
luci-app-frpc
luci-app-frps
luci-app-fwknopd
luci-app-gost
luci-app-haproxy-tcp
luci-app-hd-idle
luci-app-homeproxy
luci-app-https-dns-proxy
luci-app-ipsec-vpnd
luci-app-irqbalance
luci-app-k3screenctrl
luci-app-keepalived
luci-app-ksmbd
luci-app-ledtrig-rssi
luci-app-ledtrig-switch
luci-app-ledtrig-usbport
luci-app-libreswan
luci-app-lldpd
luci-app-lorawan-basicstation
luci-app-ltqtapi
luci-app-lxc
luci-app-microsocks
luci-app-minidlna
luci-app-mjpg-streamer
luci-app-modemband
luci-app-mosquitto
luci-app-msd_lite
luci-app-music-remote-center
luci-app-mwan3
luci-app-n2n
luci-app-natmap
luci-app-netdata
luci-app-nextdns
luci-app-nfs
luci-app-nft-qos
luci-app-ngrokc
luci-app-njitclient
luci-app-nlbwmon
luci-app-nps
luci-app-nut
luci-app-ocserv
luci-app-oled
luci-app-olsr
luci-app-olsr-services
luci-app-olsr-viz
luci-app-omcproxy
luci-app-openclash
luci-app-openlist
luci-app-openvpn
luci-app-openvpn-server
luci-app-openwisp
luci-app-oscam
luci-app-p910nd
luci-app-package-manager
luci-app-pagekitec
luci-app-passwall
luci-app-pbr
luci-app-pppoe-relay
luci-app-pppoe-server
luci-app-privoxy
luci-app-ps3netsrv
luci-app-qbittorrent
luci-app-qos
luci-app-radicale3
luci-app-ramfree
luci-app-rclone
luci-app-rp-pppoe-server
luci-app-rtp2httpd
luci-app-rustdesk-server
luci-app-samba4
luci-app-scutclient
luci-app-ser2net
luci-app-siitwizard
luci-app-smartdns
luci-app-sms-tool-js
luci-app-snmpd
luci-app-softether
luci-app-softethervpn
luci-app-splash
luci-app-spotifyd
luci-app-sqm
luci-app-squid
luci-app-sshtunnel
luci-app-statistics
luci-app-strongswan-swanctl
luci-app-syncdial
luci-app-syncthing
luci-app-sysuh3c
luci-app-timewol
luci-app-tinyproxy
luci-app-tor
luci-app-transmission
luci-app-travelmate
luci-app-ttyd
luci-app-ua2f
luci-app-udpxy
luci-app-uhttpd
luci-app-unblockneteasemusic
luci-app-unbound
luci-app-upnp
luci-app-usb-printer
luci-app-usteer
luci-app-v2raya
luci-app-vlmcsd
luci-app-vnstat2
luci-app-vsftpd
luci-app-watchcat
luci-app-wechatpush
luci-app-wifischedule
luci-app-wol
luci-app-xfrpc
luci-app-xinetd
luci-app-xlnetacc
luci-app-zerotier
```

## collections

```text
luci
luci-lib-docker
luci-light
luci-nginx
luci-ssl
luci-ssl-openssl
```

## libs

```text
luci-lib-base
luci-lib-chartjs
luci-lib-httpclient
luci-lib-httpprotoutils
luci-lib-ip
luci-lib-ipkg
luci-lib-iptparser
luci-lib-json
luci-lib-jsonc
luci-lib-nixio
luci-lib-px5g
luci-lib-uqr
rpcd-mod-luci
rpcd-mod-rad3-enc
rpcd-mod-rrdns
```

## modules

```text
luci-base
luci-compat
luci-lua-runtime
luci-mod-admin-full
luci-mod-battstatus
luci-mod-dashboard
luci-mod-dsl
luci-mod-network
luci-mod-rpc
luci-mod-status
luci-mod-system
```

## protocols

```text
luci-proto-3g
luci-proto-autoip
luci-proto-batman-adv
luci-proto-external
luci-proto-gre
luci-proto-hnet
luci-proto-ipip
luci-proto-ipv6
luci-proto-mbim
luci-proto-minieap
luci-proto-modemmanager
luci-proto-ncm
luci-proto-nebula
luci-proto-openconnect
luci-proto-openfortivpn
luci-proto-ppp
luci-proto-pppossh
luci-proto-qmi
luci-proto-quectel
luci-proto-relay
luci-proto-sstp
luci-proto-unet
luci-proto-vpnc
luci-proto-vti
luci-proto-vxlan
luci-proto-wireguard
luci-proto-xfrm
luci-proto-yggdrasil
```

## themes

```text
luci-theme-argon
luci-theme-bootstrap
luci-theme-material
luci-theme-openwrt
luci-theme-openwrt-2020
```
