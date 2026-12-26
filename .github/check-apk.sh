#!/usr/bin/env bash
# Verify one Android package and record install-relevant metadata.
set -euo pipefail
apk=$1
tools=$(find "$ANDROID_HOME/build-tools" -mindepth 1 -maxdepth 1 -type d | grep -E '/[0-9]+\.[0-9]+\.[0-9]+$' | sort -V | tail -1)
test -n "$tools"
unzip -tq "$apk"
"$tools/apksigner" verify --verbose --print-certs "$apk" > "$RUNNER_TEMP/signature.txt"
"$tools/aapt" dump badging "$apk" > "$RUNNER_TEMP/badging.txt"
cert=$(awk '/Signer #1 certificate SHA-256 digest:/ {print $NF;exit}' "$RUNNER_TEMP/signature.txt")
pkg=$(sed -n "s/^package: name='\([^']*\)'.*/\1/p" "$RUNNER_TEMP/badging.txt")
version=$(sed -n "s/^package: .*versionCode='\([^']*\)'.*/\1/p" "$RUNNER_TEMP/badging.txt")
sdk=$(sed -n "s/^sdkVersion:'\([0-9]*\)'.*/\1/p" "$RUNNER_TEMP/badging.txt")
grep -q "^native-code: .*'arm64-v8a'" "$RUNNER_TEMP/badging.txt"
test -n "$pkg" && test -n "$sdk" && test -n "$version" && test -n "$cert" || exit 1
sha=$(sha256sum "$apk" | cut -d' ' -f1)
{
  echo "### $(basename "$apk")"
  echo "Package `$pkg` · versionCode $version · min SDK $sdk · arm64-v8a"
  echo
  echo "Certificate SHA-256 `$cert`"
  echo
  echo "APK SHA-256 `$sha`"
} >> "$GITHUB_STEP_SUMMARY"
printf '%s\n' "$pkg-v$version-api$sdk-cert${cert:0:16}"
