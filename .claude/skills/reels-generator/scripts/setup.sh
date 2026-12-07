#!/usr/bin/env bash
# Bağımlılıklar, Chromium, fontlar ve Türkçe ses modelleri. Hepsi ücretsiz, anahtarsız.
set -euo pipefail
cd "$(dirname "$0")/.."

python3 -m pip install --quiet playwright jinja2 pillow numpy piper-tts
# Chromium: önce hazır kurulu olanı dene (sürüm uyuşmazlığına takılmaz), yoksa Playwright indirsin
if ! python3 - <<'PY' 2>/dev/null
import glob, os
from playwright.sync_api import sync_playwright
base = os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or "/opt/pw-browsers"
exe = sorted(glob.glob(f"{base}/chromium-*/chrome-linux/chrome") + glob.glob(f"{base}/chromium-*/chrome-linux64/chrome"))
if not exe and os.path.exists(f"{base}/chromium"):
    exe = [f"{base}/chromium"]
with sync_playwright() as p:
    p.chromium.launch(executable_path=exe[-1] if exe else None).close()
PY
then
  python3 -m playwright install chromium
fi
command -v ffmpeg >/dev/null || { echo "ffmpeg bulunamadı: kur (apt install ffmpeg / brew install ffmpeg)"; exit 1; }

# Fontlar: Marcellus + Mulish (OFL) depoda hazır (resources/fonts, woff2); indirme gerekmez.
[ -s resources/fonts/marcellus-latin-400-normal.woff2 ] || { echo "resources/fonts eksik: git checkout ile geri getir"; exit 1; }

# Türkçe ses: yalnızca seçili ses iner (resources/voice.json); hepsi için: VOICES="fahrettin dfki fettah"
VOICE="$(python3 -c "import json;print(json.load(open('resources/voice.json'))['voice'])")"
mkdir -p resources/voices
for v in ${VOICES:-$VOICE}; do
  m="vits-piper-tr_TR-$v-medium"
  [ -d "resources/voices/$m" ] && continue
  curl -fsSL "https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/$m.tar.bz2" | tar -xj -C resources/voices
done
echo "Kurulum tamam."
