/**
 * Unit test logika murni Vision Engine.
 *
 * Runner: test runner bawaan Node (`node --test`). Tidak memerlukan kamera,
 * browser, maupun model MediaPipe, karena modul yang diuji (ear, headpose,
 * expression) murni fungsional.
 *
 * Menjalankan:
 *   npm test
 *
 * Catatan kalibrasi: `KalibrasiEar`, `EstimatorKepala`, dan
 * `KlasifikasiEkspresi` mengunci baseline berdasarkan `Date.now()`. Tes
 * memulai kalibrasi dengan `mulaiMs` di masa lalu sehingga jendela
 * kalibrasi langsung dianggap selesai tanpa perlu menunggu sungguhan.
 */

import { deepStrictEqual, ok, strictEqual, throws } from "node:assert/strict";
import { describe, it } from "node:test";

import {
  KlasifikasiEkspresi,
  hitungMetrikEkspresi,
  klasifikasiDariBlendshapes,
} from "../frontend/vision/expression";
import {
  KlasifikasiMata,
  KalibrasiEar,
  hitungAmbangTutup,
  hitungEAR,
  hitungEARMata,
} from "../frontend/vision/ear";
import {
  EstimatorKepala,
  buatLandmarkSynthet,
  ekstrakPoseDariMatriks,
  hitungMetrik,
  keRuangPersegi,
} from "../frontend/vision/headpose";
import {
  KlasifikasiAktivitasTubuh,
  POSE_LANDMARK,
  tentukanModeSensor,
} from "../frontend/vision/bodyActivity";
import {
  evaluasiKualitasSinyal,
  hitungLuminansiRataRata,
} from "../frontend/vision/quality";
import {
  KONFIGURASI_DEFAULT,
  LANDMARK,
  type Landmark,
} from "../frontend/vision/types";

/** Landmark netral yangæ‰€æœ‰äººéƒ½ punya: array penuh di (0.5, 0.5, 0). */
function landmarkDasar(): Landmark[] {
  const l: Landmark[] = new Array(468);
  for (let i = 0; i < l.length; i++) l[i] = { x: 0.5, y: 0.5, z: 0 };
  return l;
}

/**
 * Bangun satu mata dengan tinggi kelopak tertentu.
 * p1/p4 di y=0.5, p2/p6 dan p3/p5 di y=0.5Â±tinggi/2.
 */
function buatMata(lebar: number, tinggi: number): Landmark[] {
  const l = landmarkDasar();
  const yAtas = 0.5 - tinggi / 2;
  const yBawah = 0.5 + tinggi / 2;
  const xKiri = 0.5 - lebar / 2;
  const xKanan = 0.5 + lebar / 2;
  l[LANDMARK.MATA_KANAN[0]] = { x: xKiri, y: 0.5, z: 0 };
  l[LANDMARK.MATA_KANAN[1]] = { x: xKiri, y: yAtas, z: 0 };
  l[LANDMARK.MATA_KANAN[2]] = { x: xKanan, y: yAtas, z: 0 };
  l[LANDMARK.MATA_KANAN[3]] = { x: xKanan, y: 0.5, z: 0 };
  l[LANDMARK.MATA_KANAN[4]] = { x: xKanan, y: yBawah, z: 0 };
  l[LANDMARK.MATA_KANAN[5]] = { x: xKiri, y: yBawah, z: 0 };
  l[LANDMARK.MATA_KIRI[0]] = { x: xKiri, y: 0.5, z: 0 };
  l[LANDMARK.MATA_KIRI[1]] = { x: xKiri, y: yAtas, z: 0 };
  l[LANDMARK.MATA_KIRI[2]] = { x: xKanan, y: yAtas, z: 0 };
  l[LANDMARK.MATA_KIRI[3]] = { x: xKanan, y: 0.5, z: 0 };
  l[LANDMARK.MATA_KIRI[4]] = { x: xKanan, y: yBawah, z: 0 };
  l[LANDMARK.MATA_KIRI[5]] = { x: xKiri, y: yBawah, z: 0 };
  return l;
}

function dekat(a: number, b: number, toleransi = 1e-6, pesan = ""): void {
  ok(
    Math.abs(a - b) <= toleransi,
    `${pesan || "nilai"} ${a} tidak dekat ${b} (toleransi ${toleransi})`
  );
}

// ---------------------------------------------------------------------------
// EAR
// ---------------------------------------------------------------------------

