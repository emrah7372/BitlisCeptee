#!/bin/bash
# BitlisCepte — Canlı Tunnel URL'lerini göster

echo ""
echo "═══════════════════════════════════════════════════════"
echo "  BitlisCepte — Cloudflare Tunnel URL'leri"
echo "═══════════════════════════════════════════════════════"

ADMIN_URL=$(grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' /tmp/cf-admin.log 2>/dev/null | tail -1)
BACKEND_URL=$(grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' /tmp/cf-backend.log 2>/dev/null | tail -1)

if [ -z "$ADMIN_URL" ]; then
  echo "  ⚠  Admin Panel  : Tunnel çalışmıyor (launchctl start com.bitliscepte.admin-tunnel)"
else
  echo "  ✓  Admin Panel  : $ADMIN_URL"
fi

if [ -z "$BACKEND_URL" ]; then
  echo "  ⚠  Backend API  : Tunnel çalışmıyor (launchctl start com.bitliscepte.backend-tunnel)"
else
  echo "  ✓  Backend API  : $BACKEND_URL"
  echo "     API Docs     : $BACKEND_URL/docs"
fi

echo "═══════════════════════════════════════════════════════"
echo ""
echo "Flutter uygulaması için:"
if [ -n "$BACKEND_URL" ]; then
  echo "  flutter run --dart-define=API_BASE_URL=$BACKEND_URL/api/v1"
fi
echo ""
