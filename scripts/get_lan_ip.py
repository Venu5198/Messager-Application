"""Print active LAN IPv4 addresses for connecting mobile devices."""

import socket


def get_lan_ips() -> list[str]:
    ips: list[str] = []
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            ip = info[4][0]
            if not ip.startswith("127.") and ip not in ips:
                ips.append(ip)
    except OSError:
        pass
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 80))
            ip = s.getsockname()[0]
            if not ip.startswith("127.") and ip not in ips:
                ips.append(ip)
    except OSError:
        pass
    return ips


if __name__ == "__main__":
    found = get_lan_ips()
    if not found:
        print("No non-loopback IPv4 address detected. Check Wi-Fi/Ethernet connection.")
    else:
        for addr in found:
            print(f"Shared All-Roles : http://{addr}:8000 (HTTPS: https://{addr}:8443)")
            print(f"  Patient        : http://{addr}:8001")
            print(f"  Caregiver      : http://{addr}:8002")
            print(f"  Family         : http://{addr}:8003")
            print(f"  Clinician      : http://{addr}:8004")
            print(f"  Hospital Admin : http://{addr}:8005")