describe("ear: perhitungan EAR", () => {
  it("mengembalikan null bila landmark mata tidak lengkap", () => {
    const l = landmarkDasar();
    strictEqual(hitungEARMata(l, LANDMARK.MATA_KANAN), null);
  });

  it("menghitung EAR = (vertikal1 + vertikal2) / (2 * horizontal)", () => {
    // lebar 0.2, tinggi 0.1 -> EAR = (0.1 + 0.1) / (2 * 0.2) = 0.5
    const l = buatMata(0.2, 0.1);
    dekat(hitungEARMata(l, LANDMARK.MATA_KANAN) ?? 0, 0.5, 1e-9, "EAR satu mata");
  });

  it("mata tertutup memberi EAR mendekati nol", () => {
    const l = buatMata(0.2, 0.0001);
    const ear = hitungEARMata(l, LANDMARK.MATA_KANAN) ?? -1;
    ok(ear < 0.01, `EAR tertutup=${ear} harus < 0.01`);
  });

  it("mata terbuka lebar memberi EAR besar", () => {
    const l = buatMata(0.2, 0.19);
    const ear = hitungEARMata(l, LANDMARK.MATA_KANAN) ?? 0;
    ok(ear > 0.9, `EAR lebar=${ear} harus > 0.9`);
  });

  it("hitungEAR memakai rata-rata kedua mata", () => {
    const l = buatMata(0.2, 0.1);
    dekat(hitungEAR(l) ?? 0, 0.5, 1e-9, "EAR gabungan");
  });

  it("hitungEAR mengembalikan null ketika tidak ada mata terbaca", () => {
    strictEqual(hitungEAR(landmarkDasar()), null);
  });

  it("EAR mengoreksi rasio aspek ke ruang isotropik", () => {
    const rasio = 16 / 9;
    // Lebar 0.1 di ruang ternormalisasi berarti 0.1 * (16/9) di ruang persegi.
    const l = buatMata(0.1 / rasio, 0.03);
    dekat(hitungEAR(l, rasio)!, 0.3, 1e-6, "EAR isotropik 16:9");
  });
});

// ---------------------------------------------------------------------------
// Ambang dan histeresis
// ---------------------------------------------------------------------------

describe("ear: ambang adaptif", () => {
  const k = KONFIGURASI_DEFAULT.ear;

  it("ambang tutup = baseline * 0.8 (SAD 3.1.4)", () => {
    dekat(hitungAmbangTutup(0.3, k), 0.24, 1e-9, "ambang tutup");
  });

  it("ambang tidak turun di bawah earMinimum", () => {
    const kecil = hitungAmbangTutup(0.01, k);
    strictEqual(kecil, k.earMinimum);
  });
});

describe("ear: histeresis KlasifikasiMata", () => {
  const k = KONFIGURASI_DEFAULT.ear; // histeresisFrame = 2

  it("satu frame tertutup belum cukup untuk menutup status", () => {
    const m = new KlasifikasiMata(k);
    strictEqual(m.proses(0.1, 0.3, 0.24), "open");
  });

  it("dua frame berturut-turut menutup status", () => {
    const m = new KlasifikasiMata(k);
    m.proses(0.1, 0.3, 0.24);
    strictEqual(m.proses(0.1, 0.3, 0.24), "closed");
  });

  it("berkedip sesaat tidak menutup mata", () => {
    const m = new KlasifikasiMata(k);
    m.proses(0.3, 0.3, 0.24);
    m.proses(0.1, 0.3, 0.24); // 1 frame tertutup
    strictEqual(m.proses(0.3, 0.3, 0.24), "open");
  });

  it("EAR di zona transisi setelah tertutup menjadi squint, bukan berkedip", () => {
    const m = new KlasifikasiMata(k);
    m.proses(0.1, 0.3, 0.24);
    m.proses(0.1, 0.3, 0.24);
    strictEqual(m.status, "closed");
    // 0.25: di atas ambang 0.24, di bawah ambang squint 0.27 dan ambang buka
    // 0.264 -> kandidat squint. Butuh 2 frame karena histeresisFrame = 2.
    strictEqual(m.proses(0.25, 0.3, 0.24), "closed");
    strictEqual(m.proses(0.25, 0.3, 0.24), "squint");
  });

  it("reset mengembalikan state ke awal", () => {
    const m = new KlasifikasiMata(k);
    m.tandaiKalibrasiSelesai();
    m.proses(0.1, 0.3, 0.24);
    m.proses(0.1, 0.3, 0.24);
    strictEqual(m.status, "closed");
    m.reset();
    strictEqual(m.status, "open");
    strictEqual(m.sedangKalibrasi, true);
  });

  it("histeresis berbasis waktu menahan transisi sebelum durasi tercapai", () => {
    const m = new KlasifikasiMata(k, 150);
    strictEqual(m.proses(0.1, 0.3, 0.24, 1000), "open");
    strictEqual(m.proses(0.1, 0.3, 0.24, 1100), "open");
    strictEqual(m.proses(0.1, 0.3, 0.24, 1160), "closed");
  });
});

// ---------------------------------------------------------------------------
// Kalibrasi baseline EAR
// ---------------------------------------------------------------------------

