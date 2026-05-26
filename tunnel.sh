#!/bin/bash
# BitlisCepte — Cloudflare Tunnel otomatik yeniden bağlantı scripti
# Mac uyku moduna girmesin + tunnel kopunca otomatik yeniden başlasın

echo "🚇 BitlisCepte Tunnel başlatılıyor..."

# Mac'i uyku moduna girmekten engelle (ekran kapanabilir ama sistem uyumaz)
caffeinate -i &
CAFF_PID=$!
echo "☕ Uyku modu engellendi (PID: $CAFF_PID)"

cleanup() {
  echo "⏹  Durduruluyor..."
  kill $CAFF_PID 2>/dev/null
  pkill -f cloudflared 2>/dev/null
  exit 0
}
trap cleanup SIGINT SIGTERM

while true; do
  echo ""
  echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
  echo "🔗 Tunnel bağlanıyor... $(date '+%H:%M:%S')"

  # Cloudflare'e bağlan, URL'yi yakala
  cloudflared tunnel --url http://localhost:8001 2>&1 | while IFS= read -r line; do
    echo "$line"
    # URL yakalandığında bildirim göster
    if echo "$line" | grep -q 'trycloudflare.com'; then
      URL=$(echo "$line" | grep -o 'https://[a-z0-9-]*\.trycloudflare\.com')
      if [ -n "$URL" ]; then
        echo "$URL" > /tmp/tunnel-url.txt
        echo ""
        echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        echo "✅ ADMİN PANELİ: $URL/admin"
        echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        # macOS bildirim gönder
        osascript -e "display notification \"$URL/admin\" with title \"BitlisCepte Tunnel Hazır\" sound name \"Glass\"" 2>/dev/null
      fi
    fi
  done

  echo "⚠️  Tunnel koptu, 5 saniye sonra yeniden bağlanıyor..."
  sleep 5
done
