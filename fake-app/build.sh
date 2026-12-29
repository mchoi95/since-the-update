#!/usr/bin/env bash
# Rebuilds every version in src/ into dist/. Needs node, zip, mingw-w64.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
export SOURCE_DATE_EPOCH=1767225600 TZ=UTC LC_ALL=C
stamp='2026-01-01 00:00:00'

npm install --silent --no-audit --no-fund --prefix "$work/tools" \
  @electron/asar@4.3.4 esbuild@0.28.2
bin=$work/tools/node_modules/.bin

pack() { # dir, output
  find "$1" -exec touch -d "$stamp" {} +
  (cd "$1" && find . -mindepth 1 | sort | zip -qX "$2" -@)
}

rm -rf "$here/dist"; mkdir -p "$here/dist"
for src in "$here"/src/*/; do
  name=$(basename "$src")
  ver=$(node -p 'require(process.argv[1]).version' "$src/app/package.json")
  b=$work/$name; mkdir -p "$b/app" "$b/mac" "$b/win/resources"
  cp "$src"/app/* "$b/app/"

  # Bundle: minified, with a content hash in the file name.
  js=$b/app/renderer.js
  "$bin/esbuild" "$src/app/renderer.js" --minify --log-level=error --outfile="$js" --allow-overwrite
  hash=$(sha256sum "$js" | cut -c1-8)
  mv "$js" "$b/app/renderer-$hash.js"
  sed -i "s/renderer\.js/renderer-$hash.js/" "$b/app/index.html"
  for f in main preload device; do
    [ -f "$src/app/$f.js" ] || continue
    "$bin/esbuild" "$src/app/$f.js" --minify --platform=node --log-level=error \
      --outfile="$b/app/$f.js" --allow-overwrite
  done
  "$bin/asar" pack "$b/app" "$b/app.asar"

  c="$b/mac/Pocket Notes.app/Contents"
  mkdir -p "$c/MacOS" "$c/Resources"
  cp "$b/app.asar" "$c/Resources/"
  printf 'APPL????' > "$c/PkgInfo"
  printf '#!/bin/sh\necho "Pocket Notes test placeholder"\n' > "$c/MacOS/Pocket Notes"
  chmod 755 "$c/MacOS/Pocket Notes"
  cat > "$c/Info.plist" <<P
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>Pocket Notes</string>
<key>CFBundleIdentifier</key><string>example.pocketnotes.app</string>
<key>CFBundleName</key><string>Pocket Notes</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>$ver</string>
<key>CFBundleVersion</key><string>$ver</string>
<key>LSMinimumSystemVersion</key><string>12.0</string>
</dict></plist>
P
  cp "$b/app.asar" "$b/win/resources/"
  x86_64-w64-mingw32-gcc -shared -Os -s -Wl,--no-insert-timestamp,--image-base,0x180000000 \
    -o "$b/win/resources/notes_helper.dll" "$src/native/notes_helper.c"

  pack "$b/mac" "$here/dist/PocketNotes-$name-mac.zip"
  pack "$b/win" "$here/dist/PocketNotes-$name-win.zip"
done
ls -l "$here/dist"