describe("ear: KalibrasiEar", () => {
  const k = KONFIGURASI_DEFAULT.ear;

  /** Jam palsu agar jendela kalibrasi bisa digeser secara deterministik. */
  function jamPalsu(mulai: number): { jam: () => number; maju: (ms: number) => void } {
    let t = mulai;
    return { jam: () => t, maju: (ms: number) => { t += ms; } };
  }

  it("baseline tetap null selama jendela kalibrasi berjalan", () => {
    const { jam, maju } = jamPalsu(1000);
    const kal = new KalibrasiEar(k, 1000, jam);
    kal.tambah(0.3);
    maju(1000);
    strictEqual(kal.tambah(0.3), null);
    strictEqual(kal.selesai, false);
  });

  it("baseline memakai median, tahan terhadap sampel ekstrem", () => {
    const { jam, maju } = jamPalsu(1000);
    const kal = new KalibrasiEar(k, 1000, jam);
    for (const v of [0.2, 0.3, 0.3, 0.3, 0.31, 0.05]) {
      kal.tambah(v);
      maju(100);
    }
    maju(10_000); // jendela kalibrasi lewat
    const baseline = kal.tambah(0.3);
    strictEqual(kal.selesai, true);
    // Median dari [0.05, 0.2, 0.3, 0.3, 0.3, 0.31] = 0.3
    dekat(baseline ?? 0, 0.3, 1e-9, "median baseline");
  });

  it("baseline terkunci tidak berubah pada frame berikutnya", () => {
    const { jam, maju } = jamPalsu(1000);
    const kal = new KalibrasiEar(k, 1000, jam);
    for (const v of [0.25, 0.3, 0.35]) {
      kal.tambah(v);
      maju(100);
    }
    maju(10_000);
    const pertama = kal.tambah(0.3);
    strictEqual(kal.tambah(0.01), pertama, "baseline harus sticky");
  });

  it("sampel di luar rentang wajar dibuang", () => {
    const { jam, maju } = jamPalsu(1000);
    const kal = new KalibrasiEar(k, 1000, jam);
    kal.tambah(0.9); // > earMaksimum, dibuang
    kal.tambah(0.01); // < earMinimum, dibuang
    maju(10_000);
    const baseline = kal.tambah(0.3);
    dekat(baseline ?? 0, 0.3, 1e-9, "baseline tanpa sampel ekstrem");
  });

  it("tanpa sampel valid, baseline tetap terkunci di nilai tengah", () => {
    const { jam, maju } = jamPalsu(1000);
    const kal = new KalibrasiEar(k, 1000, jam);
    kal.tambah(0.0);
    maju(10_000);
    const baseline = kal.tambah(0.0);
    strictEqual(kal.selesai, true);
    dekat(baseline ?? 0, (k.earMinimum + k.earMaksimum) / 2, 1e-9);
  });

  it("progres bergerak dari 0 ke 1 lalu stabil", () => {
    const { jam, maju } = jamPalsu(1000);
    const kal = new KalibrasiEar(k, 1000, jam);
    strictEqual(kal.progres, 0);
    maju(3500);
    dekat(kal.progres, 0.5, 1e-9, "progres tengah");
    maju(4000);
    strictEqual(kal.progres, 1, "progres tidak boleh melewati 1");
    kal.tambah(0.3);
    strictEqual(kal.progres, 1, "progres stabil setelah selesai");
  });
});

// ---------------------------------------------------------------------------
// Head pose
// ---------------------------------------------------------------------------

describe("headpose: ekstrakPoseDariMatriks", () => {
  it("mengembalikan null bila matriks tidak lengkap", () => {
    strictEqual(ekstrakPoseDariMatriks([1, 0, 0]), null);
  });

  it("mengembalikan pose nol untuk matriks identitas", () => {
    const identitas = [
      1, 0, 0, 0,
      0, 1, 0, 0,
      0, 0, 1, 0,
      0, 0, 0, 1,
    ];
    deepStrictEqual(ekstrakPoseDariMatriks(identitas), {
      yaw: 0,
      pitch: 0,
      roll: 0,
    });
  });

  it("mengekstrak rotasi yaw 3D dengan benar", () => {
    const rad = (20 * Math.PI) / 180;
    const c = Math.cos(rad);
    const s = Math.sin(rad);
    // Column-major R_y(20°): col0=(c,0,-s), col1=(0,1,0), col2=(s,0,c).
    const ry = [
      c, 0, -s, 0,
      0, 1, 0, 0,
      s, 0, c, 0,
      0, 0, 0, 1,
    ];
    const pose = ekstrakPoseDariMatriks(ry)!;
    dekat(pose.yaw, 20, 0.1, "yaw 3D");
    dekat(pose.pitch, 0, 0.1, "pitch 3D");
    dekat(pose.roll, 0, 0.1, "roll 3D");
  });

  it("mengekstrak rotasi pitch dan roll 3D dengan benar", () => {
    const pRad = (20 * Math.PI) / 180;
    const cp = Math.cos(pRad);
    const sp = Math.sin(pRad);
    // Column-major R_x(20°): col0=(1,0,0), col1=(0,cp,sp), col2=(0,-sp,cp).
    const rx = [
      1, 0, 0, 0,
      0, cp, sp, 0,
      0, -sp, cp, 0,
      0, 0, 0, 1,
    ];
    const poseP = ekstrakPoseDariMatriks(rx)!;
    dekat(poseP.pitch, 20, 0.1, "pitch 3D");
    dekat(poseP.yaw, 0, 0.1, "yaw 3D pada pitch");
    dekat(poseP.roll, 0, 0.1, "roll 3D pada pitch");

    const rRad = (15 * Math.PI) / 180;
    const cr = Math.cos(rRad);
    const sr = Math.sin(rRad);
    // Column-major R_z(15°): col0=(cr,sr,0), col1=(-sr,cr,0), col2=(0,0,1).
    const rz = [
      cr, sr, 0, 0,
      -sr, cr, 0, 0,
      0, 0, 1, 0,
      0, 0, 0, 1,
    ];
    const poseR = ekstrakPoseDariMatriks(rz)!;
    dekat(poseR.roll, 15, 0.1, "roll 3D");
    dekat(poseR.yaw, 0, 0.1, "yaw 3D pada roll");
    dekat(poseR.pitch, 0, 0.1, "pitch 3D pada roll");
  });
});

