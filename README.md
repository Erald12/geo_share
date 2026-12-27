# geo_share

A lightweight Flask web app designed to run inside **Ubuntu (`proot-distro`) on Termux**, paired with a Termux automation script (`start_tunnel_and_link.sh`) that spins up a Cloudflare Quick Tunnel (`trycloudflare.com`), mints a single-use share link, and logs both **coarse IP-based location (with UTC & GMT+8 timestamps)** and **user-submitted location** (browser GPS or optional manual city/postal code fallback).

## Features

- **Single-use share links**: Generates tokens via `POST /api/create-link` and serves `/share/<token>` (returns `404` if invalid, `410` if already used).
- **Browser GPS + manual fallback**: Displays **Hello User**, requests `navigator.geolocation` on load, and provides an optional city/postal code form plus an in-app browser hint & copy button when permission is denied (common in Messenger's WebView).
- **Coarse IP lookup with timestamps**: Extracts the client IP (`CF-Connecting-IP` → `X-Forwarded-For` → `remote_addr`), queries `ip-api.com` for public IPs, and logs `lookup_at_utc` and `lookup_at_gmt8` alongside a CGNAT/VPN/proxy accuracy caveat.
- **Termux tunnel automation**: Starts `cloudflared`, waits for the `trycloudflare.com` URL, retries DNS resolution inside `proot`, falls back to `http://127.0.0.1:<PORT>/api/create-link` when needed, and prints the share URL.

## Project Structure

```text
geo_share/
├── app.py
├── requirements.txt
├── start_tunnel_and_link.sh
├── .gitignore
└── templates/
    └── index.html