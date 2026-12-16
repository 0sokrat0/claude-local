set -eu
umask 077
test -z "${SSH_AUTH_SOCK:-}"
if findmnt -rn -t virtiofs,9p,fuse.sshfs | grep -q .; then
    printf '%s\n' 'Guest has shared mounts.' >&2
    exit 1
fi

status=$(curl -q --noproxy '' --proto '=https' --connect-timeout 7 --max-time 15 \
    --silent --output /dev/null --write-out '%{http_connect} %{http_code}' \
    https://api.anthropic.com/v1/models)
if [ "$status" != '200 401' ]; then
    printf '%s\n' 'Proxy check failed. Expected CONNECT 200 and Anthropic API 401.' >&2
    exit 1
fi

config="$HOME/.config/claude-local"
install -d -m 700 "$config" "$HOME/.local/bin"
proxy_file=$(mktemp "$config/proxy.XXXXXX")
installer=$(mktemp)
trap 'rm -f "$proxy_file" "$installer"' EXIT

if [ ! -x "$HOME/.local/bin/claude" ]; then
    curl -q --fail --silent --location --proto '=https' --proto-redir '=https' \
        --connect-timeout 12 --max-time 60 https://claude.ai/install.sh -o "$installer"
    if ! bash "$installer" stable >"$config/install.log" 2>&1; then
        printf '%s\n' 'Install failed. See ~/.config/claude-local/install.log inside the guest.' >&2
        exit 1
    fi
fi

{
    printf 'export http_proxy=%q\n' "$http_proxy"
    cat <<'PROXY'
unset all_proxy ALL_PROXY
export https_proxy="$http_proxy" HTTP_PROXY="$http_proxy" HTTPS_PROXY="$http_proxy"
export no_proxy=localhost,127.0.0.1,::1 NO_PROXY=localhost,127.0.0.1,::1
PROXY
} >"$proxy_file"
mv -f "$proxy_file" "$config/proxy.env"

cat >"$HOME/.local/bin/claude-local" <<'LAUNCHER'
#!/bin/bash
set -e
source "$HOME/.config/claude-local/proxy.env"
exec "$HOME/.local/bin/claude" "$@"
LAUNCHER
chmod 700 "$HOME/.local/bin/claude-local"
"$HOME/.local/bin/claude-local" --version