describe("headpose: ruang persegi", () => {
  it("menskala x dengan rasio aspek dan tidak menyentuh y", () => {
    const l = landmarkDasar();
    l[0] = { x: 0.25, y: 0.75, z: 0 };
    const ruang = keRuangPersegi(l, 2);
    dekat(ruang[0][0], 0.5, 1e-9, "x terskala");
    dekat(ruang[0][1], 0.75, 1e-9, "y tidak terskala");
  });

  it("meng-clamp rasio aspek tidak wajar agar tidak mendistorsi roll", () => {
    const l = landmarkDasar();
    l[0] = { x: 0.5, y: 0.5, z: 0 };
    const ruang = keRuangPersegi(l, 1000);
    dekat(ruang[0][0], 0.5 * 10, 1e-9, "rasio di-clamp ke maksimum 10");
  });
});

describe("headpose: hitungMetrik", () => {
  it("mengembalikan null bila landmark wajib hilang", () => {
    strictEqual(hitungMetrik(landmarkDasar(), 4 / 3), null);
  });

  it("roll = 0 pada wajah datar", () => {
    const m = hitungMetrik(buatLandmarkSynthet(0, 0, 0), 4 / 3);
    dekat(m?.roll ?? 99, 0, 1e-6, "roll netral");
  });

  it("yaw = 0 pada wajah datar", () => {
    const m = hitungMetrik(buatLandmarkSynthet(0, 0, 0), 4 / 3);
    dekat(m?.yawMetrik ?? 99, 0, 1e-6, "yawMetrik netral");
  });

  it("yawMetrik bertanda sama dengan arah yaw input", () => {
    const kanan = hitungMetrik(buatLandmarkSynthet(20, 0, 0), 4 / 3);
    const kiri = hitungMetrik(buatLandmarkSynthet(-20, 0, 0), 4 / 3);
    ok((kanan?.yawMetrik ?? 0) > 0, "yaw positif harus menghasilkan yawMetrik > 0");
    ok((kiri?.yawMetrik ?? 0) < 0, "yaw negatif harus menghasilkan yawMetrik < 0");
  });
});

