#!/usr/bin/env bash
# Builds "ZatLann Studio.app" into ~/Applications (no Xcode needed — uses swiftc from the Command Line Tools).
# Run by start-mac.sh; you can also run it again by hand:  bash ~/ZatLann/mac/build-app.sh
set -euo pipefail
DIR="$(cd "$(dirname "$0")/.." && pwd)"
APPS="$HOME/Applications"
APP="$APPS/ZatLann Studio.app"
BUILD="$(mktemp -d /tmp/zatlann-app.XXXXXX)"
trap 'rm -rf "$BUILD"' EXIT

mkdir -p "$APPS"
B="$BUILD/ZatLann Studio.app/Contents"
mkdir -p "$B/MacOS" "$B/Resources"

# 1) the program
if ! xcrun --find swiftc >/dev/null 2>&1; then
  echo "Installing Apple's Command Line Tools (a window will open — click Install, then run start-mac.sh again)"
  xcode-select --install 2>/dev/null || true
  exit 2
fi
xcrun swiftc -O -target "$(uname -m)-apple-macos12.0" -framework Cocoa -framework WebKit \
  "$DIR/mac/ZatLannApp.swift" -o "$B/MacOS/ZatLann Studio"

# 2) the icon (dark rounded square, orange play mark, or your own logo if you uploaded one)
ICONSET="$BUILD/AppIcon.iconset"; mkdir -p "$ICONSET"
cd "$DIR"
DATA_DIR="$DIR/data" "$DIR/.venv/bin/python" - "$BUILD/icon.png" <<'PY'
import sys
from PIL import Image, ImageDraw, ImageFilter
S = 1024
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
# macOS icon grid: 824px rounded square, centred, with a soft shadow below
box, r = (100, 92, 924, 916), 186
sh = Image.new("RGBA", (S, S), (0, 0, 0, 0))
ImageDraw.Draw(sh).rounded_rectangle((box[0], box[1] + 18, box[2], box[3] + 18), r, fill=(0, 0, 0, 110))
img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(22)))
bg = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(bg)
for y in range(box[1], box[3]):           # subtle top-to-bottom gradient
    t = (y - box[1]) / (box[3] - box[1])
    d.line([(box[0], y), (box[2], y)], fill=(int(32 - 14 * t), int(34 - 15 * t), int(42 - 18 * t), 255))
mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle(box, r, fill=255)
img.paste(bg, (0, 0), mask)
logo = None
try:
    from app import settings
    logo = settings.logo_path()
except Exception:
    pass
if logo:
    lg = Image.open(logo).convert("RGBA"); lg.thumbnail((560, 560), Image.LANCZOS)
    img.alpha_composite(lg, ((S - lg.width) // 2, (S - lg.height) // 2 + 4))
else:
    # inner square: radius = outer radius - padding (concentric corners)
    pad = 170
    inner = (box[0] + pad, box[1] + pad, box[2] - pad, box[3] - pad)
    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ImageDraw.Draw(glow).rounded_rectangle((inner[0], inner[1] + 26, inner[2], inner[3] + 26), r - pad + 60, fill=(255, 122, 26, 150))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(40)))
    ImageDraw.Draw(img).rounded_rectangle(inner, max(40, r - pad + 60), fill=(255, 138, 51, 255))
    cx, cy, t = S / 2 + 18, S / 2 + 4, 120
    ImageDraw.Draw(img).polygon([(cx - t * 0.8, cy - t), (cx - t * 0.8, cy + t), (cx + t, cy)], fill=(255, 255, 255, 255))
img.save(sys.argv[1])
PY
for s in 16 32 128 256 512; do
  sips -z $s $s "$BUILD/icon.png" --out "$ICONSET/icon_${s}x${s}.png" >/dev/null
  sips -z $((s * 2)) $((s * 2)) "$BUILD/icon.png" --out "$ICONSET/icon_${s}x${s}@2x.png" >/dev/null
done
iconutil -c icns "$ICONSET" -o "$B/Resources/AppIcon.icns"

# 3) Info.plist
VERSION="$(git -C "$DIR" log -1 --format=%cd --date=format:%Y.%m.%d 2>/dev/null || echo 1.0)"
cat > "$B/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>ZatLann Studio</string>
  <key>CFBundleDisplayName</key><string>ZatLann Studio</string>
  <key>CFBundleIdentifier</key><string>com.ttkcl.zatlann-studio</string>
  <key>CFBundleExecutable</key><string>ZatLann Studio</string>
  <key>CFBundleIconFile</key><string>AppIcon</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>CFBundleShortVersionString</key><string>$VERSION</string>
  <key>CFBundleVersion</key><string>$VERSION</string>
  <key>LSMinimumSystemVersion</key><string>12.0</string>
  <key>LSApplicationCategoryType</key><string>public.app-category.video</string>
  <key>NSHighResolutionCapable</key><true/>
  <key>NSMicrophoneUsageDescription</key><string>ကိုယ့်အသံနဲ့ စာကြောင်းတွေ သွင်းဖို့ — to record your own voice for the narration.</string>
  <key>NSAppTransportSecurity</key><dict><key>NSAllowsLocalNetworking</key><true/></dict>
</dict></plist>
PLIST

# 4) sign it for this Mac only (no Apple account needed) and install
codesign --force --deep -s - "$BUILD/ZatLann Studio.app" >/dev/null 2>&1 || true
rm -rf "$APP"
mv "$BUILD/ZatLann Studio.app" "$APP"
touch "$APP"
echo "Built: $APP"
