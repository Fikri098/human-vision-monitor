/**
 * Config plugin lokal untuk Windows dengan path workspace panjang.
 *
 * Ninja 1.10.x yang dibundel CMake 3.22 di Android SDK tidak long-path-aware.
 * Saat direktori project bertingkat panjang, object path CMake melebihi
 * MAX_PATH (260 char) dan build gagal. Plugin ini mengarahkan CMake ke
 * `tools/ninja.exe` (ninja 1.12.1) yang disertakan di project.
 *
 * Dua titik injeksi diperlukan:
 * - modul library memakai hook di build.gradle root;
 * - modul :app dievaluasi lebih awal, sehingga argumennya harus ditulis
 *   langsung di app/build.gradle agar tidak terlambat.
 *
 * Tidak melakukan download dan tidak bergantung pada layanan cloud.
 */

const {
  withAppBuildGradle,
  withProjectBuildGradle,
} = require("expo/config-plugins");

const PENANDA_ROOT = "// hvm-long-path-ninja";
const PENANDA_APP = "// hvm-long-path-ninja-app";

const HOOK_ROOT = `${PENANDA_ROOT}
// Ninja bawaan SDK gagal pada object path > 260 karakter. Pakai ninja lokal
// bila tersedia; mesin dengan path pendek tetap memakai ninja SDK.
allprojects {
  plugins.withId("com.android.base") {
    def ninjaPanjang = rootProject.file("../tools/ninja.exe")
    android {
      defaultConfig {
        externalNativeBuild {
          cmake {
            if (ninjaPanjang.exists()) {
              arguments "-DCMAKE_MAKE_PROGRAM=\${ninjaPanjang.absolutePath}"
            }
          }
        }
      }
    }
  }
}
`;

const HOOK_APP = `${PENANDA_APP}
// Modul :app sudah evaluated saat hook root berjalan, jadi argumen CMake
// untuk app harus ditetapkan di sini sebelum DSL Android dikunci.
android {
  defaultConfig {
    externalNativeBuild {
      cmake {
        def ninjaPanjangApp = rootProject.file("../tools/ninja.exe")
        if (ninjaPanjangApp.exists()) {
          arguments "-DCMAKE_MAKE_PROGRAM=\${ninjaPanjangApp.absolutePath}"
        }
      }
    }
  }
}
`;

function denganNinjaRoot(config) {
  return withProjectBuildGradle(config, (hasil) => {
    const isi = hasil.modResults.contents;
    if (!isi.includes(PENANDA_ROOT)) {
      hasil.modResults.contents = `${isi.trimEnd()}\n\n${HOOK_ROOT}`;
    }
    return hasil;
  });
}

function denganNinjaApp(config) {
  return withAppBuildGradle(config, (hasil) => {
    const isi = hasil.modResults.contents;
    if (!isi.includes(PENANDA_APP)) {
      hasil.modResults.contents = `${isi.trimEnd()}\n\n${HOOK_APP}`;
    }
    return hasil;
  });
}

function withLongPathNinja(config) {
  return denganNinjaApp(denganNinjaRoot(config));
}

module.exports = withLongPathNinja;