describe("headpose: EstimatorKepala pada landmark sintetis", () => {
  const k = KONFIGURASI_DEFAULT.kepala;
  const RASIO = 4 / 3;

  /**
   * Estimator dengan offset pitch yang sudah terkunci pada posisi netral.
   * Memakai jam palsu agar kunciOffset terjadi deterministik.
   */
  function estimatorTerkalibrasi(): EstimatorKepala {
    let t = 1000;
    const jam = () => t;
    const est = new EstimatorKepala(k, 7000, 1000, jam);
    est.estimasi(buatLandmarkSynthet(0, 0, 0), RASIO);
    t += 8000; // jendela kalibrasi lewat pada frame berikutnya
    est.estimasi(buatLandmarkSynthet(0, 0, 0), RASIO);
    strictEqual(est.sedangKalibrasi, false, "offset pitch harus terkunci");
    return est;
  }

  it("roll eksak untuk landmark yang konsisten", () => {
    // Roll memakai rata-rata bergerak 15 frame, jadi setiap sudut harus
    // diulang sampai buffer penuh agar hasil tidak tertinggal.
    const JANGKA = 15;
    for (const sudut of [-30, -15, 0, 15, 30]) {
      const est = estimatorTerkalibrasi();
      let o: { yaw: number; pitch: number; roll: number } | null = null;
      for (let i = 0; i < JANGKA; i++) {
        o = est.estimasi(buatLandmarkSynthet(0, 0, sudut), RASIO);
      }
      dekat(o?.roll ?? 999, sudut, 0.05, `roll ${sudut} derajat`);
    }
  });

  it("roll eksak pada yaw saja (pitch = 0)", () => {
    // Tanpa pitch, kedua ujung mata tetap segaris meski wajah menoleh.
    for (const yaw of [-30, 30]) {
      const est = estimatorTerkalibrasi();
      let o: { roll: number } | null = null;
      for (let i = 0; i < 15; i++) {
        o = est.estimasi(buatLandmarkSynthet(yaw, 0, 0), RASIO);
      }
      dekat(o?.roll ?? 999, 0, 0.05, `roll saat yaw=${yaw} pitch=0`);
    }
  });

  it("roll bergeser ketika yaw dan pitch digabung (batasan geometri 2 titik)", () => {
    // Roll dihitung dari dua titik mata. Pada model silinder, yaw mencampur
    // koordinat x ke z sehingga pitch menggeser kedua ujung mata berbeda
    // besar dan garis mata tampak miring. Ini perilaku yang diharapkan dari
    // estimator dua titik, bukan regresi: roll hanya metadata dan tidak
    // dipakai untuk alarm, sehingga toleransi di sini besar.
    const est = estimatorTerkalibrasi();
    let atas: { roll: number } | null = null;
    let bawah: { roll: number } | null = null;
    for (let i = 0; i < 15; i++) atas = est.estimasi(buatLandmarkSynthet(30, 20, 0), RASIO);
    for (let i = 0; i < 30; i++) bawah = est.estimasi(buatLandmarkSynthet(30, -20, 0), RASIO);

    ok(
      (atas?.roll ?? 0) > 0 && (bawah?.roll ?? 0) < 0,
      `tanda roll harus berlawanan: atas=${atas?.roll} bawah=${bawah?.roll}`
    );
    ok(
      Math.abs(atas?.roll ?? 999) < KONFIGURASI_DEFAULT.kepala.ambangRoll,
      `roll ${atas?.roll} melewati ambangRoll ${KONFIGURASI_DEFAULT.kepala.ambangRoll}`
    );
  });

  it("yaw mengikuti arah dan besar yang benar", () => {
    const est = estimatorTerkalibrasi();
    est.estimasi(buatLandmarkSynthet(0, 0, 0), RASIO);
    for (const sudut of [-30, -15, 15, 30]) {
      const o = est.estimasi(buatLandmarkSynthet(sudut, 0, 0), RASIO);
      ok(o !== null, "orientasi tidak boleh null");
      ok(
        Math.sign(o.yaw) === Math.sign(sudut),
        `yaw hasil ${o.yaw} untuk input ${sudut}: tanda tidak cocok`
      );
      // Model silinder mentorok; toleransi MAE 10 derajat dari SAD 3.1.3.
      ok(
        Math.abs(o.yaw - sudut) <= 10,
        `yaw hasil ${o.yaw} untuk input ${sudut} melebihi MAE 10 derajat`
      );
    }
  });

  it("pitch positif berarti mendongak (ambang +15/-10)", () => {
    const est = estimatorTerkalibrasi();
    est.estimasi(buatLandmarkSynthet(0, 0, 0), RASIO);
    const atas = est.estimasi(buatLandmarkSynthet(0, 20, 0), RASIO);
    const bawah = est.estimasi(buatLandmarkSynthet(0, -20, 0), RASIO);
    ok((atas?.pitch ?? 0) > 0, `pitch mendongak harus > 0, dapat ${atas?.pitch}`);
    ok((bawah?.pitch ?? 0) < 0, `pitch menunduk harus < 0, dapat ${bawah?.pitch}`);
  });

  it("posisi netral menghasilkan orientasi mendekati nol", () => {
    const est = estimatorTerkalibrasi();
    est.estimasi(buatLandmarkSynthet(0, 0, 0), RASIO);
    const o = est.estimasi(buatLandmarkSynthet(0, 0, 0), RASIO);
    dekat(o?.yaw ?? 99, 0, 0.5, "yaw netral");
    dekat(o?.pitch ?? 99, 0, 1.0, "pitch netral");
  });

  it("ringkasanåŒºåˆ† ambang sesuai SAD 3.1.3", () => {
    const est = estimatorTerkalibrasi();
    strictEqual(est.ringkasan({ yaw: 0, pitch: 0, roll: 0 }), "netral");
    strictEqual(est.ringkasan({ yaw: 20, pitch: 0, roll: 0 }), "menoleh");
    strictEqual(est.ringkasan({ yaw: 0, pitch: 16, roll: 0 }), "mendongak");
    strictEqual(est.ringkasan({ yaw: 0, pitch: -11, roll: 0 }), "menunduk");
  });

  it("arahMenoleh menandai kiri/kanan hanya di luar ambang", () => {
    const est = estimatorTerkalibrasi();
    strictEqual(est.arahMenoleh({ yaw: 5, pitch: 0, roll: 0 }), null);
    strictEqual(est.arahMenoleh({ yaw: -20, pitch: 0, roll: 0 }), "kiri");
    strictEqual(est.arahMenoleh({ yaw: 20, pitch: 0, roll: 0 }), "kanan");
  });

  it("diLuarAmbang mencerminkan ringkasan", () => {
    const est = estimatorTerkalibrasi();
    strictEqual(est.diLuarAmbang({ yaw: 0, pitch: 0, roll: 0 }), false);
    strictEqual(est.diLuarAmbang({ yaw: 30, pitch: 0, roll: 0 }), true);
  });
});

// ---------------------------------------------------------------------------
// Ekspresi
// ---------------------------------------------------------------------------

describe("expression: metrik", () => {
  it("mengembalikan null bila landmark ekspresi tidak lengkap", () => {
    strictEqual(hitungMetrikEkspresi(landmarkDasar(), 4 / 3), null);
  });

  it("metrik terhitung pada wajah lengkap", () => {
    const l = buatLandmarkSynthet(0, 0, 0);
    // Isi mulut dan alis agar fungsi tidak menolak.
    l[LANDMARK.MULUT_KIRI] = { x: 0.45, y: 0.6, z: 0 };
    l[LANDMARK.MULUT_KANAN] = { x: 0.55, y: 0.6, z: 0 };
    l[LANDMARK.MULUT_ATAS] = { x: 0.5, y: 0.59, z: 0 };
    l[LANDMARK.MULUT_BAWAH] = { x: 0.5, y: 0.61, z: 0 };
    l[LANDMARK.ALIS_KIRI_1] = { x: 0.45, y: 0.45, z: 0 };
    l[LANDMARK.ALIS_KIRI_2] = { x: 0.46, y: 0.45, z: 0 };
    l[LANDMARK.ALIS_KANAN_1] = { x: 0.55, y: 0.45, z: 0 };
    l[LANDMARK.ALIS_KANAN_2] = { x: 0.56, y: 0.45, z: 0 };
    const m = hitungMetrikEkspresi(l, 4 / 3);
    ok(m !== null, "metrik tidak boleh null pada wajah lengkap");
    ok(m.lebarMulut > 0, "lebarMulut harus positif");
  });
});

