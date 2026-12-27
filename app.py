import ipaddress
import json
import logging
import os
import secrets
from datetime import datetime, timezone
from flask import Flask, jsonify, render_template, request
import requests
from werkzeug.middleware.proxy_fix import ProxyFix

app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
logging.basicConfig(level=logging.INFO)

TOKENS: dict[str, dict] = {}


def extract_client_ip() -> str:
    """Best-effort client IP behind Cloudflare/reverse proxies."""
    cf_ip = request.headers.get("CF-Connecting-IP")
    if cf_ip:
        return cf_ip.strip()
    xff = request.headers.get("X-Forwarded-For", "")
    if xff:
        return xff.split(",")[0].strip()
    return (request.remote_addr or "").strip()


def lookup_coarse_ip_location(ip: str) -> dict:
    """Fetch coarse city/country info. Accuracy is poor under CGNAT, VPNs, or proxies."""
    fallback = {
        "ip": ip or None,
        "country": None,
        "region": None,
        "city": None,
        "source": "unavailable",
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
                "caveat": "Approximate only; may be inaccurate under CGNAT, mobile carriers, VPNs, or proxies.",
            }
    except Exception as exc:
        app.logger.warning("Coarse IP lookup failed for %s: %s", ip, exc)

    return fallback


@app.post("/api/create-link")
def create_link():
    token = secrets.token_urlsafe(16)
    TOKENS[token] = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "used": False,
        "location": None,
        "ip_location": None,
    }
    share_url = request.host_url.rstrip("/") + f"/share/{token}"
    return jsonify({"token": token, "share_url": share_url})


@app.get("/share/<token>")
def share_page(token: str):
    record = TOKENS.get(token)
    if not record:
        return "Invalid or expired link.", 404
    if record["used"]:
        return "This link has already been used.", 410

    client_ip = extract_client_ip()
    ip_info = lookup_coarse_ip_location(client_ip)
    record["ip_location"] = ip_info
    app.logger.info("Coarse IP location on page load for %s: %s", token, json.dumps(ip_info))

    return render_template("index.html", token=token)


@app.post("/api/submit-location/<token>")
def submit_location(token: str):
    record = TOKENS.get(token)
    if not record:
        return jsonify({"error": "Invalid link"}), 404
    if record["used"]:
        return jsonify({"error": "Link already used"}), 410

    payload = request.get_json(silent=True) or {}
    mode = payload.get("mode", "gps")

    if mode == "manual":
        city_or_zip = str(payload.get("city_or_zip", "")).strip()
        if not city_or_zip or len(city_or_zip) > 120:
            return jsonify({"error": "Please enter a valid city or postal/ZIP code."}), 400
        entry = {
            "mode": "manual",
            "city_or_zip": city_or_zip,
            "received_at": datetime.now(timezone.utc).isoformat(),
        }
    else:
        lat = payload.get("latitude")
        lng = payload.get("longitude")
        accuracy = payload.get("accuracy")
        if not isinstance(lat, (int, float)) or not isinstance(lng, (int, float)):
            return jsonify({"error": "Invalid coordinates"}), 400
        if not (-90 <= lat <= 90) or not (-180 <= lng <= 180):
            return jsonify({"error": "Coordinates out of range"}), 400
        entry = {
            "mode": "gps",
            "latitude": float(lat),
            "longitude": float(lng),
            "accuracy_meters": accuracy,
            "received_at": datetime.now(timezone.utc).isoformat(),
        }

    record["used"] = True
    record["location"] = entry
    app.logger.info(
        "Submitted location for %s: %s | coarse_ip=%s",
        token,
        json.dumps(entry),
        json.dumps(record.get("ip_location")),
    )
    return jsonify({"status": "received"})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)