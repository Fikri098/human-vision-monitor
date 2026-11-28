/**
 * Config plugin lokal untuk Windows yang memblokir aapt2 dari cache Gradle
 * (Application Control policy). AAPT2 dari Android SDK build-tools diizinkan,
 * sehingga AGP diarahkan ke binary tersebut.
 *
 * Tidak ada efek di platform selain Windows atau bila SDK tidak ditemukan.
 */

const fs = require("fs");
const path = require("path");

const { withGradleProperties } = require("expo/config-plugins");

const KUNCI = "android.aapt2FromMavenOverride";
const KOMENTAR = "hvm-sdk-aapt2";

function direktoriSdk() {
  if (process.platform !== "win32") return null;
  return (
    process.env.ANDROID_HOME ||
    process.env.ANDROID_SDK_ROOT ||
    (process.env.LOCALAPPDATA && path.join(process.env.LOCALAPPDATA, "Android", "Sdk")) ||
    null
  );
}

function bandingkanVersi(a, b) {
  const pa = a.split(".").map((n) => Number.parseInt(n, 10) || 0);
  const pb = b.split(".").map((n) => Number.parseInt(n, 10) || 0);
  for (let i = 0; i < Math.max(pa.length, pb.length); i += 1) {
    const selisih = (pa[i] ?? 0) - (pb[i] ?? 0);
    if (selisih !== 0) return selisih;
  }
  return 0;
}

function cariAapt2Sdk() {
  const sdk = direktoriSdk();
  if (!sdk) return null;
  const buildTools = path.join(sdk, "build-tools");
  if (!fs.existsSync(buildTools)) return null;

  const versi = fs
    .readdirSync(buildTools)
    .filter((nama) => fs.existsSync(path.join(buildTools, nama, "aapt2.exe")))
    .sort(bandingkanVersi);

  if (versi.length === 0) return null;
  return path
    .join(buildTools, versi[versi.length - 1], "aapt2.exe")
    .split(path.sep)
    .join("/");
}

function withSdkAapt2(config) {
  return withGradleProperties(config, (hasil) => {
    const aapt2 = cariAapt2Sdk();
    if (!aapt2) return hasil;

    if (hasil.modResults.some((item) => item.type === "property" && item.key === KUNCI)) {
      return hasil;
    }

    hasil.modResults.push({ type: "comment", value: KOMENTAR });
    hasil.modResults.push({ type: "property", key: KUNCI, value: aapt2 });
    return hasil;
  });
}

module.exports = withSdkAapt2;