describe("expression: klasifikasi dengan baseline", () => {
  const k = KONFIGURASI_DEFAULT.ekspresi;
  const NETRAL = { lebarMulut: 0.4, tinggiMulut: 0.01, angkatMulut: 0.2, angkatAlis: 0.1 };

  /**
   * Klasifikasi dengan baseline terkunci pada metrik netral di atas.
   * Jam palsu membuat penguncian baseline deterministik.
   */
  function terkalibrasi(): KlasifikasiEkspresi {
    let t = 1000;
    const c = new KlasifikasiEkspresi(k, 7000, 1000, () => t);
    c.klasifikasi(NETRAL);
    t += 8000;
    c.klasifikasi(NETRAL);
    strictEqual(c.sedangKalibrasi, false, "baseline harus terkunci");
    return c;
  }

  it("selama kalibrasi selalu mengembalikan neutral", () => {
    const c = new KlasifikasiEkspresi(k, 7000, 1000, () => 1000);
    strictEqual(c.sedangKalibrasi, true);
    strictEqual(
      c.klasifikasi({ lebarMulut: 0.9, tinggiMulut: 0.3, angkatMulut: 0.4, angkatAlis: 0.3 }),
      "neutral"
    );
  });

  it("klasifikasi null bila metrik null", () => {
    const c = terkalibrasi();
    strictEqual(c.klasifikasi(null), null);
  });

  it("mulut lebar + sudut terangkat = senyum", () => {
    const c = terkalibrasi();
    // lebar 0.55 >= 0.4 * 1.25 = 0.5, dan angkatMulut naik 0.05 > 0.005
    strictEqual(c.klasifikasi({ ...NETRAL, lebarMulut: 0.55, angkatMulut: 0.25 }), "smile");
  });

  it("alis terangkat + mulut terbuka = terkejut", () => {
    const c = terkalibrasi();
    // angkatAlis 0.1 + 0.03 >= 0.012, tinggiMulut 0.05 > 0.4 * 0.05 = 0.02
    strictEqual(c.klasifikasi({ ...NETRAL, angkatAlis: 0.13, tinggiMulut: 0.05 }), "surprised");
  });

  it("alis turun + mulut tertutup = kesal", () => {
    const c = terkalibrasi();
    // angkatAlis 0.1 -> 0.09 (turun >= 0.006), tinggiMulut 0.01 <= 0.4 * 0.6
    strictEqual(c.klasifikasi({ ...NETRAL, angkatAlis: 0.09 }), "angry");
  });

  it("tidak ada aturan terpenuhi = neutral", () => {
    const c = terkalibrasi();
    strictEqual(c.klasifikasi(NETRAL), "neutral");
  });

  it("senyum menang ketika beberapa aturan terpenuhi sekaligus", () => {
    const c = terkalibrasi();
    // SambilTERSenyum, alis juga naik dan mulut agak terbuka.
    strictEqual(
      c.klasifikasi({ lebarMulut: 0.55, angkatMulut: 0.25, angkatAlis: 0.13, tinggiMulut: 0.05 }),
      "smile"
    );
  });
});

// ---------------------------------------------------------------------------
// Validasi akurasi CV (R6) — skenario sintetis
// ---------------------------------------------------------------------------
describe("cv validation: MAE pada landmark sintetis", () => {
  const RASIO = 4 / 3;
  const SUDUT = [-25, -15, -5, 0, 5, 15, 25];

  it("MAE yaw <= 10 derajat", () => {
    let t = 1000;
    const jam = () => t;
    const est = new EstimatorKepala(KONFIGURASI_DEFAULT.kepala, 7000, 1000, jam);
    est.estimasi(buatLandmarkSynthet(0, 0, 0), RASIO);
    t += 8000;
    est.estimasi(buatLandmarkSynthet(0, 0, 0), RASIO);
    let totalErr = 0;
    for (const s of SUDUT) {
      const o = est.estimasi(buatLandmarkSynthet(s, 0, 0), RASIO);
      totalErr += Math.abs((o?.yaw ?? 0) - s);
    }
    const mae = totalErr / SUDUT.length;
    ok(mae <= 10, `MAE yaw ${mae.toFixed(2)} > 10`);
  });

  it("EAR threshold memisahkan mata terbuka vs tertutup", () => {
    const k = KONFIGURASI_DEFAULT.ear;
    const terbuka = buatMata(0.2, 0.12);
    const tertutup = buatMata(0.2, 0.02);
    const earBuka = hitungEAR(terbuka) ?? 0;
    const earTutup = hitungEAR(tertutup) ?? 0;
    const ambang = hitungAmbangTutup(0.3, k);
    ok(earBuka > ambang, `EAR terbuka ${earBuka} harus > ambang ${ambang}`);
    ok(earTutup <= ambang, `EAR tertutup ${earTutup} harus <= ambang ${ambang}`);
  });
});

