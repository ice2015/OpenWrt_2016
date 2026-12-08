#!/bin/sh
# Optional services are opt-in on this 256 MiB device. The directory argument
# also allows an offline image init-script inspection without touching the host.
nx30pro_disable_optional_services() {
	local init_dir="${1:-/etc/init.d}"
	local service

	for service in homeproxy tailscale frpc ddns miniupnpd ttyd sqm watchcat; do
		# Base legitimately lacks Full-only services. A present but unusable
		# script must fail so uci-defaults can retry rather than claim success.
		[ -e "$init_dir/$service" ] || [ -L "$init_dir/$service" ] || continue
		[ -x "$init_dir/$service" ] || return 1
		"$init_dir/$service" disable || return 1
	done
	return 0
}
