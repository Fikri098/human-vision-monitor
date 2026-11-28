/* Manajemen pengguna untuk halaman /admin.
   Memakai cookie HttpOnly yang sama dengan dashboard; tidak menyimpan token di JS. */
(function () {
  "use strict";

  var API = "/api/v1/admin/users";

  function el(id) {
    return document.getElementById(id);
  }

  function csrfToken() {
    var match = document.cookie.match(/(?:^|;\s*)hvm_csrf_token=([^;]*)/);
    return match ? decodeURIComponent(match[1]) : "";
  }

  function headerMutasi(denganJson) {
    var headers = {};
    if (denganJson) headers["Content-Type"] = "application/json";
    var csrf = csrfToken();
    if (csrf) headers["x-csrf-token"] = csrf;
    return headers;
  }

  async function minta(url, opsi) {
    opsi = opsi || {};
    var res = await fetch(url, {
      method: opsi.method || "GET",
      credentials: "include",
      headers: headerMutasi(Boolean(opsi.body)),
      body: opsi.body
    });
    if (!res.ok) {
      var pesan = "Permintaan gagal (" + res.status + ")";
      try {
        var badan = await res.json();
        if (badan.message) pesan = badan.message;
        else if (typeof badan.detail === "string") pesan = badan.detail;
      } catch (e) { /* respons bukan JSON */ }
      throw new Error(pesan);
    }
    return res.status === 204 ? null : res.json();
  }

  function tampilError(err) {
    el("admin-error").textContent = err && err.message ? err.message : "Terjadi kesalahan";
  }

  function bersihkanError() {
    el("admin-error").textContent = "";
  }

  function tambahSel(induk, tag, kelas, teks) {
    var node = document.createElement(tag);
    if (kelas) node.className = kelas;
    node.textContent = teks;
    induk.appendChild(node);
    return node;
  }

  function tombol(teks, kelas, aksi) {
    var b = document.createElement("button");
    b.type = "button";
    b.className = "small " + kelas;
    b.textContent = teks;
    b.addEventListener("click", aksi);
    return b;
  }

  function render(users) {
    var tbody = el("daftar-pengguna");
    tbody.textContent = "";

    if (!users.length) {
      var baris = document.createElement("tr");
      var sel = document.createElement("td");
      sel.colSpan = 5;
      sel.textContent = "Belum ada pengguna.";
      baris.appendChild(sel);
      tbody.appendChild(baris);
      return;
    }

    users.forEach(function (user) {
      var tr = document.createElement("tr");
      tambahSel(tr, "td", "", user.username);
      tambahSel(tr, "td", "", user.email);

      tambahSel(
        tr, "td", "badge " + (user.is_active ? "ok" : "off"),
        user.is_active ? "Aktif" : "Nonaktif"
      );
      tambahSel(
        tr, "td", "badge " + (user.is_admin ? "admin" : ""),
        user.is_admin ? "Admin" : "Pengguna"
      );

      var aksi = document.createElement("td");
      aksi.className = "actions";
      aksi.appendChild(tombol(
        user.is_active ? "Nonaktifkan" : "Aktifkan",
        "secondary",
        function () {
          bersihkanError();
          ubah(user.id, { is_active: !user.is_active });
        }
      ));
      aksi.appendChild(tombol(
        user.is_admin ? "Cabut admin" : "Jadikan admin",
        "secondary",
        function () {
          bersihkanError();
          ubah(user.id, { is_admin: !user.is_admin });
        }
      ));
      aksi.appendChild(tombol("Hapus", "danger", function () {
        bersihkanError();
        if (!window.confirm("Hapus pengguna " + user.username + "?")) return;
        minta(API + "/" + user.id, { method: "DELETE" })
          .then(muatPengguna)
          .catch(tampilError);
      }));
      tr.appendChild(aksi);
      tbody.appendChild(tr);
    });
  }

  async function ubah(id, payload) {
    try {
      await minta(API + "/" + id, {
        method: "PUT",
        body: JSON.stringify(payload)
      });
      await muatPengguna();
    } catch (err) {
      tampilError(err);
    }
  }

  async function muatPengguna() {
    var users = await minta(API);
    render(users);
  }

  function gate(teks, denganTautan) {
    var elemen = el("admin-gate");
    elemen.textContent = teks;
    if (denganTautan) {
      var tautan = document.createElement("a");
      tautan.href = "/";
      tautan.textContent = " Kembali ke dashboard";
      elemen.appendChild(tautan);
    }
    elemen.hidden = false;
    el("admin-panel").hidden = true;
    el("btn-keluar").hidden = true;
  }

  async function muatSesi() {
    try {
      var status = await minta("/api/v1/auth/status");
      if (!status.authenticated) {
        gate("Anda harus masuk terlebih dahulu untuk mengakses halaman admin.", true);
        return;
      }
      if (!status.is_admin) {
        gate("Akun " + (status.username || "Anda") + " tidak memiliki hak admin.", true);
        return;
      }
      el("admin-gate").hidden = true;
      el("admin-panel").hidden = false;
      el("btn-keluar").hidden = false;
      await muatPengguna();
    } catch (err) {
      gate("Gagal memeriksa sesi: " + (err.message || "tidak diketahui"), true);
    }
  }

  el("form-tambah").addEventListener("submit", function (e) {
    e.preventDefault();
    bersihkanError();
    var payload = {
      username: el("inp-username").value.trim(),
      email: el("inp-email").value.trim(),
      password: el("inp-password").value,
      is_admin: el("inp-admin").checked
    };
    minta(API, {
      method: "POST",
      body: JSON.stringify(payload)
    })
      .then(function () {
        el("form-tambah").reset();
        return muatPengguna();
      })
      .catch(tampilError);
  });

  el("btn-keluar").addEventListener("click", function () {
    minta("/api/v1/auth/logout", { method: "POST" })
      .catch(function () { /* tetap kembali ke dashboard */ })
      .then(function () {
        window.location.href = "/";
      });
  });

  document.addEventListener("DOMContentLoaded", muatSesi);
})();