// ---------------------------------------------------------------------------
// Smoke test lintas-modul
// ---------------------------------------------------------------------------

describe("expression: klasifikasiDariBlendshapes", () => {
  it("mengembalikan null bila daftar kosong", () => {
    strictEqual(klasifikasiDariBlendshapes([]), null);
    strictEqual(klasifikasiDariBlendshapes(null), null);
  });

  it("mengklasifikasi smile, surprised, angry, dan neutral", () => {
    strictEqual(
      klasifikasiDariBlendshapes([
        { categoryName: "mouthSmileLeft", score: 0.7 },
        { categoryName: "mouthSmileRight", score: 0.8 },
      ])?.ekspresi,
      "smile"
    );
    strictEqual(
      klasifikasiDariBlendshapes([
        { categoryName: "jawOpen", score: 0.6 },
        { categoryName: "browInnerUp", score: 0.5 },
      ])?.ekspresi,
      "surprised"
    );
    strictEqual(
      klasifikasiDariBlendshapes([
        { categoryName: "browDownLeft", score: 0.7 },
        { categoryName: "browDownRight", score: 0.6 },
        { categoryName: "jawOpen", score: 0.05 },
      ])?.ekspresi,
      "angry"
    );
    strictEqual(
      klasifikasiDariBlendshapes([{ categoryName: "mouthSmileLeft", score: 0.05 }])?.ekspresi,
      "neutral"
    );
  });
});

describe("quality: evaluasi pencahayaan", () => {
  it("mengembalikan 0 untuk buffer kosong", () => {
    strictEqual(hitungLuminansiRataRata([]), 0);
  });

  it("menghitung luminansi relatif Rec. 709 dengan benar", () => {
    // 2 piksel putih (255,255,255,255)
    dekat(hitungLuminansiRataRata([255, 255, 255, 255, 255, 255, 255, 255]), 255, 0.1);
    // 1 piksel hijau murni (0,255,0,255) -> 0.7152 * 255 ≈ 182.4
    dekat(hitungLuminansiRataRata([0, 255, 0, 255]), 182.4, 0.1);
  });

  it("mengklasifikasi level cahaya dengan tepat", () => {
    strictEqual(evaluasiKualitasSinyal(20).level, "TERLALU_GELAP");
    strictEqual(evaluasiKualitasSinyal(55).level, "REDUP");
    strictEqual(evaluasiKualitasSinyal(128).level, "BAIK");
    strictEqual(evaluasiKualitasSinyal(245).level, "TERLALU_TERANG");
  });
});

