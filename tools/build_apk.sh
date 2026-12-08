#!/usr/bin/env bash
# build_apk.sh — 家乐英语启蒙 免 Gradle 手工打包 WebView APK（aarch64 本机）
# 产物：out/家乐英语-v<VER>.apk（自签）。口令/keystore 只落本目录 600 文件，绝不进仓/对话/日志。
set -euo pipefail
PROJ=/home/huarun/tools/jle-apk
REPO=/home/huarun/jiale-english
JAVA_HOME=${JAVA_HOME:-/home/huarun/tools/jdk17/zulu17.54.21-ca-jdk17.0.13-linux_aarch64}
BT=${BT:-/home/huarun/tools/android/build-tools/34.0.0}
PLATFORM=${PLATFORM:-/home/huarun/tools/android/platforms/android-34}
VER=$(grep -oE "jiale-v[0-9.]+" "$REPO/js/app.js" | head -1 | sed 's/jiale-v//')
export PATH="$JAVA_HOME/bin:$PATH"
cd "$PROJ"
echo "== 版本 v$VER | 组装 assets/www =="
rm -rf assets/www; mkdir -p assets/www
cp -r "$REPO/index.html" "$REPO/manifest.webmanifest" "$REPO/sw.js" "$REPO/audio-test.html" assets/www/
cp -r "$REPO/css" "$REPO/js" "$REPO/data" "$REPO/img" "$REPO/manifest.webmanifest" assets/www/ 2>/dev/null || true
# 不含 audio/（183M 走离线包 zip）；不含 tools/recycle/文档
echo "  assets/www 大小: $(du -sh assets/www | cut -f1)"

echo "== aapt2 compile/link =="
rm -rf out gen; mkdir -p out gen
"$BT/aapt2" compile --dir res -o out/res.zip
mkdir -p out/resflat && ( cd out/resflat && unzip -oq ../res.zip )
FLATS=$(find out/resflat -name '*.flat' | tr '\n' ' ')
echo "  compiled flats: $FLATS"
"$BT/aapt2" link -o out/base.apk -I "$PLATFORM/android.jar" \
  --manifest AndroidManifest.xml -R $FLATS -A assets --java gen \
  --auto-add-overlay --min-sdk-version 21 --target-sdk-version 34 \
  --version-code 1 --version-name "$VER"

echo "== javac =="
mkdir -p out/classes
javac -encoding UTF-8 -classpath "$PLATFORM/android.jar" -d out/classes \
  src/com/jiale/english/MainActivity.java gen/com/jiale/english/R.java

echo "== d8 -> classes.dex =="
mkdir -p out/dex
java -cp "$BT/lib/d8.jar" com.android.tools.r8.D8 --release --min-api 21 \
  --lib "$PLATFORM/android.jar" --output out/dex $(find out/classes -name '*.class')

echo "== 组装 APK（把 classes.dex 塞进 base.apk）=="
cp out/base.apk out/unsigned.apk
( cd out/dex && zip -q ../unsigned.apk classes.dex )   # classes.dex 落在 zip 根
unzip -l out/unsigned.apk | grep -E "classes.dex|assets/www/index.html" | head

echo "== zipalign =="
"$BT/zipalign" -f 4 out/unsigned.apk out/aligned.apk

echo "== keystore（口令随机、600、不落仓）=="
KS=out/release.jks; KSP=out/release.pass
if [ ! -f "$KS" ]; then
  PASS=$(head -c 24 /dev/urandom | base64 | tr -d '/+=' | head -c 20)
  (umask 077; printf '%s' "$PASS" > "$KSP")
  keytool -genkeypair -v -keystore "$KS" -storetype JKS -alias jiale \
    -keyalg RSA -keysize 2048 -validity 10000 \
    -storepass:file "$KSP" -keypass:file "$KSP" \
    -dname "CN=Jiale English, OU=dev, O=local, L=local, S=local, C=CN" >/dev/null 2>&1
  echo "  keystore 生成，口令文件 600（不打印）"
fi
chmod 600 "$KS" "$KSP" 2>/dev/null || true

echo "== apksigner =="
OUTAPK="out/家乐英语-v${VER}.apk"
java -jar "$BT/lib/apksigner.jar" sign --ks "$KS" --ks-key-alias jiale --ks-pass file:"$KSP" --out "$OUTAPK" out/aligned.apk
java -jar "$BT/lib/apksigner.jar" verify --print-certs "$OUTAPK" | head -5
echo "== 产物 =="
ls -la "$OUTAPK"
echo "  sha256: $(sha256sum "$OUTAPK" | cut -d' ' -f1)"
echo "  bytes : $(stat -c %s "$OUTAPK")"
echo "DONE v$VER -> $OUTAPK"
