import argparse
import csv
import ipaddress
import shlex
import subprocess
from pathlib import Path
from urllib.parse import quote

INSTANCE = "claude-local"
ROOT = Path(__file__).resolve().parent


def proxy_url(path, row_number):
    with path.open(encoding="utf-8-sig", newline="") as source:
        dialect = csv.Sniffer().sniff(source.readline(), delimiters=",;\t")
        source.seek(0)
        for number, row in enumerate(csv.DictReader(source, dialect=dialect), 1):
            if number == row_number:
                break
        else:
            raise ValueError("CSV data row does not exist")
    address = ipaddress.ip_address(row["ip"].strip())
    port = int(row["port_http"])
    username, password = row["username"], row["password"]
    if not 1 <= port <= 65535 or not username or not password:
        raise ValueError("Invalid proxy credentials or port")
    host = f"[{address}]" if address.version == 6 else str(address)
    return f"http://{quote(username, safe='')}:{quote(password, safe='')}@{host}:{port}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("csv", type=Path)
    parser.add_argument("--row", type=int, default=1, help="CSV data row, starting at 1")
    args = parser.parse_args()
    try:
        proxy = proxy_url(args.csv, args.row)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, csv.Error):
        parser.error("Cannot read the selected HTTP proxy row. Check the CSV format.")

    instances = subprocess.check_output(["limactl", "list", "--format", "{{.Name}}"], text=True)
    start = ["limactl", "start", "--tty=false"]
    if INSTANCE in instances.splitlines():
        subprocess.run([*start, INSTANCE], check=True)
    else:
        subprocess.run([*start, f"--name={INSTANCE}", str(ROOT / "macos.yaml")], check=True)

    proxy_settings = "export http_proxy=" + shlex.quote(proxy) + "\n" + """unset all_proxy ALL_PROXY
export https_proxy="$http_proxy" HTTP_PROXY="$http_proxy" HTTPS_PROXY="$http_proxy"
export no_proxy=localhost,127.0.0.1,::1 NO_PROXY=localhost,127.0.0.1,::1
"""
    script = (ROOT / "setup-guest.sh").read_text()
    subprocess.run(
        ["limactl", "shell", "--workdir", "/", INSTANCE, "bash", "-s"],
        input=proxy_settings + script,
        text=True,
        check=True,
    )


if __name__ == "__main__":
    main()