describe("bodyActivity: mode adaptif & aktivitas seluruh badan", () => {
  function buatPoseDasar() {
    const pose = Array.from({ length: 33 }, () => ({
      x: 0.5,
      y: 0.5,
      z: 0,
      visibility: 0.9,
    }));
    // Postur berdiri tegak default
    pose[POSE_LANDMARK.BAHU_KIRI] = { x: 0.42, y: 0.28, z: 0, visibility: 0.95 };
    pose[POSE_LANDMARK.BAHU_KANAN] = { x: 0.58, y: 0.28, z: 0, visibility: 0.95 };
    pose[POSE_LANDMARK.PINGGUL_KIRI] = { x: 0.44, y: 0.55, z: 0, visibility: 0.95 };
    pose[POSE_LANDMARK.PINGGUL_KANAN] = { x: 0.56, y: 0.55, z: 0, visibility: 0.95 };
    pose[POSE_LANDMARK.LUTUT_KIRI] = { x: 0.44, y: 0.78, z: 0, visibility: 0.95 };
    pose[POSE_LANDMARK.LUTUT_KANAN] = { x: 0.56, y: 0.78, z: 0, visibility: 0.95 };
    pose[POSE_LANDMARK.KAKI_KIRI] = { x: 0.44, y: 0.95, z: 0, visibility: 0.95 };
    pose[POSE_LANDMARK.KAKI_KANAN] = { x: 0.56, y: 0.95, z: 0, visibility: 0.95 };
    pose[POSE_LANDMARK.PERGELANGAN_KIRI] = { x: 0.4, y: 0.52, z: 0, visibility: 0.9 };
    pose[POSE_LANDMARK.PERGELANGAN_KANAN] = { x: 0.6, y: 0.52, z: 0, visibility: 0.9 };
    return pose;
  }

  it("memilih WAJAH_SAJA bila pose null atau lutut tidak terlihat", () => {
    strictEqual(tentukanModeSensor(null), "WAJAH_SAJA");
    const tanpaLutut = buatPoseDasar();
    tanpaLutut[POSE_LANDMARK.LUTUT_KIRI].visibility = 0.1;
    strictEqual(tentukanModeSensor(tanpaLutut), "WAJAH_SAJA");
    strictEqual(tentukanModeSensor(buatPoseDasar()), "SELURUH_BADAN");
  });

  it("mengenali berdiri, duduk, jongkok, angkat tangan, melambai, membungkuk, berbaring", () => {
    const clf = new KlasifikasiAktivitasTubuh({
      delayAktivitasMs: 0,
      minVisibilitas: 0.5,
      ambangGerakMelambai: 0.04,
      ambangGerakBerjalan: 0.035,
    });

    strictEqual(clf.proses(buatPoseDasar(), 1000).aktivitas, "berdiri");

    const duduk = buatPoseDasar();
    duduk[POSE_LANDMARK.LUTUT_KIRI].y = 0.66;
    duduk[POSE_LANDMARK.LUTUT_KANAN].y = 0.66;
    strictEqual(clf.proses(duduk, 1100).aktivitas, "duduk");

    const jongkok = buatPoseDasar();
    jongkok[POSE_LANDMARK.LUTUT_KIRI].y = 0.58;
    jongkok[POSE_LANDMARK.LUTUT_KANAN].y = 0.58;
    strictEqual(clf.proses(jongkok, 1200).aktivitas, "jongkok");

    const angkat = buatPoseDasar();
    angkat[POSE_LANDMARK.PERGELANGAN_KANAN] = { x: 0.62, y: 0.15, z: 0, visibility: 0.95 };
    strictEqual(clf.proses(angkat, 1300).aktivitas, "angkat_tangan");

    // Sequence melambai: tangan kanan di atas bahu bergerak kanan -> kiri -> kanan
    const clfLambai = new KlasifikasiAktivitasTubuh({
      delayAktivitasMs: 0,
      minVisibilitas: 0.5,
      ambangGerakMelambai: 0.04,
      ambangGerakBerjalan: 0.035,
    });
    const xs = [0.6, 0.7, 0.62, 0.72];
    let hasilLambai = "diam";
    xs.forEach((x, idx) => {
      const p = buatPoseDasar();
      p[POSE_LANDMARK.PERGELANGAN_KANAN] = { x, y: 0.14, z: 0, visibility: 0.95 };
      hasilLambai = clfLambai.proses(p, 2000 + idx * 120).aktivitas;
    });
    strictEqual(hasilLambai, "melambai");

    const membungkuk = buatPoseDasar();
    membungkuk[POSE_LANDMARK.BAHU_KIRI].x = 0.64;
    membungkuk[POSE_LANDMARK.BAHU_KANAN].x = 0.78;
    strictEqual(clf.proses(membungkuk, 2600).aktivitas, "membungkuk");

    const berbaring = buatPoseDasar();
    berbaring[POSE_LANDMARK.BAHU_KIRI] = { x: 0.2, y: 0.52, z: 0, visibility: 0.95 };
    berbaring[POSE_LANDMARK.BAHU_KANAN] = { x: 0.2, y: 0.58, z: 0, visibility: 0.95 };
    berbaring[POSE_LANDMARK.PINGGUL_KIRI] = { x: 0.6, y: 0.52, z: 0, visibility: 0.95 };
    berbaring[POSE_LANDMARK.PINGGUL_KANAN] = { x: 0.6, y: 0.58, z: 0, visibility: 0.95 };
    strictEqual(clf.proses(berbaring, 2700).aktivitas, "berbaring");
  });

  it("delayAktivitasMs menahan perubahan label sampai durasi tercapai", () => {
    const clf = new KlasifikasiAktivitasTubuh({
      delayAktivitasMs: 300,
      minVisibilitas: 0.5,
      ambangGerakMelambai: 0.04,
      ambangGerakBerjalan: 0.035,
    });
    const angkat = buatPoseDasar();
    angkat[POSE_LANDMARK.PERGELANGAN_KANAN] = { x: 0.62, y: 0.14, z: 0, visibility: 0.95 };

    strictEqual(clf.proses(angkat, 1000).aktivitas, "diam");
    strictEqual(clf.proses(angkat, 1200).aktivitas, "diam");
    strictEqual(clf.proses(angkat, 1350).aktivitas, "angkat_tangan");
  });
});

describe("integrasi: alur nilai minimum", () => {
  it("urutan nilai yang dipakai pipeline konsisten antar modul", () => {
    // Meniru pipeline: EAR -> ambang -> status, lalu kepala pada wajah yang sama.
    const k = KONFIGURASI_DEFAULT.ear;
    const l = buatMata(0.2, 0.1);
    const ear = hitungEAR(l) ?? 0;

    let t = 1000;
    const kal = new KalibrasiEar(k, 1000, () => t);
    kal.tambah(ear);
    t += 8000;
    const baseline = kal.tambah(ear);
    ok(baseline !== null, "baseline harus terkunci");
    const ambang = hitungAmbangTutup(baseline, k);
    const status = new KlasifikasiMata(k);
    status.tandaiKalibrasiSelesai();
    // EAR 0.5 jauh di atas ambang 0.24 => terbuka
    strictEqual(status.proses(ear, baseline, ambang), "open");

    let tk = 1000;
    const kepala = new EstimatorKepala(KONFIGURASI_DEFAULT.kepala, 7000, 1000, () => tk);
    kepala.estimasi(buatLandmarkSynthet(0, 0, 0), 4 / 3);
    tk += 8000;
    const o = kepala.estimasi(buatLandmarkSynthet(0, 0, 0), 4 / 3);
    ok(o !== null, "orientasi kepala tidak boleh null pada landmark sintetis");
    strictEqual(kepala.sedangKalibrasi, false, "offset pitch harus terkunci");
  });
});
