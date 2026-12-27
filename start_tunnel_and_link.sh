#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail

PORT="${1:-5000}"
PROTOCOL="${2:-http2}"
LOG_FILE="${HOME}/cloudflared.log"

: > "$LOG_FILE"

cloudflared tunnel --url "http://127.0.0.1:${PORT}" --protocol "$PROTOCOL" >"$LOG_FILE" 2>&1 &
TUNNEL_PID=$!

cleanup() {
  kill "$TUNNEL_PID" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "Waiting for trycloudflare.com URL..."
PUBLIC_BASE=""
for _ in $(seq 1 30); do
  PUBLIC_BASE="$(grep -oE 'https://[a-zA-Z0-9-]+\.trycloudflare\.com' "$LOG_FILE" | head -n 1 || true)"
  if [ -n "$PUBLIC_BASE" ]; then
    break
  fi
  sleep 1
done

if [ -z "$PUBLIC_BASE" ]; then
  echo "Timed out waiting for tunnel URL. Last log lines:"
  tail -n 20 "$LOG_FILE"
  exit 1
fi

echo "Tunnel URL: $PUBLIC_BASE"
RESPONSE="$(curl -fsS -X POST "${PUBLIC_BASE}/api/create-link")"
echo "Create-link response: $RESPONSE"

TOKEN="$(printf '%s' "$RESPONSE" | sed -n 's/.*"token"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p')"
if [ -n "$TOKEN" ]; then
  SHARE_URL="${PUBLIC_BASE}/share/${TOKEN}"
  echo "Share URL: $SHARE_URL"
  if command -v termux-clipboard-set >/dev/null 2>&1; then
    printf '%s' "$SHARE_URL" | termux-clipboard-set
    echo "Copied share URL to clipboard."
  fi
fi

echo "Tunnel is running (PID $TUNNEL_PID). Press Ctrl+C to stop."
wait "$TUNNEL_PID"