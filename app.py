from datetime import datetime, timezone, timedelta

GMT8 = timezone(timedelta(hours=8))


def current_timestamps() -> dict:
    now_utc = datetime.now(timezone.utc)
    now_gmt8 = now_utc.astimezone(GMT8)
    return {
        "lookup_at_utc": now_utc.isoformat(),
        "lookup_at_gmt8": now_gmt8.strftime("%Y-%m-%d %H:%M:%S GMT+8"),
    }


def lookup_coarse_ip_location(ip: str) -> dict:
    ts = current_timestamps()
    fallback = {
        "ip": ip or None,
        "country": None,
        "region": None,
        "city": None,
        "source": "unavailable",
        **ts,
        "caveat": "Approximate only; may be inaccurate under CGNAT, mobile carriers, VPNs, or proxies.",
    }
    if not ip:
        return fallback

    try:
        parsed = ipaddress.ip_address(ip)
        if parsed.is_private or parsed.is_loopback or parsed.is_reserved:
            fallback["source"] = "private_or_loopback"
            return fallback
    except ValueError:
        return fallback

    try:
        resp = requests.get(
            f"http://ip-api.com/json/{ip}",
            params={"fields": "status,country,regionName,city,isp,query"},
            timeout=3,
        )
        data = resp.json()
        if data.get("status") == "success":
            return {
                "ip": data.get("query", ip),
                "country": data.get("country"),
                "region": data.get("regionName"),
                "city": data.get("city"),
                "isp": data.get("isp"),
                "source": "ip-api",
                **ts,
                "caveat": "Approximate only; may be inaccurate under CGNAT, mobile carriers, VPNs, or proxies.",
            }
    except Exception as exc:
        app.logger.warning("Coarse IP lookup failed for %s at %s: %s", ip, ts["lookup_at_gmt8"], exc)

    return fallback