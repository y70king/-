#!/usr/bin/env bash
# Builds khazna.apk without Gradle, using only the Android SDK command-line tools.
# Needs: JDK 17+, Python 3 with Pillow, and an SDK with platforms;android-34 and build-tools;35.0.0.
# The signing key is kept OUTSIDE the repository (KEYSTORE, default ~/.khazna/khazna.jks);
# keep that file: updates must be signed with the same key to install over the old app.
set -euo pipefail

SDK="${ANDROID_HOME:-$HOME/android-sdk}"
BT="$SDK/build-tools/35.0.0"
JAR="$SDK/platforms/android-34/android.jar"
KEYSTORE="${KEYSTORE:-$HOME/.khazna/khazna.jks}"
KEYPASS="${KEYPASS:-khazna-local}"
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="$HERE/build"

rm -rf "$OUT" && mkdir -p "$OUT/res" "$OUT/classes" "$OUT/dex"

cp -r "$HERE/res/." "$OUT/res/"
python3 "$HERE/make_icon.py" "$OUT/res"
"$BT/aapt2" compile --dir "$OUT/res" -o "$OUT/res.zip"
"$BT/aapt2" link -o "$OUT/base.apk" -I "$JAR" --manifest "$HERE/AndroidManifest.xml" \
    "$OUT/res.zip" --min-sdk-version 21 --target-sdk-version 34 --java "$OUT/gen"

javac -source 8 -target 8 -Xlint:-options -encoding UTF-8 -bootclasspath "$JAR:$BT/core-lambda-stubs.jar" \
    -d "$OUT/classes" $(find "$HERE/src" "$OUT/gen" -name '*.java')
"$BT/d8" --release --min-api 21 --lib "$JAR" --output "$OUT/dex" $(find "$OUT/classes" -name '*.class')

cp "$OUT/base.apk" "$OUT/unsigned.apk"
(cd "$OUT/dex" && zip -q -j "$OUT/unsigned.apk" classes.dex)
"$BT/zipalign" -f -p 4 "$OUT/unsigned.apk" "$OUT/aligned.apk"

if [ ! -f "$KEYSTORE" ]; then
    mkdir -p "$(dirname "$KEYSTORE")"
    keytool -genkeypair -keystore "$KEYSTORE" -storepass "$KEYPASS" -keypass "$KEYPASS" \
        -alias khazna -keyalg RSA -keysize 3072 -validity 20000 -dname "CN=Khazna" >/dev/null
fi
"$BT/apksigner" sign --ks "$KEYSTORE" --ks-pass "pass:$KEYPASS" --ks-key-alias khazna \
    --out "$HERE/khazna.apk" "$OUT/aligned.apk"
"$BT/apksigner" verify "$HERE/khazna.apk"
echo "Built $HERE/khazna.apk"
