    let activeTab = 'monitor';
    let isCameraActive = false;
    let isSessionActive = false;
    let activeSessionId = null;
    let sessionTimerInterval = null;
    let sessionStartTime = null;
    let wsConnection = null;

    // Satu Pipeline dipakai ulang: model MediaPipe (~26 MB WASM + 3,7 MB task)
    // hanya dimuat sekali, kamera bisa dimatikan/dinyalakan tanpa reload.
    // Modul ESM diimpor dinamis agar script inline tetap berfungsi sebagai
    // classic script untuk handler onclick.
    let pipeline = null;
    let pipelineModulePromise = null;
    let isPipelineBusy = false;
    let terakhirPostFallbackMs = 0;
    let fokusFrameTerhitung = 0;
    let totalFrameTerhitung = 0;

    // Import terjemahan label (ESM → di-transpile oleh TSC ke commonjs inline)
    const EKSPRESI_LABEL = { neutral: "Netral", smile: "Senyum", surprised: "Terkejut", angry: "Marah", sad: "Sedih", fear: "Takut", disgust: "Jijik" };
    const STATUS_MATA_LABEL = { open: "Terbuka", closed: "Tertutup", squint: "Menyipit" };

    const STATUS_KAMERA_LABEL = {
      IDLE: 'Kamera mati',
      MENYIAPKAN: 'Menyiapkan model & kamera…',
      AKTIF: 'Kamera aktif',
      TERHIDUP: 'Kamera terputus',
      IZIN_DITOLAK: 'Izin kamera ditolak',
      TIDAK_DIDUKUNG: 'Kamera tidak ditemukan / tidak didukung',
      GAGAL: 'Gagal memuat model atau kamera',
    };
    const EKSPRESI_ICON = { neutral: '😐', smile: '😊', surprised: '😲', angry: '😠', sad: '😢', fear: '😨', disgust: '🤢' };

    async function muatPipeline() {
      if (!pipelineModulePromise) {
        pipelineModulePromise = import('./dist/vision/pipeline.js')
          .catch(e => { pipelineModulePromise = null; throw e; });
      }
      return pipelineModulePromise;
    }

    // --- Tab Navigation ---
    function switchTab(tabId) {
      activeTab = tabId;
      // Sembunyikan semua konten tab
      document.querySelectorAll('.tab-content').forEach(el => el.classList.remove('active'));
      // Reset semua tombol navigasi (sidebar + bottom-nav)
      document.querySelectorAll('.sidebar-item, .tab-btn').forEach(el => {
        el.classList.remove('is-active', 'bg-blue-600', 'text-white', 'shadow-sm');
        el.classList.add('text-slate-300');
      });

      // Aktifkan konten target
      const targetTab = document.getElementById(`tab-${tabId}`);
      if (targetTab) targetTab.classList.add('active');

      // Aktifkan tombol sidebar
      const sidebarBtn = document.querySelector(`.sidebar-item[data-tab="${tabId}"]`);
      if (sidebarBtn) {
        sidebarBtn.classList.remove('text-slate-300');
        sidebarBtn.classList.add('is-active', 'bg-blue-600', 'text-white', 'border-blue-500/30');
      }

      // Aktifkan tombol bottom-nav
      const bottomNavBtn = document.querySelector(`.tab-btn[data-tab="${tabId}"]`);
      if (bottomNavBtn) {
        bottomNavBtn.classList.remove('text-slate-300');
        bottomNavBtn.classList.add('is-active', 'bg-blue-600', 'text-white', 'shadow-sm');
      }

      if (tabId === 'dashboard') loadDashboardMetrics();
      if (tabId === 'history') loadSessionsHistory();
      if (tabId === 'settings') loadSettings();
    }

    // --- Toast Helper ---
    function escapeHtml(str) {
      return String(str)
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
    }

    function showToast(msg, isError = false) {
      const toast = document.getElementById('toast');
      toast.textContent = msg;
      toast.className = `fixed bottom-6 right-6 px-4 py-3 rounded-xl shadow-2xl z-50 text-sm font-medium border ${isError ? 'bg-rose-900/90 text-rose-200 border-rose-700' : 'bg-slate-800 text-white border-slate-700'}`;
      toast.classList.remove('hidden');
      void toast.offsetWidth; // trigger reflow for transition
      toast.classList.add('toast-visible');
      setTimeout(() => toast.classList.remove('toast-visible', 'hidden'), 3500);
    }

    // --- User Auth & State ---
    let pernahLogin = false;

    // Kontrak error API memakai { status, code, message, details, timestamp }.
    // Fallback ke `detail` hanya untuk kompatibilitas dengan endpoint lama.
    async function ambilPesanError(res, fallback) {
      try {
        const body = await res.json();
        if (body && body.message) return body.message;
        if (body && typeof body.detail === 'string') return body.detail;
      } catch (e) { /* respons bukan JSON */ }
      return fallback;
    }

    function getCsrfToken() {
      const match = document.cookie.match(/(?:^|;\s*)hvm_csrf_token=([^;]*)/);
      return match ? decodeURIComponent(match[1]) : '';
    }

    function headerMutasi(denganJson = false) {
      const headers = {};
      if (denganJson) headers['Content-Type'] = 'application/json';
      const csrf = getCsrfToken();
      if (csrf) headers['x-csrf-token'] = csrf;
      return headers;
    }

    async function checkAuthStatus() {
      try {
        const res = await fetch('/api/v1/auth/status', { credentials: 'include' });
        if (!res.ok) {
          pernahLogin = false;
          showLoggedOut();
          return;
        }
        const auth = await res.json();
        if (auth.authenticated) {
          pernahLogin = true;
          document.getElementById('current-username').textContent = auth.username || 'Pengguna';
          document.getElementById('user-logged-in').classList.remove('hidden');
          document.getElementById('user-logged-in').classList.add('flex');
          document.getElementById('user-logged-out').classList.add('hidden');

          // Menu admin hanya ditampilkan bila backend mengizinkan (is_admin).
          const adminMenu = document.getElementById('admin-menu');
          if (adminMenu) {
            adminMenu.classList.toggle('hidden', !auth.is_admin);
            adminMenu.classList.toggle('flex', !!auth.is_admin);
          }
        } else {
          pernahLogin = false;
          showLoggedOut();
        }
      } catch (e) {
        pernahLogin = false;
        showLoggedOut();
      }
    }

    function showLoggedOut() {
      const loggedIn = document.getElementById('user-logged-in');
      loggedIn.classList.add('hidden');
      loggedIn.classList.remove('flex');
      const loggedOut = document.getElementById('user-logged-out');
      loggedOut.classList.remove('hidden');
      loggedOut.classList.add('flex');
      const adminMenu = document.getElementById('admin-menu');
      if (adminMenu) {
        adminMenu.classList.add('hidden');
        adminMenu.classList.remove('flex');
      }
    }

    let authMode = 'login';
    let authModalOpener = null;
    function openAuthModal(mode) {
      authMode = mode;
      const modal = document.getElementById('auth-modal');
      authModalOpener = document.activeElement instanceof HTMLElement
        ? document.activeElement
        : null;
      modal.classList.remove('hidden');
      modal.classList.add('flex', 'modal-visible');
      document.getElementById('modal-title').textContent = mode === 'login' ? 'Masuk ke Akun' : 'Daftar Akun Baru';
      document.getElementById('auth-submit-btn').textContent = mode === 'login' ? 'Masuk' : 'Daftar Sekarang';
      const errorMsg = document.getElementById('auth-error-msg');
      errorMsg.textContent = '';
      errorMsg.classList.add('hidden');

      // Login tidak boleh memaksa panjang 8 (akun lama mungkin lebih pendek).
      document.getElementById('auth-password').minLength = mode === 'register' ? 8 : 1;

      const emailWrapper = document.getElementById('email-field-wrapper');
      if (mode === 'register') {
        emailWrapper.classList.remove('hidden');
        document.getElementById('auth-email').required = true;
      } else {
        emailWrapper.classList.add('hidden');
        document.getElementById('auth-email').required = false;
      }
      setTimeout(function () {
        document.getElementById('auth-identifier').focus();
      }, 0);
    }

    function closeAuthModal() {
      const modal = document.getElementById('auth-modal');
      modal.classList.add('hidden');
      modal.classList.remove('flex', 'modal-visible');
      const errorMsg = document.getElementById('auth-error-msg');
      errorMsg.textContent = '';
      errorMsg.classList.add('hidden');
      document.getElementById('auth-password').value = '';
      if (authModalOpener && authModalOpener.isConnected && authModalOpener.getClientRects().length) {
        authModalOpener.focus();
      }
      authModalOpener = null;
    }

    document.getElementById('auth-modal').addEventListener('keydown', function (event) {
      if (event.key === 'Escape') {
        event.preventDefault();
        closeAuthModal();
        return;
      }
      if (event.key !== 'Tab') return;

      const modal = event.currentTarget;
      const fokusable = Array.from(modal.querySelectorAll(
        'button:not([disabled]), input:not([disabled]), [href], [tabindex]:not([tabindex="-1"])'
      )).filter(function (elemen) {
        return elemen.getClientRects().length > 0;
      });
      if (!fokusable.length) {
        event.preventDefault();
        return;
      }

      const pertama = fokusable[0];
      const terakhir = fokusable[fokusable.length - 1];
      if (event.shiftKey && (document.activeElement === pertama || !modal.contains(document.activeElement))) {
        event.preventDefault();
        terakhir.focus();
      } else if (!event.shiftKey && (document.activeElement === terakhir || !modal.contains(document.activeElement))) {
        event.preventDefault();
        pertama.focus();
      }
    });

    async function submitAuthForm(e) {
      e.preventDefault();
      const identifier = document.getElementById('auth-identifier').value.trim();
      const password = document.getElementById('auth-password').value;
      const errorMsg = document.getElementById('auth-error-msg');
      const submitBtn = document.getElementById('auth-submit-btn');
      const modeSaatIni = authMode;
      const labelAsli = modeSaatIni === 'login' ? 'Masuk' : 'Daftar Sekarang';

      errorMsg.classList.add('hidden');
      submitBtn.disabled = true;
      submitBtn.textContent = 'Memproses...';

      try {
        if (modeSaatIni === 'register') {
          const email = document.getElementById('auth-email').value.trim();
          const res = await fetch('/api/v1/auth/register', {
            method: 'POST',
            credentials: 'include',
            headers: headerMutasi(true),
            body: JSON.stringify({ username: identifier, email, password })
          });
          if (!res.ok) throw new Error(await ambilPesanError(res, 'Registrasi gagal'));
        }

        // Login akan mengisi cookie HttpOnly (access + refresh + CSRF).
        const loginRes = await fetch('/api/v1/auth/login', {
          method: 'POST',
          credentials: 'include',
          headers: headerMutasi(true),
          body: JSON.stringify({ identifier, password })
        });
        if (!loginRes.ok) throw new Error(await ambilPesanError(loginRes, 'Login gagal'));

        await checkAuthStatus();
        closeAuthModal();
        document.getElementById('auth-form').reset();
        showToast(modeSaatIni === 'register' ? 'Registrasi berhasil, Anda telah masuk.' : 'Login berhasil!');
      } catch (err) {
        errorMsg.textContent = err.message || 'Terjadi kesalahan, silakan coba lagi';
        errorMsg.classList.remove('hidden');
      } finally {
        submitBtn.disabled = false;
        submitBtn.textContent = labelAsli;
      }
    }

    async function handleLogout() {
      try {
        const res = await fetch('/api/v1/auth/logout', {
          method: 'POST',
          credentials: 'include',
          headers: headerMutasi()
        });
        if (!res.ok) throw new Error(await ambilPesanError(res, 'Gagal keluar'));
        pernahLogin = false;
        showLoggedOut();
        showToast('Berhasil keluar');
      } catch (err) {
        showToast(err.message || 'Gagal keluar', true);
      }
    }

    // --- Sesi kedaluwarsa: refresh sekali lalu ulangi request yang gagal ---
    const fetchAsli = window.fetch.bind(window);
    let refreshSesiPromise = null;

    function urlDariInput(input) {
      if (typeof input === 'string') return input;
      if (input && typeof input.url === 'string') return input.url;
      return '';
    }

    function endpointAuth(url) {
      return url.includes('/api/v1/auth/') || url.includes('/api/v1/users/me');
    }

    function refreshSesiSekali() {
      if (!refreshSesiPromise) {
        refreshSesiPromise = fetchAsli('/api/v1/auth/refresh', {
          method: 'POST',
          credentials: 'include',
          headers: headerMutasi()
        }).then(function (res) {
          return res.ok;
        }).catch(function () {
          return false;
        });
        // Deduplikasi singkat agar beberapa 401 paralel tidak memutar token berkali-kali.
        setTimeout(function () { refreshSesiPromise = null; }, 2000);
      }
      return refreshSesiPromise;
    }

    window.fetch = async function (input, init) {
      const url = urlDariInput(input);
      const response = await fetchAsli(input, init);
      if (response.status !== 401 || endpointAuth(url)) return response;

      const berhasil = await refreshSesiSekali();
      if (berhasil) {
        // Ulangi memakai fetch asli agar tidak memicu handler ini lagi.
        return fetchAsli(input, init);
      }
      showLoggedOut();
      if (pernahLogin) {
        showToast('Sesi berakhir, silakan masuk kembali', true);
        openAuthModal('login');
      }
      return response;
    };

    // --- Camera Consent Banner ---
    function tampilkanConsentBanner(tersembunyi = false) {
      const banner = document.getElementById('consent-banner');
      if (tersembunyi) {
        banner.classList.add('hidden');
      } else {
        banner.classList.remove('hidden');
      }
    }

    // Tampilkan banner saat boot sebelum kamera diaktifkan
    function cekDanTampilkanConsent() {
      const cameraStatus = pipeline ? pipeline.statusKamera : 'IDLE';
      // Jika pipeline belum aktif atau kamera belum diizinkan, tampilkan banner
      if (['IDLE', 'GAGAL', 'IZIN_DITOLAK', 'TIDAK_DIDUKUNG'].includes(cameraStatus)) {
        tampilkanConsentBanner(false);
      } else {
        tampilkanConsentBanner(true);
      }
    }

    // Sembunyikan banner ketika kamera berhasil diaktifkan
    function sembunyikanConsentBanner() {
      tampilkanConsentBanner(true);
    }
    
    // --- Camera Handling — Pipeline MediaPipe nyata ---
    async function toggleCamera() {
      if (isPipelineBusy) return;
      const status = pipeline ? pipeline.statusKamera : 'IDLE';
      const perluMulai = !pipeline || ['IDLE', 'GAGAL', 'IZIN_DITOLAK', 'TIDAK_DIDUKUNG'].includes(status);

      if (perluMulai) {
        isPipelineBusy = true;
        try {
          const modul = await muatPipeline();
          if (!pipeline) {
            pipeline = new modul.Pipeline(document.getElementById('webcam'), {
              padaHasil: terimaHasilDeteksi,
              padaStatus: terimaStatusKamera,
              padaKalibrasi: terimaKalibrasi,
              padaKualitasSinyal: terimaKualitasSinyal,
            });
          }
          // mulai(): muat WASM/model, minta izin kamera, lalu jalankan loop 30 fps.
          await pipeline.mulai();
          if (pipeline.statusKamera === 'AKTIF') {
            sembunyikanConsentBanner();
            showToast(`Kamera aktif · delegate ${pipeline.delegate}`);
          } else {
            showToast(STATUS_KAMERA_LABEL[pipeline.statusKamera] || 'Kamera gagal diaktifkan', true);
          }
        } catch (e) {
          showToast('Gagal menyiapkan vision pipeline: ' + (e?.message || e), true);
        } finally {
          isPipelineBusy = false;
        }
      } else {
        pipeline.berhenti();
        document.getElementById('face-tag').classList.add('hidden');
        document.getElementById('face-tag').classList.remove('flex');
        resetGauges();
        if (isSessionActive) await toggleSession();
        tampilkanConsentBanner(false); // pastikan banner hilang setelah dihentikan
      }
      sinkronkanKontrolKamera();
    }

    // === Konfigurasi & State Deteksi Kantuk ===
    // Ambang tidak diubah: WARN PERCLOS >=35% pada jendela 30 dtk + mata tertutup
    // >=1,5 dtk; ALARM PERCLOS >=50% atau tertutup >=2,5 dtk; cooldown 5 dtk.
    let levelKantuk = "NORMAL"; // NORMAL | WARN | ALARM
    let alarmTerkunci = false;
    let mulaiTertutupMs = null;
    let terakhirPeringatanMs = 0;

    const KANTUK_CFG = {
      ignoreDuringCalibrasiMs: 7000,
      minimalTertutupMs: 1500,
      minimalAlarmTertutupMs: 2500,
      cooldownPeringatanMs: 5000,
      percclosAmbang: 0.35,
      percclosAlarmAmbang: 0.50,
      windowFrameMs: 30000,
    };

    // Hitung PERCLOS dari sampel bertimestamp sehingga tidak bergantung pada
    // asumsi fps (tab latar belakang memperlambat timer browser).
    function hitungPERCLOS(sampel) {
      if (!sampel || sampel.length === 0) return 0;
      const tertutup = sampel.filter((s) => {
        const state = typeof s === "string" ? s : s.state;
        return state === "closed";
      }).length;
      return tertutup / sampel.length;
    }

    function updateLevelKantuk(newLevel) {
      const sekarang = Date.now();
      const dalamCooldown = (sekarang - terakhirPeringatanMs) < KANTUK_CFG.cooldownPeringatanMs;

      // Eskalasi WARN -> ALARM langsung, selama tidak dalam cooldown.
      if (newLevel === "ALARM" && !alarmTerkunci && !dalamCooldown) {
        levelKantuk = "ALARM";
        alarmTerkunci = true;
        terakhirPeringatanMs = sekarang;
        tampilkanAlarmKantuk();
        perbaruiTampilanKantuk();
        return;
      }
      if (newLevel === "WARN" && levelKantuk !== "ALARM") {
        levelKantuk = "WARN";
        perbaruiTampilanKantuk();
        return;
      }
      if (newLevel === "NORMAL" && !alarmTerkunci) {
        levelKantuk = "NORMAL";
        perbaruiTampilanKantuk();
      }
    }

    function akuiAlarmKantuk() {
      alarmTerkunci = false;
      levelKantuk = "NORMAL";
      terakhirPeringatanMs = Date.now();
      const overlay = document.getElementById('alarm-kantuk');
      if (overlay) {
        overlay.classList.add('hidden');
        overlay.classList.remove('flex', 'alarm-visible');
      }
      perbaruiTampilanKantuk();
    }

    function tampilkanAlarmKantuk() {
      const overlay = document.getElementById('alarm-kantuk');
      if (overlay) {
        overlay.classList.remove('hidden');
        overlay.classList.add('flex');
        void overlay.offsetWidth; // paksa reflow agar transisi opacity berjalan
        overlay.classList.add('alarm-visible');
        const tombol = overlay.querySelector('button');
        if (tombol) tombol.focus();
      }
      cobaMainSuaraAlert();
    }

    // Satu sumber kebenaran badge atensi: level kantuk mengalahkan status fokus.
    function perbaruiStatusAtensi(isFocused = null) {
      const label = document.getElementById('attention-badge');
      if (!label) return;
      const teksSkor = document.getElementById('attention-score-display')?.textContent || '0%';
      const fokus = isFocused === null ? parseInt(teksSkor, 10) >= 50 : isFocused;
      let teks;
      let kelas;
      if (levelKantuk === "ALARM") {
        teks = 'ALARM';
        kelas = 'status-badge status-alarm';
      } else if (levelKantuk === "WARN") {
        teks = 'WASPADA';
        kelas = 'status-badge status-warn';
      } else {
        teks = fokus ? 'FOKUS' : 'TERGANGGU';
        kelas = fokus ? 'status-badge status-safe' : 'status-badge status-warn';
      }
      label.textContent = teks;
      label.className = kelas;
    }

    function perbaruiTampilanKantuk() {
      const badge = document.getElementById('face-tag');
      const bar = document.getElementById('attention-bar');
      if (badge) {
        badge.classList.remove(
          'bg-rose-500/80', 'text-rose-400',
          'bg-amber-500/50', 'text-amber-400',
          'bg-emerald-400/50', 'text-emerald-400'
        );
        if (levelKantuk === "ALARM") badge.classList.add('bg-rose-500/80', 'text-rose-400');
        else if (levelKantuk === "WARN") badge.classList.add('bg-amber-500/50', 'text-amber-400');
        else badge.classList.add('bg-emerald-400/50', 'text-emerald-400');
      }
      if (bar) {
        bar.style.background = levelKantuk === "ALARM"
          ? 'linear-gradient(to right, #fb7185, #fda4af)'
          : levelKantuk === "WARN"
            ? 'linear-gradient(to right, #f59e0b, #fbbf24)'
            : 'linear-gradient(to right, #3b82f6, #60a5fa)';
      }
      perbaruiStatusAtensi();
    }

    function resetKantuk() {
      levelKantuk = "NORMAL";
      alarmTerkunci = false;
      mulaiTertutupMs = null;
      terakhirPeringatanMs = 0;
      registriEyeStateRecents = [];
      const overlay = document.getElementById('alarm-kantuk');
      if (overlay) {
        overlay.classList.add('hidden');
        overlay.classList.remove('flex', 'alarm-visible');
      }
      perbaruiTampilanKantuk();
    }

    // Audio alert sederhana; browser memerlukan gesture pengguna sebelum berbunyi.
    let audioContext = null;
    try {
      audioContext = new (window.AudioContext || window.webkitAudioContext)();
    } catch (e) {
      audioContext = null;
    }
    function cobaMainSuaraAlert() {
      if (!audioContext) return;
      try {
        if (audioContext.state === 'suspended') audioContext.resume();
        const oscillator = audioContext.createOscillator();
        const gainNode = audioContext.createGain();
        oscillator.connect(gainNode);
        gainNode.connect(audioContext.destination);
        oscillator.frequency.value = 880;
        gainNode.gain.value = 0.3;
        oscillator.start();
        setTimeout(() => { oscillator.stop(); }, 400);
      } catch (e) {
        // AudioContext mungkin masih suspended; abaikan.
      }
    }

    // Registri sampel { state, waktu } untuk PERCLOS berbasis waktu.
    let registriEyeStateRecents = [];

    function catatFrameEyeState(statusMata, waktuMs = Date.now()) {
      const tertutup = statusMata === "closed";
      if (tertutup && mulaiTertutupMs === null) mulaiTertutupMs = waktuMs;
      else if (!tertutup && mulaiTertutupMs !== null) mulaiTertutupMs = null;

      registriEyeStateRecents.push({ state: statusMata, waktu: waktuMs });
      const batas = waktuMs - KANTUK_CFG.windowFrameMs;
      registriEyeStateRecents = registriEyeStateRecents.filter((s) => s.waktu >= batas);

      const perc = hitungPERCLOS(registriEyeStateRecents);
      const durasiTertutupMs = mulaiTertutupMs === null ? 0 : waktuMs - mulaiTertutupMs;
      const alarm = perc >= KANTUK_CFG.percclosAlarmAmbang ||
        durasiTertutupMs >= KANTUK_CFG.minimalAlarmTertutupMs;
      const warn = perc >= KANTUK_CFG.percclosAmbang &&
        durasiTertutupMs >= KANTUK_CFG.minimalTertutupMs;
      updateLevelKantuk(alarm ? "ALARM" : warn ? "WARN" : "NORMAL");
    }

    // === End State Deteksi Kantuk ===
    /** Callback status dari Pipeline → indikator UI + notifikasi ke server. */
    function terimaStatusKamera(status, pesan) {
      const indicator = document.getElementById('cam-indicator');
      const btnText = document.getElementById('cam-btn-text');
      const placeholder = document.getElementById('cam-placeholder');
      const recovery = document.getElementById('camera-recovery');
      const recoveryPesan = document.getElementById('camera-recovery-pesan');
      const aktif = status === 'AKTIF' || status === 'TERHIDUP';
      const gagal = ['IZIN_DITOLAK', 'TIDAK_DIDUKUNG', 'GAGAL'].includes(status);
      isCameraActive = aktif;

      if (recovery) {
        if (gagal) {
          if (recoveryPesan) {
            recoveryPesan.textContent = STATUS_KAMERA_LABEL[status] || pesan || 'Kamera tidak tersedia';
          }
          recovery.classList.remove('hidden');
        } else {
          recovery.classList.add('hidden');
        }
      }

      if (aktif) {
        indicator.className = 'w-2.5 h-2.5 rounded-full bg-emerald-400';
        btnText.textContent = 'Matikan Kamera';
        placeholder.classList.add('hidden');
      } else {
        indicator.className = status === 'MENYIAPKAN'
          ? 'w-2.5 h-2.5 rounded-full bg-amber-400 animate-pulse'
          : 'w-2.5 h-2.5 rounded-full bg-slate-400';
        btnText.textContent = status === 'MENYIAPKAN' ? 'Menyiapkan…' : 'Nyalakan Kamera';
        if (status !== 'MENYIAPKAN') placeholder.classList.remove('hidden');
      }

      if (status === 'TERHIDUP') {
        document.getElementById('face-tag').classList.add('hidden');
        kirimStatusKamera('lost');
      } else if (status === 'AKTIF') {
        kirimStatusKamera('available');
      }
      if (['IZIN_DITOLAK', 'TIDAK_DIDUKUNG', 'GAGAL'].includes(status)) {
        showToast(pesan || STATUS_KAMERA_LABEL[status] || status, true);
      }
      sinkronkanKontrolKamera();
    }

    function sinkronkanKontrolKamera() {
      const sessionBtn = document.getElementById('btn-toggle-session');
      sessionBtn.disabled = isSessionActive ? false : !isCameraActive;
      const helper = document.getElementById('session-helper');
      if (helper) {
        helper.textContent = isSessionActive
          ? 'Sesi monitoring sedang berjalan.'
          : isCameraActive
            ? 'Kamera aktif. Sesi siap dimulai.'
            : 'Nyalakan kamera terlebih dahulu untuk memulai sesi.';
      }
    }

    // --- Session Lifecycle ---
    async function toggleSession() {
      const sessionBtn = document.getElementById('btn-toggle-session');
      const statusBadge = document.getElementById('session-status-badge');
      const titleInput = document.getElementById('session-title-input');

      if (!isSessionActive) {
        // Start Session
        try {
          const title = titleInput.value.trim() || 'Monitoring Sesi ' + new Date().toLocaleTimeString();
          const res = await fetch('/api/v1/sessions', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ title, description: 'Sesi monitoring via web' })
          });
          if (!res.ok) {
            const err = await res.json();
            throw new Error(err.detail || 'Gagal memulai sesi (silakan login)');
          }
          const session = await res.json();
          activeSessionId = session.id;
          isSessionActive = true;
          document.getElementById('frame-counter').textContent = '0';
          document.getElementById('calibration-status').textContent = 'Kalibrasi 0%';
          document.getElementById('calibration-bar').style.width = '0%';
          // Baseline EAR dan head pose dikalibrasi ulang tiap sesi.
          if (pipeline) pipeline.resetSesi();
          // Reset penghitung fokus agar skor atensi sesi baru dimulai dari nol.
          fokusFrameTerhitung = 0;
          totalFrameTerhitung = 0;
          bukaWsSesi(activeSessionId);
          sinkronkanKontrolKamera();

          sessionBtn.textContent = 'Hentikan Sesi';
          sessionBtn.className = 'px-5 py-2 rounded-xl text-sm font-semibold bg-rose-600 hover:bg-rose-500 text-white transition shadow-md shadow-rose-600/20';
          statusBadge.textContent = 'RECORDING';
          statusBadge.className = 'font-bold text-emerald-400';

          // Show recording dot when session is active
          const recordingDot = document.getElementById('recording-dot');
          recordingDot.classList.remove('hidden');
          recordingDot.classList.add('flex');

          sessionStartTime = Date.now();
          sessionTimerInterval = setInterval(updateSessionTimer, 1000);
          showToast(`Sesi #${activeSessionId} dimulai!`);
        } catch (e) {
          showToast(e.message, true);
        }
      } else {
        // Stop Session — tutup WS lebih dulu agar sequence server direset.
        tutupWsSesi();
        if (activeSessionId) {
          try {
            await fetch(`/api/v1/sessions/${activeSessionId}`, { method: 'DELETE' });
            showToast(`Sesi #${activeSessionId} berhasil dihentikan dan disimpan.`);
          } catch (e) {}
        }
        isSessionActive = false;
        activeSessionId = null;
        clearInterval(sessionTimerInterval);
        sessionTimerInterval = null;
        sessionStartTime = null;
        document.getElementById('session-timer').textContent = '00:00';
        sinkronkanKontrolKamera();
        sessionBtn.textContent = 'Mulai Sesi';
        sessionBtn.className = 'px-5 py-2 rounded-xl text-sm font-semibold bg-emerald-600 hover:bg-emerald-500 text-white transition shadow-md shadow-emerald-600/20';
        statusBadge.textContent = 'IDLE';
        statusBadge.className = 'font-bold text-slate-300';

          // Hide recording dot when session is stopped
          const recordingDot = document.getElementById('recording-dot');
          recordingDot.classList.add('hidden');
          recordingDot.classList.remove('flex');
      }
    }

    function updateSessionTimer() {
      if (!sessionStartTime) return;
      const elapsed = Math.floor((Date.now() - sessionStartTime) / 1000);
      const mins = String(Math.floor(elapsed / 60)).padStart(2, '0');
      const secs = String(elapsed % 60).padStart(2, '0');
      document.getElementById('session-timer').textContent = `${mins}:${secs}`;
    }

    // --- Real-time transport: WebSocket deteksi + fallback HTTP ---
    function wsUrl() {
      const protokol = location.protocol === 'https:' ? 'wss:' : 'ws:';
      return `${protokol}//${location.host}/ws/detection`;
    }

    function kirimWs(objek) {
      if (wsConnection && wsConnection.readyState === WebSocket.OPEN) {
        wsConnection.send(JSON.stringify(objek));
        return true;
      }
      return false;
    }

    function bukaWsSesi(sessionId) {
      tutupWsSesi();
      let ws;
      try {
        ws = new WebSocket(wsUrl());
      } catch (e) {
        return; // fallback HTTP tetap aktif
      }
      wsConnection = ws;
      ws.onopen = () => kirimWs({ type: 'init', session_id: sessionId });
      ws.onmessage = (event) => {
        let pesan;
        try { pesan = JSON.parse(event.data); } catch (e) { return; }
        if (pesan.type === 'ping') {
          kirimWs({ type: 'pong' });
        } else if (pesan.type === 'seq_gap') {
          showToast(`Frame ${pesan.expected}–${pesan.received - 1} hilang`, true);
        } else if (pesan.type === 'session_ended') {
          if (isSessionActive) toggleSession();
        } else if (pesan.type === 'error') {
          showToast(`${pesan.code || 'WS_ERROR'}: ${pesan.message || ''}`, true);
        }
        // init_ack, detection_ack, buffered_ack, camera_status: tidak perlu aksi UI.
      };
      ws.onerror = () => { /* fallback HTTP dipakai bila WS tidak tersedia */ };
      ws.onclose = () => { if (wsConnection === ws) wsConnection = null; };
    }

    function tutupWsSesi() {
      if (!wsConnection) return;
      const ws = wsConnection;
      wsConnection = null;
      ws.onclose = null;
      try {
        if (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING) {
          ws.close(1000, 'session stopped');
        }
      } catch (e) { /* sudah tertutup */ }
    }

    function kirimStatusKamera(status) {
      if (!isSessionActive) return;
      kirimWs({ type: 'camera_status', status });
    }

    // --- Hasil deteksi nyata dari Pipeline → UI + backend ---
    function terimaHasilDeteksi(hasil) {
      const exprIcon = EKSPRESI_ICON[hasil.ekspresi] || '😐';
      // Unifikasi skor atensi dengan laporan server (FR-020): frame fokus =
      // wajah terdeteksi + mata terbuka + kepala netral.
      const wajahAda = hasil.wajahTerdeteksi !== false;
      const isFocusedFrame = wajahAda && hasil.statusMata === 'open' &&
        Math.abs(hasil.orientasi.yaw) <= 15 &&
        hasil.orientasi.pitch >= -10 && hasil.orientasi.pitch <= 15;
      if (isSessionActive) {
        totalFrameTerhitung++;
        if (isFocusedFrame) fokusFrameTerhitung++;
      }
      updateLiveGauges({
        eyeState:hasil.statusMata,
        ear:hasil.ear,
        yaw:hasil.orientasi.yaw,
        pitch:hasil.orientasi.pitch,
        roll:hasil.orientasi.roll,
        expr:hasil.ekspresi,
        exprIcon,
        exprConfidence:hasil.confidenceEkspresi,
        threshold:hasil.ambangTutup,
        faceDetected:hasil.wajahTerdeteksi,
      });
      // Catat frame status mata untuk deteksi kantuk (PERCLOS) saat mode aktif.
      if (modePengemudiAktif) catatFrameEyeState(hasil.statusMata);
      document.getElementById('frame-counter').textContent = hasil.seq;

      if (hasil.baselineEar !== null &&
          document.getElementById('calibration-status').textContent !== 'Selesai') {
        document.getElementById('calibration-status').textContent =
          `Selesai · ${hasil.baselineEar.toFixed(3)}`;
        document.getElementById('calibration-bar').style.width = '100%';
      }

      if (!isSessionActive || !activeSessionId) return;

      const pesan = {
        type: 'detection',
        session_id: activeSessionId,
        frame_seq: hasil.seq,
        eye_state: hasil.statusMata,
        head_pose: {
          yaw: bulat1(hasil.orientasi.yaw),
          pitch: bulat1(hasil.orientasi.pitch),
          roll: bulat1(hasil.orientasi.roll),
        },
        expression: hasil.ekspresi,
        expression_confidence: hasil.confidenceEkspresi,
        eye_aspect_ratio: hasil.ear,
        face_detected: hasil.wajahTerdeteksi,
      };

      if (kirimWs(pesan)) return;

      // Fallback HTTP dibatasi 1 frame/detik agar tidak membanjiri endpoint
      // saat WebSocket belum OPEN. WS adalah jalur utama (30 fps).
      const sekarang = Date.now();
      if (sekarang - terakhirPostFallbackMs < 1000) return;
      terakhirPostFallbackMs = sekarang;
      const { type, ...body } = pesan;
      fetch('/api/v1/detection-results', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      }).catch(() => {});
    }

    function terimaKalibrasi(progres) {
      const pct = Math.round(progres * 100);
      document.getElementById('calibration-status').textContent = `Kalibrasi ${pct}%`;
      document.getElementById('calibration-bar').style.width = `${pct}%`;
    }

    function terimaKualitasSinyal(kualitas) {
      const el = document.getElementById('lighting-status');
      if (!el || !kualitas) return;
      const labelMap = {
        BAIK: 'Baik',
        REDUP: 'Redup',
        TERLALU_GELAP: 'Terlalu gelap',
        TERLALU_TERANG: 'Terlalu terang',
      };
      const colorMap = {
        BAIK: 'font-mono text-emerald-400',
        REDUP: 'font-mono text-amber-400',
        TERLALU_GELAP: 'font-mono text-rose-400',
        TERLALU_TERANG: 'font-mono text-amber-400',
      };
      el.textContent = `${labelMap[kualitas.level] || kualitas.level} · ${kualitas.luminansi}`;
      el.className = colorMap[kualitas.level] || 'font-mono text-slate-400';
      el.title = kualitas.pesan || '';
    }

    function bulat1(n) { return Math.round(n * 10) / 10; }

    function resetGauges() {
      resetKantuk();
      updateLiveGauges({
        eyeState: 'open', ear: 0, yaw: 0, pitch: 0, roll: 0,
        expr: 'neutral', exprIcon: '😐', threshold: 0.20, faceDetected: true,
      });
      document.getElementById('frame-counter').textContent = '0';
      document.getElementById('calibration-status').textContent = 'Menunggu kamera';
      document.getElementById('calibration-bar').style.width = '0%';
      const lightingEl = document.getElementById('lighting-status');
      if (lightingEl) {
        lightingEl.textContent = '—';
        lightingEl.className = 'font-mono text-slate-400';
        lightingEl.title = '';
      }
    }

    function updateLiveGauges({ eyeState, ear, yaw, pitch, roll, expr, exprIcon, exprConfidence = 0, threshold, faceDetected }) {
      const wajahAda = faceDetected !== false;
      const eyeBadge = document.getElementById('eye-state-badge');
      eyeBadge.textContent = wajahAda ? (STATUS_MATA_LABEL[eyeState] || eyeState.toUpperCase()) : 'NO FACE';
      eyeBadge.className = (wajahAda && eyeState === 'open')
        ? 'text-xs font-bold px-2.5 py-1 rounded-full bg-emerald-500/20 text-emerald-400 border border-emerald-500/30'
        : 'text-xs font-bold px-2.5 py-1 rounded-full bg-rose-500/20 text-rose-400 border border-rose-500/30';

      document.getElementById('ear-value').textContent = ear.toFixed(3);
      document.getElementById('ear-bar').style.width =
        `${Math.min(100, Math.max(0, (ear / 0.4) * 100))}%`;
      if (typeof threshold === 'number') {
        document.getElementById('ear-threshold-display').textContent = threshold.toFixed(3);
      }

      const faceTag = document.getElementById('face-tag');
      if (wajahAda) {
        faceTag.classList.remove('hidden');
        faceTag.classList.add('flex');
      } else {
        faceTag.classList.add('hidden');
        faceTag.classList.remove('flex');
      }

      // Head pose
      document.getElementById('yaw-val').textContent = yaw.toFixed(1) + '°';
      document.getElementById('pitch-val').textContent = pitch.toFixed(1) + '°';
      document.getElementById('roll-val').textContent = roll.toFixed(1) + '°';

      const dirBadge = document.getElementById('head-dir-badge');
      if (Math.abs(yaw) > 15) {
        dirBadge.textContent = yaw > 0 ? 'MENOLEH KANAN' : 'MENOLEH KIRI';
        dirBadge.className = 'text-xs font-bold px-2.5 py-1 rounded-full bg-amber-500/20 text-amber-400 border border-amber-500/30';
      } else {
        dirBadge.textContent = 'TENGAH';
        dirBadge.className = 'text-xs font-bold px-2.5 py-1 rounded-full bg-blue-500/20 text-blue-300 border border-blue-500/30';
      }

      // Expression
      const exprLabel = EKSPRESI_LABEL[expr] || expr;
      document.getElementById('expr-val').textContent = exprLabel;
      document.getElementById('expr-icon').textContent = exprIcon;
      // Hapus badge lama jika ada (akan dibuat ulang saat perlu)
      const existingBadge = document.getElementById('expr-confidence-badge');
      if (existingBadge) existingBadge.remove();

      // Tampilkan confidence ekspresi (0-1) sebagai badge di samping ikon
      const confidenceBadge = document.createElement('span');
      confidenceBadge.id = 'expr-confidence-badge';
      confidenceBadge.className = 'text-xs text-slate-400 ml-1';
      confidenceBadge.textContent = Math.round(exprConfidence * 100) + '%';
      document.getElementById('expr-icon').parentNode.insertBefore(confidenceBadge, document.getElementById('expr-icon').nextSibling);

      // Attention: fokus jika wajah terlihat, mata terbuka, dan kepala dalam rentang.
      const isFocused = wajahAda && eyeState === 'open' && Math.abs(yaw) <= 15 &&
        pitch >= -10 && pitch <= 15;
      // Unifikasi dengan laporan server: selama sesi aktif pakai rasio frame fokus;
      // di luar sesi pakai indikator instan (100/0) agar tidak menyesatkan.
      let currentScore;
      if (isSessionActive && totalFrameTerhitung > 0) {
        currentScore = Math.round((fokusFrameTerhitung / totalFrameTerhitung) * 100);
      } else {
        currentScore = isFocused ? 100 : 0;
      }
      const attDisplay = document.getElementById('attention-score-display');
      const attBar = document.getElementById('attention-bar');
      attDisplay.textContent = currentScore + '%';
      attBar.style.width = currentScore + '%';
      perbaruiStatusAtensi(isFocused);
    }

    // --- Dashboard Analytics ---
    // Satu sesi bisa difokuskan dari tombol "Laporan" di tab Riwayat. Nilainya
    // hanya dipakai sekali oleh pemuatan dashboard berikutnya.
    let filterSesiSekali = null;
    async function loadDashboardMetrics(useFilter) {
      const sesiId = filterSesiSekali;
      filterSesiSekali = null;
      let startDate, endDate;
      if (useFilter) {
        startDate = document.getElementById('report-start-date')?.value || '';
        endDate = document.getElementById('report-end-date')?.value || '';
        if (startDate && endDate && startDate > endDate) {
          showToast('Tanggal mulai tidak boleh setelah tanggal akhir.', true);
          return;
        }
      }
      const chip = document.getElementById('filter-chip');
      if (chip) {
        if (startDate || endDate || sesiId) {
          chip.textContent = sesiId
            ? `Sesi #${sesiId}`
            : `Filter: ${startDate || '…'} s/d ${endDate || '…'}`;
          chip.classList.remove('hidden');
        } else {
          chip.classList.add('hidden');
        }
      }
      const note = document.getElementById('export-scope-note');
      if (note) note.classList.toggle('text-amber-300', Boolean(startDate || endDate));

      const params = new URLSearchParams();
      if (sesiId) params.set('session_id', sesiId);
      if (startDate) params.set('start_date', startDate);
      if (endDate) params.set('end_date', endDate);
      const query = params.toString() ? '?' + params : '';

      // Atribut stabil lebih aman daripada kelas Tailwind yang memuat "/".
      const metricCards = document.querySelectorAll('[data-metric-card]');
      const exprWrapper = document.getElementById('dash-expr-breakdown');
      metricCards.forEach((el) => el.classList.add('skeleton'));
      if (exprWrapper) exprWrapper.classList.add('skeleton');

      const templateKosong = `
        <div class="empty-state text-center py-8 text-slate-400">
          <svg class="w-12 h-12 mx-auto text-slate-500 mb-3" fill="none" stroke="currentColor" viewBox="0 0 24 24" aria-hidden="true">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5" d="M12 8v4l3 3"></path>
          </svg>
          <p class="text-base font-medium">Belum ada data ekspresi</p>
          <p class="text-xs text-slate-500">Ekspresi akan muncul setelah deteksi wajah selesai.</p>
        </div>
      `;

      try {
        const res = await fetch(`/api/v1/report/summary${query}`);
        if (!res.ok) throw new Error('Gagal memuat ringkasan');
        const data = await res.json();

        document.getElementById('dash-total-sessions').textContent = data.total_sessions || 0;
        document.getElementById('dash-total-frames').textContent = data.total_frames || 0;
        document.getElementById('dash-avg-attention').textContent = (data.attention_score || 0) + '%';
        document.getElementById('dash-avg-ear').textContent = (data.average_ear || 0).toFixed(3);

        const ep = data.eye_percentages || {};
        document.getElementById('eye-open-pct').textContent = (ep.open || 0) + '%';
        document.getElementById('eye-open-bar').style.width = (ep.open || 0) + '%';
        document.getElementById('eye-closed-pct').textContent = (ep.closed || 0) + '%';
        document.getElementById('eye-closed-bar').style.width = (ep.closed || 0) + '%';
        document.getElementById('eye-squint-pct').textContent = (ep.squint || 0) + '%';
        document.getElementById('eye-squint-bar').style.width = (ep.squint || 0) + '%';

        const mapExpresiKeLabel = (kunci) => EKSPRESI_LABEL[kunci] || kunci;
        const entriEkspresi = Object.entries(data.expression_percentages || {});

        if (entriEkspresi.length === 0) {
          if (exprWrapper) exprWrapper.innerHTML = templateKosong;
        } else {
          exprWrapper.innerHTML = entriEkspresi.map(([k, pct]) => {
            const persen = Math.min(100, Math.max(0, Number(pct) || 0));
            return `
              <div>
                <div class="flex justify-between text-xs text-slate-300 mb-1">
                  <span>${escapeHtml(mapExpresiKeLabel(k))}</span>
                  <span class="font-bold">${persen}%</span>
                </div>
                <div class="w-full bg-slate-900 rounded-full h-2 overflow-hidden">
                  <div class="bg-blue-500 h-2 rounded-full" style="width: ${persen}%"></div>
                </div>
              </div>
            `;
          }).join('');
        }
      } catch (e) {
        showToast((e instanceof Error) ? e.message : 'Gagal memuat ringkasan', true);
      } finally {
        metricCards.forEach((el) => el.classList.remove('skeleton'));
        if (exprWrapper) exprWrapper.classList.remove('skeleton');
      }
    }

    async function exportReportJSON() {
      try {
        const res = await fetch('/api/v1/report/export');
        if (!res.ok) throw new Error('Gagal mengekspor laporan');
        const data = await res.json();
        const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `HumanVisionMonitor_Report_${Date.now()}.json`;
        a.click();
        showToast('Laporan berhasil diekspor');
      } catch (e) {
        showToast(e.message, true);
      }
    }

    async function exportReportPDF() {
      try {
        const res = await fetch('/api/v1/report/export?format=pdf');
        if (!res.ok) throw new Error('Gagal mengekspor PDF');
        const blob = await res.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `HumanVisionMonitor_Report_${Date.now()}.pdf`;
        a.click();
        showToast('Laporan PDF berhasil diekspor');
      } catch (e) {
        showToast(e.message, true);
      }
    }

    // --- History Sesi ---
    async function loadSessionsHistory() {
      const tbody = document.getElementById('sessions-table-body');
      try {
        const res = await fetch('/api/v1/sessions');
        if (!res.ok) {
          tbody.innerHTML = '<tr><td colspan="6" class="px-6 py-8 text-center text-rose-400">Silakan login untuk melihat riwayat sesi.</td></tr>';
          return;
        }
        const data = await res.json();
        if (!data.sessions || data.sessions.length === 0) {
          tbody.innerHTML = '<tr><td colspan="6" class="px-6 py-8 text-center text-slate-500">Belum ada riwayat sesi monitoring.</td></tr>';
          return;
        }

        tbody.innerHTML = data.sessions.map(s => `
          <tr class="hover:bg-slate-750 transition">
            <td class="px-6 py-4 font-mono text-cyan-400 font-bold">#${s.id}</td>
            <td class="px-6 py-4 font-medium text-white">${escapeHtml(s.title || 'Tanpa Judul')}</td>
            <td class="px-6 py-4 text-xs text-slate-400">${s.start_time ? new Date(s.start_time).toLocaleString('id-ID') : '-'}</td>
            <td class="px-6 py-4 text-xs text-slate-400">${s.end_time ? new Date(s.end_time).toLocaleString('id-ID') : 'Sedang Berjalan'}</td>
            <td class="px-6 py-4">
              <span class="text-xs px-2.5 py-1 rounded-full font-semibold ${s.end_time ? 'bg-slate-700 text-slate-300' : 'bg-emerald-500/20 text-emerald-400'}">
                ${s.end_time ? 'Selesai' : 'Aktif'}
              </span>
            </td>
            <td class="px-6 py-4 text-right space-x-2">
              <button onclick="viewSessionSummary(${s.id})" class="text-xs text-blue-400 hover:text-blue-300 font-medium">Laporan</button>
              <button onclick="deleteSessionItem(${s.id})" class="text-xs text-rose-400 hover:text-rose-300 font-medium">Hapus</button>
            </td>
          </tr>
        `).join('');
      } catch (e) {
        tbody.innerHTML = '<tr><td colspan="6" class="px-6 py-8 text-center text-rose-400">Gagal memuat riwayat sesi.</td></tr>';
      }
    }

    async function deleteSessionItem(id) {
      if (!confirm(`Hapus sesi #${id}?`)) return;
      await fetch(`/api/v1/sessions/${id}`, { method: 'DELETE' });
      showToast(`Sesi #${id} dihapus`);
      loadSessionsHistory();
    }

    async function viewSessionSummary(id) {
      filterSesiSekali = id;
      switchTab('dashboard');
      showToast(`Menampilkan analitik sesi #${id}`);
    }

    // --- Settings ---
    async function loadSettings() {
      try {
        const res = await fetch('/api/v1/settings');
        if (!res.ok) return;
        const data = await res.json();
        const s = data.settings || {};
        document.getElementById('set-ear-threshold').value = s.ear_threshold || '0.20';
        document.getElementById('set-yaw-threshold').value = s.yaw_threshold || '15.0';
        document.getElementById('set-timeout-minutes').value = s.session_timeout_minutes || '30';

        // Pengaturan deteksi kantuk (Mode Pengemudi)
        const perclos = parseFloat(s.perclos_threshold);
        const minimal = parseInt(s.minimal_tertutup_ms, 10);
        const cooldown = parseInt(s.cooldown_peringatan_ms, 10);
        if (!Number.isNaN(perclos)) {
          document.getElementById('set-perclos-threshold').value = perclos;
          KANTUK_CFG.percclosAmbang = perclos;
        }
        if (!Number.isNaN(minimal)) {
          document.getElementById('set-minimal-tertutup-ms').value = minimal;
          KANTUK_CFG.minimalTertutupMs = minimal;
        }
        if (!Number.isNaN(cooldown)) {
          document.getElementById('set-cooldown-peringatan-ms').value = cooldown;
          KANTUK_CFG.cooldownPeringatanMs = cooldown;
        }
      } catch (e) {}
    }

    async function saveSettingsForm() {
      try {
        const ear = document.getElementById('set-ear-threshold').value;
        const yaw = document.getElementById('set-yaw-threshold').value;
        const timeout = document.getElementById('set-timeout-minutes').value;
        const perclos = document.getElementById('set-perclos-threshold').value;
        const minimal = document.getElementById('set-minimal-tertutup-ms').value;
        const cooldown = document.getElementById('set-cooldown-peringatan-ms').value;

        const res = await fetch('/api/v1/settings', {
          method: 'PUT',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            ear_threshold: ear,
            yaw_threshold: yaw,
            session_timeout_minutes: timeout,
            perclos_threshold: perclos,
            minimal_tertutup_ms: minimal,
            cooldown_peringatan_ms: cooldown
          })
        });
        if (!res.ok) throw new Error('Gagal menyimpan pengaturan');

        // Terapkan langsung ke state machine kantuk tanpa menunggu reload
        const perclosNum = parseFloat(perclos);
        const minimalNum = parseInt(minimal, 10);
        const cooldownNum = parseInt(cooldown, 10);
        if (!Number.isNaN(perclosNum)) KANTUK_CFG.percclosAmbang = perclosNum;
        if (!Number.isNaN(minimalNum)) KANTUK_CFG.minimalTertutupMs = minimalNum;
        if (!Number.isNaN(cooldownNum)) KANTUK_CFG.cooldownPeringatanMs = cooldownNum;

        showToast('Pengaturan berhasil diperbarui!');
      } catch (e) {
        showToast(e.message, true);
      }
    }

    // Lepaskan kamera, model, dan WS saat halaman ditutup.
    window.addEventListener('beforeunload', () => {
      tutupWsSesi();
      if (pipeline) pipeline.tutup();
    });

    // === Mode Pengemudi (Fase 1) ===
    let modePengemudiAktif = false;

    function toggleModePengemudi() {
      modePengemudiAktif = !modePengemudiAktif;
      const btn = document.getElementById('btn-mode-pengemudi');
      const badge = document.getElementById('mode-pengemudi-badge');
      const label = document.getElementById('mode-pengemudi-label');

      if (modePengemudiAktif) {
        btn.style.backgroundColor = '#e11d48';
        btn.style.color = '#ffffff';
        btn.classList.add('mode-driver-active');
        label.textContent = 'Pengemudi';
        badge.classList.remove('hidden');
        badge.textContent = 'AKTIF';
        document.body.classList.add('mode-pengemudi');
        resetKantuk();
        showToast('Mode Pengemudi aktif — sistem akan mendeteksi ketertutupan mata');
      } else {
        btn.style.backgroundColor = '';
        btn.style.color = '';
        btn.classList.remove('mode-driver-active');
        label.textContent = 'Mode';
        badge.classList.add('hidden');
        document.body.classList.remove('mode-pengemudi');
        resetKantuk();
        showToast('Mode Pengemudi nonaktif');
      }
    }

    // Initial boot check
    checkAuthStatus();
    cekDanTampilkanConsent();
