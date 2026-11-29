/* Formulir surat persuratan: filter kategori, pilihan hal, jalur persetujuan,
   PLH, tabel item, dan tombol aksi. Formulir tetap bisa dikirim tanpa skrip. */
(function () {
  "use strict";

  var form = document.getElementById("ps-form");
  if (!form) return;

  function data(name) {
    try { return JSON.parse(form.getAttribute("data-" + name) || "null"); } catch (e) { return null; }
  }
  var types = data("types") || {};
  var routes = data("routes") || {};
  var approvers = data("approvers") || [];
  var byId = {};
  approvers.forEach(function (a) { byId[String(a.id)] = a.label; });

  function field(name) { return form.querySelector("[name='" + name + "']"); }

  /* Tombol aksi: Draft / Preview / Kirim */
  var aksi = document.getElementById("ps-aksi");
  form.querySelectorAll("[data-aksi]").forEach(function (button) {
    button.addEventListener("click", function () { aksi.value = button.getAttribute("data-aksi"); });
  });
  document.querySelectorAll("[data-confirm]").forEach(function (button) {
    button.addEventListener("click", function (event) {
      if (!window.confirm(button.getAttribute("data-confirm"))) event.preventDefault();
    });
  });

  /* Kategori → jenis; ganti jenis memuat ulang isian khususnya. */
  var category = field("category");
  var letterType = field("letter_type");
  var initialType = letterType ? letterType.value : "";
  function filterTypes() {
    if (!category || !letterType) return;
    Array.prototype.forEach.call(letterType.options, function (option) {
      if (!option.value) return;
      var info = types[option.value];
      var show = !category.value || (info && String(info.category) === category.value);
      option.hidden = !show;
      option.disabled = !show;
    });
    var current = types[letterType.value];
    if (category.value && current && String(current.category) !== category.value) letterType.value = "";
  }
  if (category) category.addEventListener("change", filterTypes);
  filterTypes();
  if (letterType) {
    letterType.addEventListener("change", function () {
      fillSubjects();
      if (letterType.value && letterType.value !== initialType) {
        aksi.value = "simpan";
        form.submit();
      }
    });
  }

  /* Judul/Hal dari daftar per jenis, atau Lainnya (isi manual). */
  var subjectPick = document.getElementById("ps-subject-pick");
  var subject = field("subject");
  function fillSubjects() {
    if (!subjectPick) return;
    var list = (types[letterType && letterType.value] || {}).subjects || [];
    subjectPick.innerHTML = "";
    var first = new Option("Pilih Judul/Hal/Tentang", "");
    subjectPick.add(first);
    list.forEach(function (item) { subjectPick.add(new Option(item, item)); });
    subjectPick.add(new Option("Lainnya (isi manual)", "__lainnya__"));
    if (subject && list.indexOf(subject.value) >= 0) subjectPick.value = subject.value;
    else if (subject && subject.value) subjectPick.value = "__lainnya__";
  }
  if (subjectPick) {
    subjectPick.addEventListener("change", function () {
      if (subjectPick.value === "__lainnya__") { subject.focus(); return; }
      if (subjectPick.value) subject.value = subjectPick.value;
    });
    fillSubjects();
  }

  /* PLH */
  var plhBox = document.getElementById("ps-plh-for");
  function togglePlh() {
    var checked = form.querySelector("[name='is_plh']:checked");
    if (plhBox) plhBox.hidden = !(checked && checked.value === "True");
  }
  form.querySelectorAll("[name='is_plh']").forEach(function (r) { r.addEventListener("change", togglePlh); });
  togglePlh();

  /* Jalur persetujuan berurutan */
  var hidden = form.querySelector("[data-reviewers]");
  var list = document.getElementById("approverList");
  var pick = document.getElementById("ps-approver-pick");
  var signer1 = field("signer1");
  var signer2 = field("signer2");
  var chain = (hidden && hidden.value ? hidden.value.split(",") : []).filter(Boolean);
  approvers.forEach(function (a) { if (pick) pick.add(new Option(a.label, a.id)); });

  function say(message) { window.alert(message); }
  function render() {
    hidden.value = chain.join(",");
    list.innerHTML = "";
    chain.forEach(function (id, index) {
      var li = document.createElement("li");
      var name = document.createElement("span");
      name.textContent = "Pemeriksa " + (index + 1) + ": " + (byId[id] || ("#" + id));
      li.appendChild(name);
      [["↑", -1, "Naikkan"], ["↓", 1, "Turunkan"]].forEach(function (spec) {
        var b = document.createElement("button");
        b.type = "button"; b.className = "button dk-small"; b.textContent = spec[0];
        b.setAttribute("aria-label", spec[2]);
        b.disabled = (spec[1] < 0 && index === 0) || (spec[1] > 0 && index === chain.length - 1);
        b.addEventListener("click", function () {
          var other = index + spec[1];
          var tmp = chain[other]; chain[other] = chain[index]; chain[index] = tmp;
          render();
        });
        li.appendChild(b);
      });
      var del = document.createElement("button");
      del.type = "button"; del.className = "button dk-small"; del.textContent = "✕";
      del.setAttribute("aria-label", "Hapus dari jalur");
      del.addEventListener("click", function () { chain.splice(index, 1); render(); });
      li.appendChild(del);
      list.appendChild(li);
    });
    var signers = [signer1, signer2].filter(function (s) { return s && s.value; });
    signers.forEach(function (s, index) {
      var li = document.createElement("li");
      li.className = "ps-signer";
      li.textContent = (index ? "Penanda tangan 2: " : "Penanda tangan: ") + (byId[s.value] || s.options[s.selectedIndex].text);
      list.appendChild(li);
    });
  }
  if (hidden && list) {
    document.getElementById("ps-approver-add").addEventListener("click", function () {
      var id = pick.value;
      if (!id) { say("Pilih penyetuju terlebih dahulu."); return; }
      if (chain.indexOf(id) >= 0) { say("Penyetuju sudah ada di jalur."); return; }
      if ((signer1 && signer1.value === id) || (signer2 && signer2.value === id)) {
        say("Penanda tangan otomatis menjadi tahap akhir, tidak perlu ditambahkan.");
        return;
      }
      chain.push(id); pick.value = ""; render();
    });
    [signer1, signer2].forEach(function (s) { if (s) s.addEventListener("change", render); });
    var route = field("route");
    if (route) {
      route.addEventListener("change", function () {
        var info = routes[route.value];
        if (!info) return;
        chain = info.reviewers.map(String);
        if (signer1) signer1.value = info.signer1 || "";
        if (signer2) signer2.value = info.signer2 || "";
        render();
      });
    }
    render();
  }

  /* Tabel item: tambah/hapus baris dan hitung total. */
  function number(text) {
    text = String(text || "").replace(/\s/g, "");
    if (text.indexOf(",") >= 0) text = text.replace(/\./g, "").replace(",", ".");
    else if ((text.match(/\./g) || []).length > 1) text = text.replace(/\./g, "");
    var value = parseFloat(text);
    return isFinite(value) ? value : 0;
  }
  function rupiah(value) { return "Rp" + Math.round(value).toLocaleString("id-ID"); }
  function recalc(table) {
    var total = 0;
    table.querySelectorAll("tbody tr").forEach(function (row) {
      var inputs = row.querySelectorAll("input");
      var qty = inputs[1].value === "" ? (inputs[0].value ? 1 : 0) : number(inputs[1].value);
      var sub = qty * number(inputs[3].value);
      total += sub;
      row.querySelector(".ps-subtotal").textContent = sub ? rupiah(sub) : "";
    });
    table.querySelector(".ps-total").textContent = rupiah(total);
  }
  document.querySelectorAll("table.ps-items").forEach(function (table) {
    table.addEventListener("input", function () { recalc(table); });
    table.addEventListener("click", function (event) {
      var button = event.target.closest(".ps-del-row");
      if (!button) return;
      var rows = table.querySelectorAll("tbody tr");
      var row = button.closest("tr");
      if (rows.length > 1) row.remove();
      else row.querySelectorAll("input").forEach(function (i) { i.value = ""; });
      recalc(table);
    });
    recalc(table);
  });
  document.querySelectorAll(".ps-add-row").forEach(function (button) {
    button.addEventListener("click", function () {
      var table = document.querySelector("table.ps-items[data-items='" + button.getAttribute("data-target") + "']");
      var rows = table.querySelectorAll("tbody tr");
      var copy = rows[rows.length - 1].cloneNode(true);
      copy.querySelectorAll("input").forEach(function (i) { i.value = ""; i.removeAttribute("id"); });
      copy.querySelector(".ps-subtotal").textContent = "";
      table.querySelector("tbody").appendChild(copy);
      copy.querySelector("input").focus();
    });
  });
})();
