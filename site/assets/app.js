/* Anchorline Autopilot — progressive interactivity. The page is complete without this file;
   it only adds hover feedback. No data lives here. */
(function () {
  "use strict";

  /* NAV chart: hover readout on each snapshot point. */
  document.querySelectorAll(".chartwrap").forEach(function (wrap) {
    var svg = wrap.querySelector("svg.navchart");
    if (!svg) return;
    var tip = document.createElement("div");
    tip.className = "charttip";
    wrap.appendChild(tip);
    function show(pt) {
      var d = pt.dataset;
      tip.innerHTML =
        '<strong>' + d.date + "</strong><br>Portfolio " + d.nav +
        '  <span style="opacity:.7">·</span>  SPY ' + d.spy;
      var r = pt.getBoundingClientRect(), w = wrap.getBoundingClientRect();
      tip.style.left = (r.left - w.left + r.width / 2) + "px";
      tip.style.top = (r.top - w.top) + "px";
      tip.classList.add("on");
    }
    function hide() { tip.classList.remove("on"); }
    svg.querySelectorAll(".pt").forEach(function (pt) {
      pt.addEventListener("mouseenter", function () { show(pt); });
      pt.addEventListener("mouseleave", hide);
      pt.addEventListener("focus", function () { show(pt); });
      pt.addEventListener("blur", hide);
    });
  });

  /* Sortable ledger tables (mark a table with data-sortable). Click a header to sort. */
  document.querySelectorAll("table[data-sortable]").forEach(function (table) {
    var body = table.tBodies[0];
    if (!body) return;
    var headers = table.tHead ? table.tHead.rows[0].cells : [];
    Array.prototype.forEach.call(headers, function (th, idx) {
      if (th.classList.contains("no-sort")) return;
      th.classList.add("sortable");
      th.tabIndex = 0;
      var arrow = document.createElement("span");
      arrow.className = "ar";
      th.appendChild(arrow);
      function sort() {
        var asc = th.getAttribute("aria-sort") !== "ascending";
        Array.prototype.forEach.call(headers, function (h) { h.removeAttribute("aria-sort"); });
        th.setAttribute("aria-sort", asc ? "ascending" : "descending");
        var rows = Array.prototype.slice.call(body.rows);
        rows.sort(function (a, b) {
          var x = cell(a, idx), y = cell(b, idx);
          return (x < y ? -1 : x > y ? 1 : 0) * (asc ? 1 : -1);
        });
        rows.forEach(function (r) { body.appendChild(r); });
      }
      th.addEventListener("click", sort);
      th.addEventListener("keydown", function (e) {
        if (e.key === "Enter" || e.key === " ") { e.preventDefault(); sort(); }
      });
    });
    function cell(row, idx) {
      var el = row.cells[idx];
      if (!el) return "";
      var raw = (el.dataset.sort != null ? el.dataset.sort : el.textContent).trim();
      var n = parseFloat(raw.replace(/[^0-9.\-]/g, ""));
      return isNaN(n) || !/[0-9]/.test(raw) ? raw.toLowerCase() : n;
    }
  });
})();
