(function () {
  "use strict";

  var $ = function (selector, root) { return (root || document).querySelector(selector); };
  var $$ = function (selector, root) { return Array.prototype.slice.call((root || document).querySelectorAll(selector)); };

  $$("[data-copy]").forEach(function (button) {
    button.addEventListener("click", function () {
      var target = $(button.dataset.copy);
      if (!target) { return; }
      var text = target.textContent.trim();
      var done = function () {
        var original = button.textContent;
        button.textContent = "Copied";
        setTimeout(function () { button.textContent = original; }, 2000);
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(done, done);
      } else {
        var range = document.createRange();
        range.selectNodeContents(target);
        var selection = window.getSelection();
        selection.removeAllRanges();
        selection.addRange(range);
        document.execCommand("copy");
        done();
      }
    });
  });

  $$("[data-confirm]").forEach(function (element) {
    var type = element.tagName === "FORM" ? "submit" : "click";
    element.addEventListener(type, function (event) {
      if (!window.confirm(element.dataset.confirm)) { event.preventDefault(); }
    });
  });

  var dismissed = [];
  try { dismissed = JSON.parse(localStorage.getItem("ms-dismissed-advisories") || "[]"); } catch (e) { dismissed = []; }
  $$("[data-advisory-id]").forEach(function (alertBox) {
    var id = alertBox.dataset.advisoryId;
    if (dismissed.indexOf(id) !== -1) { alertBox.remove(); return; }
    var close = $("[data-dismiss-advisory]", alertBox);
    if (close) {
      close.addEventListener("click", function () {
        dismissed.push(id);
        try { localStorage.setItem("ms-dismissed-advisories", JSON.stringify(dismissed)); } catch (e) { /* storage unavailable */ }
      });
    }
  });

  var locationButton = $("#use-location");
  if (locationButton) {
    var status = $("#location-status");
    locationButton.addEventListener("click", function () {
      if (!navigator.geolocation) {
        if (status) { status.textContent = "Location is not available on this device."; }
        return;
      }
      if (status) { status.textContent = "Finding your location..."; }
      navigator.geolocation.getCurrentPosition(function (position) {
        $("#id_latitude").value = position.coords.latitude.toFixed(6);
        $("#id_longitude").value = position.coords.longitude.toFixed(6);
        if (status) { status.textContent = "Location added."; }
      }, function () {
        if (status) { status.textContent = "Could not get your location. You can still submit without it."; }
      }, { enableHighAccuracy: true, timeout: 10000 });
    });
  }

  var countySelect = $("#id_county");
  if (countySelect && $("#id_sub_county") && $("#id_ward")) {
    var subSelect = $("#id_sub_county");
    var wardSelect = $("#id_ward");
    fetch(document.body.dataset.locationsUrl).then(function (response) { return response.json(); }).then(function (data) {
      var counties = data.counties;
      var fill = function (select, names, placeholder, selected) {
        select.innerHTML = "";
        select.add(new Option(placeholder, ""));
        names.forEach(function (name) { select.add(new Option(name, name, false, name === selected)); });
      };
      var current = function () {
        return counties.filter(function (c) { return c.name === countySelect.value; })[0] || { sub_counties: [] };
      };
      var updateWards = function (selected) {
        var sub = current().sub_counties.filter(function (s) { return s.name === subSelect.value; })[0];
        fill(wardSelect, sub ? sub.wards : [], "Select ward", selected);
      };
      var updateSubs = function (selectedSub, selectedWard) {
        fill(subSelect, current().sub_counties.map(function (s) { return s.name; }), "Select sub-county", selectedSub);
        updateWards(selectedWard);
      };
      updateSubs(subSelect.dataset.initial, wardSelect.dataset.initial);
      countySelect.addEventListener("change", function () { updateSubs("", ""); });
      subSelect.addEventListener("change", function () { updateWards(""); });
    }).catch(function () { /* selects stay empty if the data cannot load */ });
  }

  var chartData = $("#chart-data");
  if (chartData && window.Chart) {
    var data = JSON.parse(chartData.textContent);
    var palette = ["#0b7bb5", "#0d9488", "#f59f00", "#2f9e44", "#c92a2a", "#6c757d", "#7048e8", "#0b4f6c"];
    var statusColors = ["#868e96", "#f59f00", "#c92a2a", "#2f9e44", "#343a40", "#adb5bd"];
    $$("canvas[data-chart]").forEach(function (canvas) {
      var set = data[canvas.dataset.chart];
      if (!set || !set.labels.length) { return; }
      var type = canvas.dataset.type || "bar";
      var colors = canvas.dataset.chart === "status" ? statusColors : palette;
      new Chart(canvas, {
        type: type,
        data: {
          labels: set.labels,
          datasets: [{
            label: canvas.dataset.label || "Reports",
            data: set.values,
            backgroundColor: type === "line" ? "rgba(11,123,181,.15)" : colors,
            borderColor: type === "line" ? "#0b7bb5" : "#fff",
            fill: type === "line",
            tension: 0.3
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          indexAxis: canvas.dataset.horizontal ? "y" : "x",
          plugins: { legend: { display: type === "doughnut", position: "bottom" } },
          scales: type === "doughnut" ? {} : { y: { beginAtZero: true, ticks: { precision: 0 } }, x: { beginAtZero: true, ticks: { precision: 0 } } }
        }
      });
    });
  }

  var mapElement = $("#map");
  if (mapElement && window.L) {
    var map = L.map(mapElement).setView([0.3, 37.9], 6);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 18,
      attribution: "&copy; OpenStreetMap contributors"
    }).addTo(map);
    var layer = L.layerGroup().addTo(map);
    var colors = { under_review: "#f59f00", verified: "#c92a2a", action_taken: "#2f9e44" };
    var filters = $("#map-filters");
    var count = $("#map-count");
    var line = function (label, value) {
      var row = document.createElement("div");
      var strong = document.createElement("strong");
      strong.textContent = label + ": ";
      row.appendChild(strong);
      row.appendChild(document.createTextNode(value));
      return row;
    };
    var load = function () {
      var params = new URLSearchParams(new FormData(filters));
      Array.from(params.keys()).forEach(function (key) { if (!params.get(key)) { params.delete(key); } });
      fetch(mapElement.dataset.url + "?" + params.toString()).then(function (response) { return response.json(); }).then(function (payload) {
        layer.clearLayers();
        var bounds = [];
        payload.reports.forEach(function (item) {
          var marker = L.circleMarker([item.lat, item.lng], {
            radius: 9, color: "#fff", weight: 2, fillColor: colors[item.status] || "#0b7bb5", fillOpacity: 0.9
          });
          var box = document.createElement("div");
          box.appendChild(line("Source", item.source));
          box.appendChild(line("Area", (item.ward ? item.ward + ", " : "") + item.county));
          box.appendChild(line("Status", item.status_label));
          box.appendChild(line("Verified", item.verified));
          marker.bindPopup(box);
          marker.addTo(layer);
          bounds.push([item.lat, item.lng]);
        });
        if (count) { count.textContent = payload.count + " source" + (payload.count === 1 ? "" : "s") + " shown"; }
        if (bounds.length) { map.fitBounds(bounds, { padding: [30, 30], maxZoom: 10 }); }
      });
    };
    filters.addEventListener("change", load);
    filters.addEventListener("submit", function (event) { event.preventDefault(); load(); });
    load();
  }

  $$("[data-lang-toggle]").forEach(function (button) {
    button.addEventListener("click", function () {
      var lang = button.dataset.langToggle;
      $$("[data-lang]").forEach(function (element) { element.hidden = element.dataset.lang !== lang; });
      $$("[data-lang-toggle]").forEach(function (other) { other.classList.toggle("active", other === button); });
    });
  });

  var quiz = $("#quiz-form");
  if (quiz) {
    var progress = $("#quiz-progress");
    var total = $$("fieldset[data-question]", quiz).length;
    quiz.addEventListener("change", function () {
      var answered = $$("fieldset[data-question]", quiz).filter(function (set) { return $("input:checked", set); }).length;
      if (progress) { progress.textContent = answered + " of " + total + " answered"; }
    });
  }
})();
