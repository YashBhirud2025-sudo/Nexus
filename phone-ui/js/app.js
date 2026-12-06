/* NEXUS Dashboard Main Controller (Android 8.1 compatible ES6) */
(function () {
  "use strict";

  var api = new window.NexusApi();
  var telemetryWs = null;
  var reconnectTimer = null;
  var reconnectDelayMs = 1500;
  var currentView = "home";
  var remoteSessionActive = false;
  var currentFileRoot = 0;
  var currentFilePath = "";
  var latestTelemetry = null;
  var pendingConfirmAction = null;
  var liveTypeEnabled = true;
  var prevLiveText = "";
  var clockTimer = null;
  var gamepadImmersive = false;

  function $(id) {
    return document.getElementById(id);
  }

  function setText(id, val) {
    var el = $(id);
    if (el) {
      el.textContent = val;
    }
  }

  function clearChildren(el) {
    while (el && el.firstChild) {
      el.removeChild(el.firstChild);
    }
  }

  function makeRow(titleText, subText, rightNodes) {
    var row = document.createElement("div");
    row.className = "list-row";
    var main = document.createElement("div");
    main.className = "list-main";
    var t = document.createElement("div");
    t.className = "list-title";
    t.textContent = titleText;
    var s = document.createElement("div");
    s.className = "list-sub";
    s.textContent = subText;
    main.appendChild(t);
    main.appendChild(s);
    row.appendChild(main);
    if (rightNodes && rightNodes.length) {
      var actions = document.createElement("div");
      actions.className = "row-gap";
      for (var i = 0; i < rightNodes.length; i += 1) {
        actions.appendChild(rightNodes[i]);
      }
      row.appendChild(actions);
    }
    return row;
  }

  function makeBtn(label, cls, onClick) {
    var b = document.createElement("button");
    b.type = "button";
    b.className = "btn btn-xs " + (cls || "");
    b.textContent = label;
    b.addEventListener("click", onClick);
    return b;
  }

  function formatBytes(bytes) {
    if (bytes === null || bytes === undefined) {
      return "--";
    }
    var units = ["B", "KB", "MB", "GB", "TB"];
    var val = bytes;
    var idx = 0;
    while (val >= 1024 && idx < units.length - 1) {
      val /= 1024;
      idx += 1;
    }
    return val.toFixed(idx === 0 ? 0 : 1) + " " + units[idx];
  }

  function formatUptime(secs) {
    if (!secs && secs !== 0) {
      return "--";
    }
    var d = Math.floor(secs / 86400);
    var h = Math.floor((secs % 86400) / 3600);
    var m = Math.floor((secs % 3600) / 60);
    return (d > 0 ? d + "d " : "") + h + "h " + m + "m";
  }

  function showConfirm(title, message, onConfirm) {
    setText("confirm-title", title);
    setText("confirm-message", message);
    pendingConfirmAction = onConfirm;
    $("confirm-modal").classList.remove("hidden");
  }

  function hideConfirm() {
    pendingConfirmAction = null;
    $("confirm-modal").classList.add("hidden");
  }

  var trackpad = new window.RemoteTrackpad(
    $("trackpad-surface"),
    api,
    function () {
      var el = $("trackpad-sens");
      return el ? parseFloat(el.value) || 1.75 : 1.75;
    },
    function () {
      return remoteSessionActive;
    },
    function (msg) {
      setText("remote-feedback", msg);
    }
  );

  var gamepad = new window.GameController({
    trackpad: trackpad,
    isSessionActive: function () { return remoteSessionActive; },
    lStickEl: $("pad-stick"),
    lKnobEl: $("pad-knob"),
    rStickEl: $("pad-rstick"),
    rKnobEl: $("pad-rknob"),
    touchpadEl: $("ps-touchpad"),
    onStatus: function (msg) { setText("game-feedback", msg); },
    onSensorStatus: function (txt) { setText("game-sensor-tag", txt); }
  });

  function setRemoteSessionUi(active) {
    remoteSessionActive = !!active;
    setText("remote-session-tag", active ? "ACTIVE" : "DISABLED");
    if (active) {
      setText("remote-feedback", "");
      setText("game-feedback", "");
    } else {
      gamepad.releaseAll();
    }
    var toggleBtn = $("btn-remote-toggle");
    if (toggleBtn) {
      toggleBtn.textContent = active ? "DISABLE CONTROL" : "ENABLE CONTROL";
      toggleBtn.className = active ? "btn btn-danger" : "btn btn-primary";
    }
    var gameBtn = $("btn-game-control");
    if (gameBtn) {
      gameBtn.textContent = active ? "ACTIVE" : "ENABLE";
      gameBtn.className = active ? "btn btn-xs btn-danger" : "btn btn-xs btn-primary";
    }
    var ctrlPill = $("btn-topbar-ctrl");
    if (ctrlPill) {
      if (active) {
        ctrlPill.classList.remove("hidden");
      } else {
        ctrlPill.classList.add("hidden");
      }
    }
    if (active) {
      trackpad.connectWs();
    } else {
      trackpad.disconnectWs();
    }
  }

  function showAuthScreen() {
    $("auth-view").classList.remove("hidden");
    $("app-views").classList.add("hidden");
    $("bottom-nav").classList.add("hidden");
    $("conn-dot").classList.remove("online");
    setText("ws-badge", "LOCKED");
    if (telemetryWs) {
      try { telemetryWs.close(); } catch (e) {}
      telemetryWs = null;
    }
    setRemoteSessionUi(false);
  }

  function showAppScreen() {
    $("auth-view").classList.add("hidden");
    $("app-views").classList.remove("hidden");
    $("bottom-nav").classList.remove("hidden");
  }

  function switchView(name) {
    currentView = name;
    var views = document.querySelectorAll(".view");
    for (var i = 0; i < views.length; i += 1) {
      if (views[i].getAttribute("data-view") === name) {
        views[i].classList.add("active");
      } else {
        views[i].classList.remove("active");
      }
    }
    var tabs = document.querySelectorAll(".tab-btn");
    for (var j = 0; j < tabs.length; j += 1) {
      if (tabs[j].getAttribute("data-nav") === name) {
        tabs[j].classList.add("active");
      } else {
        tabs[j].classList.remove("active");
      }
    }
    $("nav-drawer").classList.add("hidden");

    if (name !== "gamepad") {
      gamepad.releaseAll();
      if (gamepadImmersive) {
        gamepadImmersive = false;
        document.body.classList.remove("gamepad-immersive");
        setText("btn-pad-fullscreen", "FULL PAD");
        try {
          if (window.screen && screen.orientation && screen.orientation.unlock) {
            screen.orientation.unlock();
          }
        } catch (e) {}
      }
    }
    if (name === "home" || name === "monitor" || name === "network") {
      if (latestTelemetry) {
        renderTelemetry(latestTelemetry);
      }
    }
    if (name === "clock") {
      startClock();
    } else {
      stopClock();
    }
    if (name === "processes") { loadProcessesAndWindows(); }
    if (name === "analytics") { loadAnalytics(); }
    if (name === "media") { loadMediaStatus(); }
    if (name === "files") { loadFileRoots(); }
    if (name === "system") { loadSystemCapabilities(); }
    if (name === "remote") { loadRemoteMeta(); }
    if (name === "gamepad") {
      api.request("/api/desktop/session").then(function (s) {
        setRemoteSessionUi(!!s.active);
      }).catch(function () {});
    }
    if (name === "settings") { loadSettingsView(); }
  }

  function renderTelemetry(t) {
    latestTelemetry = t;
    setText("host-label", t.hostname || "ONLINE");

    // Avoid rebuilding offscreen DOM nodes while using the Remote Trackpad on older phones
    if (currentView === "home") {
      setText("home-cpu", t.cpu.utilization_percent.toFixed(1) + "%");
      $("home-cpu-bar").style.width = Math.min(100, t.cpu.utilization_percent) + "%";
      setText("home-ram", t.ram.percent.toFixed(1) + "%");
      $("home-ram-bar").style.width = Math.min(100, t.ram.percent) + "%";

      if (t.gpu && t.gpu.available) {
        setText("home-gpu", t.gpu.utilization_percent !== null ? (t.gpu.utilization_percent.toFixed(0) + "%") : "N/A");
        setText("home-vram", (t.gpu.vram_used_mb || 0) + " / " + (t.gpu.vram_total_mb || 0) + " MB");
      } else {
        setText("home-gpu", "N/A");
        setText("home-vram", "Unavailable");
      }

      var gpuTemp = (t.sensors && t.sensors.gpu_temp_c !== null) ? (t.sensors.gpu_temp_c + " °C") : "N/A";
      var acpiTemp = (t.sensors && t.sensors.acpi_temp_c !== null) ? (t.sensors.acpi_temp_c + " °C") : "N/A";
      setText("home-temp", gpuTemp);
      setText("home-acpi", "ACPI: " + acpiTemp);

      setText("home-ip", t.network.primary_local_ip || "--");
      setText("home-uptime", formatUptime(t.uptime_seconds));
      setText("home-battery", t.battery.available ? (t.battery.percent + "% (" + t.battery.status_label + ")") : "N/A");
      setText("home-dl", t.network.download_mbps.toFixed(2) + " Mbps");
      setText("home-ul", t.network.upload_mbps.toFixed(2) + " Mbps");
      return;
    }

    if (currentView === "monitor") {
      setText("mon-cpu-freq", t.cpu.frequency_mhz ? (Math.round(t.cpu.frequency_mhz) + " MHz") : "-- MHz");
      setText("mon-cpu-pct", t.cpu.utilization_percent.toFixed(1) + "%");
      setText("mon-cpu-cores", (t.cpu.physical_cores || "?") + "P / " + t.cpu.logical_cores + "L");
      setText("mon-ram-used", formatBytes(t.ram.used_bytes) + " / " + formatBytes(t.ram.total_bytes));
      setText("mon-ram-avail", formatBytes(t.ram.available_bytes));

      var coreBars = $("mon-core-bars");
      if (coreBars && t.cpu.per_core_percent) {
        clearChildren(coreBars);
        for (var c = 0; c < t.cpu.per_core_percent.length; c += 1) {
          var cVal = t.cpu.per_core_percent[c];
          var item = document.createElement("div");
          item.className = "core-item";
          var lbl = document.createElement("div");
          lbl.textContent = "C" + c + " " + Math.round(cVal) + "%";
          var bar = document.createElement("div");
          bar.className = "bar";
          var fill = document.createElement("div");
          fill.className = "bar-fill";
          fill.style.width = Math.min(100, cVal) + "%";
          bar.appendChild(fill);
          item.appendChild(lbl);
          item.appendChild(bar);
          coreBars.appendChild(item);
        }
      }

      if (t.gpu && t.gpu.available) {
        setText("mon-gpu-driver", "DRV " + (t.gpu.driver_version || "--"));
        setText("mon-gpu-name", t.gpu.name || "NVIDIA GPU");
        setText("mon-gpu-util", (t.gpu.utilization_percent !== null ? t.gpu.utilization_percent + "%" : "N/A") + " / " + (t.gpu.power_draw_w !== null ? t.gpu.power_draw_w + "W" : "N/A"));
        setText("mon-gpu-vram", (t.gpu.vram_used_mb || 0) + " / " + (t.gpu.vram_total_mb || 0) + " MB");
        setText("mon-gpu-temp", t.gpu.temperature_c !== null ? (t.gpu.temperature_c + " °C") : "N/A");
        setText("mon-gpu-note", t.gpu.status_note || "");
      } else {
        setText("mon-gpu-driver", "UNAVAILABLE");
        setText("mon-gpu-name", "Unavailable");
        setText("mon-gpu-note", (t.gpu && t.gpu.status_note) || "");
      }

      var sensorsList = $("mon-sensors-list");
      if (sensorsList && t.sensors && t.sensors.readings) {
        clearChildren(sensorsList);
        for (var s = 0; s < t.sensors.readings.length; s += 1) {
          var r = t.sensors.readings[s];
          var valStr = r.available && r.value !== null ? (r.value + " " + r.unit) : "Unavailable / N/A";
          var noteStr = r.source + (r.status_note ? (" • " + r.status_note) : "");
          var tag = document.createElement("span");
          tag.className = "tag";
          tag.textContent = valStr;
          sensorsList.appendChild(makeRow(r.label, noteStr, [tag]));
        }
      }

      setText("mon-disk-io", "R: " + formatBytes(t.disk_io.read_bytes_per_sec) + "/s | W: " + formatBytes(t.disk_io.write_bytes_per_sec) + "/s");
      var disksList = $("mon-disks-list");
      if (disksList && t.disks) {
        clearChildren(disksList);
        for (var d = 0; d < t.disks.length; d += 1) {
          var dk = t.disks[d];
          var dTag = document.createElement("span");
          dTag.className = "tag";
          dTag.textContent = dk.percent + "%";
          disksList.appendChild(makeRow(dk.mountpoint + " (" + dk.fstype + ")", formatBytes(dk.used_bytes) + " / " + formatBytes(dk.total_bytes), [dTag]));
        }
      }
      return;
    }

    if (currentView === "network") {
      setText("net-active-iface", t.network.active_interface || "NONE");
      setText("net-dl-mbps", t.network.download_mbps.toFixed(2) + " Mbps (" + formatBytes(t.network.download_bps) + "/s)");
      setText("net-ul-mbps", t.network.upload_mbps.toFixed(2) + " Mbps (" + formatBytes(t.network.upload_bps) + "/s)");
      setText("net-lan-rates", t.network.lan_download_mbps.toFixed(2) + " / " + t.network.lan_upload_mbps.toFixed(2) + " Mbps");
      setText("net-local-ip", t.network.primary_local_ip || "--");
      setText("net-total-rx", formatBytes(t.network.total_bytes_recv));
      setText("net-total-tx", formatBytes(t.network.total_bytes_sent));
      setText("net-wifi-note", t.network.wifi_note || "");

      var ifacesEl = $("net-ifaces-list");
      if (ifacesEl && t.network.interfaces) {
        clearChildren(ifacesEl);
        for (var n = 0; n < t.network.interfaces.length; n += 1) {
          var iface = t.network.interfaces[n];
          if (!iface.is_up && iface.bytes_recv === 0 && iface.bytes_sent === 0) {
            continue;
          }
          var nTag = document.createElement("span");
          nTag.className = "tag";
          nTag.textContent = iface.is_up ? "UP" : "DOWN";
          var ipText = (iface.ipv4 && iface.ipv4.length) ? iface.ipv4.join(", ") : "No IPv4";
          var sub = ipText + " | DL " + iface.download_mbps.toFixed(2) + " / UL " + iface.upload_mbps.toFixed(2) + " Mbps";
          ifacesEl.appendChild(makeRow(iface.name, sub, [nTag]));
        }
      }
    }
  }

  function connectTelemetryWs() {
    if (!api.token) {
      return;
    }
    if (reconnectTimer) {
      clearTimeout(reconnectTimer);
      reconnectTimer = null;
    }
    if (telemetryWs && (telemetryWs.readyState === 0 || telemetryWs.readyState === 1)) {
      return;
    }

    setText("ws-badge", "CONN...");
    telemetryWs = new WebSocket(api.wsUrl("/ws/telemetry"));

    telemetryWs.onopen = function () {
      reconnectDelayMs = 1500;
      $("conn-dot").classList.add("online");
      setText("ws-badge", "LIVE");
      telemetryWs.send(JSON.stringify({ type: "set_interval", interval_ms: api.getRefreshMs() }));
    };

    telemetryWs.onmessage = function (ev) {
      try {
        var msg = JSON.parse(ev.data);
        if (msg.type === "telemetry" && msg.data) {
          renderTelemetry(msg.data);
        }
      } catch (e) {}
    };

    telemetryWs.onclose = function () {
      $("conn-dot").classList.remove("online");
      setText("ws-badge", "RETRY");
      telemetryWs = null;
      if (api.token) {
        reconnectTimer = setTimeout(connectTelemetryWs, reconnectDelayMs);
        reconnectDelayMs = Math.min(10000, Math.round(reconnectDelayMs * 1.5));
      }
    };
  }

  function loadAnalytics() {
    var rangeSec = parseInt($("analytics-range").value, 10) || 300;
    api.request("/api/telemetry/history?range_seconds=" + rangeSec).then(function (data) {
      var peaksEl = $("analytics-peaks");
      clearChildren(peaksEl);
      var pk = data.peaks || {};
      var entries = [
        ["PEAK CPU", pk.cpu_percent !== null && pk.cpu_percent !== undefined ? pk.cpu_percent + "%" : "--"],
        ["PEAK RAM", pk.ram_percent !== null && pk.ram_percent !== undefined ? pk.ram_percent + "%" : "--"],
        ["PEAK GPU", pk.gpu_percent !== null && pk.gpu_percent !== undefined ? pk.gpu_percent + "%" : "N/A"],
        ["PEAK GPU TEMP", pk.gpu_temp_c !== null && pk.gpu_temp_c !== undefined ? pk.gpu_temp_c + " °C" : "N/A"],
        ["PEAK DL", pk.download_mbps !== null && pk.download_mbps !== undefined ? pk.download_mbps + " Mbps" : "--"],
        ["SAMPLES", String(data.point_count || 0)],
      ];
      for (var i = 0; i < entries.length; i += 1) {
        var box = document.createElement("div");
        var lbl = document.createElement("span");
        lbl.className = "label";
        lbl.textContent = entries[i][0];
        var val = document.createElement("span");
        val.textContent = entries[i][1];
        box.appendChild(lbl);
        box.appendChild(val);
        peaksEl.appendChild(box);
      }

      var pts = data.points || [];
      window.NexusCharts.drawTimeSeriesChart($("chart-cpu-ram"), [
        { label: "CPU%", color: "#00ff88", values: pts.map(function (p) { return p.cpu_percent; }) },
        { label: "RAM%", color: "#38bdf8", values: pts.map(function (p) { return p.ram_percent; }) },
      ], { fixedMax: 100 });

      window.NexusCharts.drawTimeSeriesChart($("chart-gpu-temp"), [
        { label: "GPU%", color: "#f59e0b", values: pts.map(function (p) { return p.gpu_percent; }) },
        { label: "GPU°C", color: "#ef4444", values: pts.map(function (p) { return p.gpu_temp_c; }) },
        { label: "ACPI°C", color: "#a78bfa", values: pts.map(function (p) { return p.acpi_temp_c; }) },
      ], { fixedMax: 105 });

      window.NexusCharts.drawTimeSeriesChart($("chart-network"), [
        { label: "DL Mbps", color: "#00ff88", values: pts.map(function (p) { return p.download_mbps; }) },
        { label: "UL Mbps", color: "#fb7185", values: pts.map(function (p) { return p.upload_mbps; }) },
      ], {});
    }).catch(function () {});
  }

  function renderWindowList(el, wins, onAfterAction, feedbackId) {
    clearChildren(el);
    if (!wins.length) {
      el.appendChild(makeRow("No visible windows", "", []));
      return;
    }
    var handleErr = function (err) {
      if (feedbackId) {
        setText(feedbackId, (err && err.message) ? err.message : "Window action failed.");
      }
    };
    for (var i = 0; i < wins.length; i += 1) {
      (function (w) {
        var bFocus = makeBtn("SWITCH", "btn-primary", function () {
          api.request("/api/windows/" + w.hwnd + "/action", { method: "POST", json: { action: "focus" } })
            .then(onAfterAction).catch(handleErr);
        });
        var bMin = makeBtn("MIN", "", function () {
          api.request("/api/windows/" + w.hwnd + "/action", { method: "POST", json: { action: "minimize" } })
            .then(onAfterAction).catch(handleErr);
        });
        var bClose = makeBtn("CLOSE", "btn-danger", function () {
          showConfirm("CLOSE WINDOW", "Close '" + w.title + "'?", function () {
            api.request("/api/windows/" + w.hwnd + "/action", { method: "POST", json: { action: "close", confirm: true } })
              .then(onAfterAction).catch(handleErr);
          });
        });
        el.appendChild(makeRow(w.title, w.process_name + " (PID " + w.pid + ")" + (w.is_active ? " • ACTIVE" : ""), [bFocus, bMin, bClose]));
      })(wins[i]);
    }
  }

  function loadProcessesAndWindows() {
    var q = encodeURIComponent(($("proc-search").value || "").trim());
    var sortBy = $("proc-sort").value || "cpu";

    api.request("/api/windows").then(function (wins) {
      renderWindowList($("windows-list"), wins, loadProcessesAndWindows, "windows-feedback");
    }).catch(function () {});

    api.request("/api/apps").then(function (data) {
      var sel = $("approved-apps-select");
      clearChildren(sel);
      var apps = data.apps || [];
      for (var i = 0; i < apps.length; i += 1) {
        var opt = document.createElement("option");
        opt.value = apps[i].key;
        opt.textContent = apps[i].key + " (" + apps[i].target + ")";
        sel.appendChild(opt);
      }
    }).catch(function () {});

    api.request("/api/processes?search=" + q + "&sort_by=" + sortBy + "&limit=60").then(function (procs) {
      var el = $("processes-list");
      clearChildren(el);
      for (var i = 0; i < procs.length; i += 1) {
        (function (p) {
          var nodes = [];
          if (!p.protected) {
            nodes.push(makeBtn("END", "btn-danger", function () {
              showConfirm("TERMINATE PROCESS", "Terminate '" + p.name + "' (PID " + p.pid + ")?", function () {
                api.request("/api/processes/" + p.pid + "/terminate", { method: "POST", json: { confirm: true } }).then(loadProcessesAndWindows);
              });
            }));
          } else {
            var lockTag = document.createElement("span");
            lockTag.className = "tag";
            lockTag.textContent = "SYS";
            nodes.push(lockTag);
          }
          var sub = "PID " + p.pid + " | CPU " + p.cpu_percent + "% | RAM " + p.memory_mb + " MB";
          el.appendChild(makeRow(p.name, sub, nodes));
        })(procs[i]);
      }
    }).catch(function () {});
  }

  function loadMediaStatus() {
    api.request("/api/media").then(function (m) {
      setText("media-status-tag", (m.status || "unknown").toUpperCase());
      setText("media-title", m.has_session ? (m.title || "Untitled Media") : "No active media session");
      setText("media-artist", m.has_session ? (m.artist || "Unknown artist") : (m.note || "--"));
      setText("media-app", m.app_id ? ("Source: " + m.app_id) : "--");
      if (m.volume_percent !== null && m.volume_percent !== undefined) {
        $("media-vol-slider").value = m.volume_percent;
        setText("media-vol-tag", m.volume_percent + "%" + (m.muted ? " (MUTED)" : ""));
      }
    }).catch(function (err) {
      setText("media-feedback", err.message);
    });
  }

  function loadRemoteMeta() {
    api.request("/api/desktop/session").then(function (s) {
      setRemoteSessionUi(!!s.active);
    }).catch(function () {});

    api.request("/api/windows").then(function (wins) {
      renderWindowList($("remote-windows-list"), wins, loadRemoteMeta, "remote-feedback");
    }).catch(function () {});

    api.request("/api/desktop/displays").then(function (displays) {
      var sel = $("display-select");
      clearChildren(sel);
      for (var i = 0; i < displays.length; i += 1) {
        var d = displays[i];
        var opt = document.createElement("option");
        opt.value = String(d.index);
        opt.textContent = "Display " + (d.index + 1) + " (" + d.width + "x" + d.height + (d.is_primary ? " Primary" : "") + ")";
        sel.appendChild(opt);
      }
    }).catch(function () {});
  }

  function loadFileRoots() {
    api.request("/api/files/roots").then(function (data) {
      var sel = $("files-root-select");
      clearChildren(sel);
      var roots = data.roots || [];
      for (var i = 0; i < roots.length; i += 1) {
        var opt = document.createElement("option");
        opt.value = String(roots[i].root_id);
        opt.textContent = roots[i].label + " (" + roots[i].path + ")";
        sel.appendChild(opt);
      }
      if (roots.length) {
        currentFileRoot = roots[0].root_id;
        loadDirectory("");
      }
    }).catch(function (err) {
      setText("files-status", err.message);
    });
  }

  function loadDirectory(relPath) {
    currentFilePath = relPath || "";
    setText("files-cwd", "/" + currentFilePath);
    api.request("/api/files/list?root_id=" + currentFileRoot + "&path=" + encodeURIComponent(currentFilePath)).then(function (data) {
      var listEl = $("files-list");
      clearChildren(listEl);
      var entries = data.entries || [];
      if (!entries.length) {
        listEl.appendChild(makeRow("Empty folder", "No files in this directory", []));
        return;
      }
      for (var i = 0; i < entries.length; i += 1) {
        (function (entry) {
          if (entry.is_dir) {
            var openBtn = makeBtn("OPEN", "btn-primary", function () {
              loadDirectory(entry.relative_path);
            });
            listEl.appendChild(makeRow("[DIR] " + entry.name, "Folder", [openBtn]));
          } else {
            var dlBtn = makeBtn("GET", "btn-primary", function () {
              var url = "/api/files/download?root_id=" + currentFileRoot + "&path=" + encodeURIComponent(entry.relative_path);
              api.request(url, { rawBlob: true }).then(function (blob) {
                var a = document.createElement("a");
                a.href = URL.createObjectURL(blob);
                a.download = entry.name;
                a.click();
              }).catch(function (e) { setText("files-status", e.message); });
            });
            listEl.appendChild(makeRow(entry.name, formatBytes(entry.size_bytes), [dlBtn]));
          }
        })(entries[i]);
      }
    }).catch(function (err) {
      setText("files-status", err.message);
    });
  }

  function loadSystemCapabilities() {
    api.request("/api/system/capabilities").then(function (cap) {
      if (cap.brightness_supported && cap.brightness_percent !== null) {
        $("sys-bright-slider").disabled = false;
        $("sys-bright-slider").value = cap.brightness_percent;
        setText("sys-bright-tag", cap.brightness_percent + "%");
      } else {
        $("sys-bright-slider").disabled = true;
        setText("sys-bright-tag", "UNSUPPORTED");
      }

      var planSel = $("sys-power-plan");
      clearChildren(planSel);
      var plans = cap.power_plans || [];
      for (var i = 0; i < plans.length; i += 1) {
        var opt = document.createElement("option");
        opt.value = plans[i].guid;
        opt.textContent = plans[i].name + (plans[i].active ? " (Active)" : "");
        if (plans[i].active) { opt.selected = true; }
        planSel.appendChild(opt);
      }

      var grid = $("sys-settings-grid");
      clearChildren(grid);
      var pages = cap.settings_pages || [];
      for (var p = 0; p < pages.length; p += 1) {
        (function (pg) {
          var b = document.createElement("button");
          b.type = "button";
          b.className = "btn";
          b.textContent = pg.toUpperCase();
          b.addEventListener("click", function () {
            api.request("/api/system/action", { method: "POST", json: { action: "open_settings", value: pg } })
              .then(function (res) { setText("sys-feedback", res.message); })
              .catch(function (e) { setText("sys-feedback", e.message); });
          });
          grid.appendChild(b);
        })(pages[p]);
      }
    }).catch(function (err) {
      setText("sys-feedback", err.message);
    });
  }

  function loadSettingsView() {
    $("set-refresh-ms").value = String(api.getRefreshMs());
    api.request("/api/auth/me").then(function (me) {
      setText("set-device-name", me.device_name);
      setText("set-perms", (me.permissions || []).join(", "));
    }).catch(function () {});
  }

  function bindEvents() {
    api.onUnauthorized = showAuthScreen;

    $("pair-form").addEventListener("submit", function (ev) {
      ev.preventDefault();
      setText("pair-status", "Pairing...");
      api.request("/api/auth/pair", {
        method: "POST",
        json: {
          code: $("pair-code").value.trim(),
          device_name: $("pair-device-name").value.trim(),
        },
      }).then(function (res) {
        api.setToken(res.token);
        $("pair-code").value = "";
        setText("pair-status", "");
        showAppScreen();
        connectTelemetryWs();
      }).catch(function (err) {
        setText("pair-status", err.message);
      });
    });

    // Navigation buttons
    var navEls = document.querySelectorAll("[data-nav]");
    for (var i = 0; i < navEls.length; i += 1) {
      navEls[i].addEventListener("click", function () {
        switchView(this.getAttribute("data-nav"));
      });
    }
    $("btn-nav-drawer").addEventListener("click", function () {
      $("nav-drawer").classList.remove("hidden");
    });
    $("btn-close-drawer").addEventListener("click", function () {
      $("nav-drawer").classList.add("hidden");
    });

    // Fullscreen toggle (APK-like fullscreen without Chrome UI + immersive Gamepad)
    function isBrowserFullscreen() {
      return !!(document.fullscreenElement || document.webkitFullscreenElement);
    }

    function requestBrowserFullscreen() {
      var docEl = document.documentElement;
      if (docEl.requestFullscreen) {
        docEl.requestFullscreen().catch(function () {});
      } else if (docEl.webkitRequestFullscreen) {
        docEl.webkitRequestFullscreen();
      }
    }

    function exitBrowserFullscreen() {
      if (document.exitFullscreen) {
        document.exitFullscreen().catch(function () {});
      } else if (document.webkitExitFullscreen) {
        document.webkitExitFullscreen();
      }
    }

    function syncImmersiveUi() {
      var isFs = isBrowserFullscreen();
      setText("btn-fullscreen", isFs ? "EXIT" : "FULL");
      if (currentView !== "gamepad") {
        gamepadImmersive = false;
      }
      if (gamepadImmersive) {
        document.body.classList.add("gamepad-immersive");
        setText("btn-pad-fullscreen", "EXIT FULL");
      } else {
        document.body.classList.remove("gamepad-immersive");
        setText("btn-pad-fullscreen", "FULL PAD");
      }
    }

    function handleFsChange() {
      var isFs = isBrowserFullscreen();
      if (currentView === "gamepad") {
        gamepadImmersive = isFs;
      } else {
        gamepadImmersive = false;
      }
      syncImmersiveUi();
    }

    $("btn-fullscreen").addEventListener("click", function () {
      if (!isBrowserFullscreen()) {
        if (currentView === "gamepad") {
          gamepadImmersive = true;
          try {
            if (window.screen && screen.orientation && screen.orientation.lock) {
              screen.orientation.lock("landscape").catch(function () {});
            }
          } catch (e) {}
        }
        requestBrowserFullscreen();
      } else {
        gamepadImmersive = false;
        exitBrowserFullscreen();
      }
      syncImmersiveUi();
    });

    $("btn-pad-fullscreen").addEventListener("click", function () {
      gamepadImmersive = !gamepadImmersive;
      if (gamepadImmersive) {
        requestBrowserFullscreen();
        try {
          if (window.screen && screen.orientation && screen.orientation.lock) {
            screen.orientation.lock("landscape").catch(function () {});
          }
        } catch (e) {}
      } else {
        if (isBrowserFullscreen()) {
          exitBrowserFullscreen();
        }
        try {
          if (window.screen && screen.orientation && screen.orientation.unlock) {
            screen.orientation.unlock();
          }
        } catch (e) {}
      }
      syncImmersiveUi();
    });

    document.addEventListener("fullscreenchange", handleFsChange);
    document.addEventListener("webkitfullscreenchange", handleFsChange);

    // Confirm modal
    $("confirm-cancel").addEventListener("click", hideConfirm);
    $("confirm-ok").addEventListener("click", function () {
      var fn = pendingConfirmAction;
      hideConfirm();
      if (typeof fn === "function") {
        fn();
      }
    });

    // Quick actions
    $("quick-mute-btn").addEventListener("click", function () {
      api.request("/api/media/action", { method: "POST", json: { action: "toggle_mute" } }).catch(function () {});
    });
    $("quick-lock-btn").addEventListener("click", function () {
      api.request("/api/system/action", { method: "POST", json: { action: "lock" } }).catch(function () {});
    });

    // Remote input controls
    $("btn-remote-toggle").addEventListener("click", function () {
      api.request("/api/desktop/session", {
        method: "POST",
        json: { enabled: !remoteSessionActive },
      }).then(function (res) {
        setRemoteSessionUi(!!res.active);
      }).catch(function () {});
    });
    $("btn-game-control").addEventListener("click", function () {
      api.request("/api/desktop/session", {
        method: "POST",
        json: { enabled: !remoteSessionActive },
      }).then(function (res) {
        setRemoteSessionUi(!!res.active);
      }).catch(function () {});
    });
    $("game-preset").addEventListener("change", function () {
      gamepad.setPreset(this.value);
    });
    $("game-gyro-mode").addEventListener("change", function () {
      gamepad.setGyroMode(this.value);
    });
    $("btn-gyro-cal").addEventListener("click", function () {
      gamepad.calibrate();
    });
    $("btn-gyro-invert").addEventListener("click", function () {
      gamepad.invertY = !gamepad.invertY;
      this.textContent = gamepad.invertY ? "INV: Y" : "INV: N";
    });
    $("game-gyro-sens").addEventListener("input", function () {
      gamepad.gyroSens = parseFloat(this.value) || 1.6;
    });
    document.addEventListener("visibilitychange", function () {
      if (document.hidden) {
        gamepad.releaseAll();
      }
    });
    $("btn-topbar-ctrl").addEventListener("click", function () {
      api.request("/api/desktop/session", { method: "POST", json: { enabled: false } })
        .then(function () { setRemoteSessionUi(false); });
    });

    $("btn-left-click").addEventListener("click", function () {
      trackpad.sendPayload({ type: "click", button: "left", double: false });
    });
    $("btn-right-click").addEventListener("click", function () {
      trackpad.sendPayload({ type: "click", button: "right", double: false });
    });
    $("btn-dbl-click").addEventListener("click", function () {
      trackpad.sendPayload({ type: "click", button: "left", double: true });
    });
    $("btn-scroll-up").addEventListener("click", function () {
      trackpad.sendPayload({ type: "scroll", dx: 0, dy: 120 });
    });
    $("btn-scroll-down").addEventListener("click", function () {
      trackpad.sendPayload({ type: "scroll", dx: 0, dy: -120 });
    });
    $("btn-alt-tab").addEventListener("click", function () {
      trackpad.sendPayload({ type: "key", key: "tab", modifiers: ["alt"] });
    });
    $("btn-prev-tab").addEventListener("click", function () {
      trackpad.sendPayload({ type: "key", key: "tab", modifiers: ["ctrl", "shift"] });
    });
    $("btn-next-tab").addEventListener("click", function () {
      trackpad.sendPayload({ type: "key", key: "tab", modifiers: ["ctrl"] });
    });
    $("btn-win-tab").addEventListener("click", function () {
      trackpad.sendPayload({ type: "key", key: "tab", modifiers: ["win"] });
    });
    $("btn-remote-refresh-wins").addEventListener("click", loadRemoteMeta);

    // Live typing & mobile Enter support
    $("btn-live-type-toggle").addEventListener("click", function () {
      liveTypeEnabled = !liveTypeEnabled;
      this.textContent = liveTypeEnabled ? "LIVE: ON" : "LIVE: OFF";
      this.className = liveTypeEnabled ? "btn btn-xs btn-primary" : "btn btn-xs";
      prevLiveText = $("remote-text-input").value || "";
      $("remote-text-input").placeholder = liveTypeEnabled
        ? "Type live to laptop (Enter sends)..."
        : "Type text, press Enter or SEND...";
    });

    $("remote-text-input").addEventListener("input", function () {
      if (!liveTypeEnabled) {
        return;
      }
      var cur = this.value || "";
      if (!remoteSessionActive) {
        setText("remote-feedback", "Tap ENABLE CONTROL first to use live typing.");
        prevLiveText = cur;
        return;
      }
      var p = 0;
      var minLen = Math.min(prevLiveText.length, cur.length);
      while (p < minLen && prevLiveText.charAt(p) === cur.charAt(p)) {
        p += 1;
      }
      var delCount = prevLiveText.length - p;
      var addStr = cur.slice(p);
      for (var d = 0; d < delCount; d += 1) {
        trackpad.sendPayload({ type: "key", key: "backspace" });
      }
      if (addStr) {
        trackpad.sendPayload({ type: "key", text: addStr });
      }
      if (addStr.indexOf("\n") !== -1) {
        this.value = "";
        prevLiveText = "";
      } else {
        prevLiveText = cur;
      }
    });

    $("remote-text-input").addEventListener("keydown", function (ev) {
      var code = ev.keyCode || ev.which;
      if (ev.key === "Enter" || code === 13) {
        ev.preventDefault();
        if (!remoteSessionActive) {
          setText("remote-feedback", "Tap ENABLE CONTROL first to send text or keys.");
          return;
        }
        var txt = this.value || "";
        if (liveTypeEnabled) {
          trackpad.sendPayload({ type: "key", key: "enter" });
        } else if (txt) {
          trackpad.sendPayload({ type: "key", text: txt });
        } else {
          trackpad.sendPayload({ type: "key", key: "enter" });
        }
        this.value = "";
        prevLiveText = "";
        return;
      }
      if ((ev.key === "Backspace" || code === 8) && liveTypeEnabled && !(this.value || "")) {
        ev.preventDefault();
        trackpad.sendPayload({ type: "key", key: "backspace" });
      }
    });

    $("btn-send-text").addEventListener("click", function () {
      var input = $("remote-text-input");
      var txt = input.value || "";
      if (!remoteSessionActive) {
        setText("remote-feedback", "Tap ENABLE CONTROL first to send text.");
        return;
      }
      if (liveTypeEnabled) {
        trackpad.sendPayload({ type: "key", key: "enter" });
      } else if (txt) {
        trackpad.sendPayload({ type: "key", text: txt });
      }
      input.value = "";
      prevLiveText = "";
    });

    var keyBtns = document.querySelectorAll("[data-key]");
    for (var k = 0; k < keyBtns.length; k += 1) {
      keyBtns[k].addEventListener("click", function () {
        trackpad.sendPayload({ type: "key", key: this.getAttribute("data-key") });
      });
    }

    $("btn-clip-pull").addEventListener("click", function () {
      api.request("/api/desktop/clipboard").then(function (d) {
        $("clipboard-input").value = d.text || "";
      });
    });
    $("btn-clip-push").addEventListener("click", function () {
      api.request("/api/desktop/clipboard", { method: "POST", json: { text: $("clipboard-input").value } });
    });
    $("btn-take-screenshot").addEventListener("click", function () {
      var disp = $("display-select").value || "0";
      api.request("/api/desktop/screenshot?display_index=" + encodeURIComponent(disp), { rawBlob: true }).then(function (blob) {
        $("screenshot-img").src = URL.createObjectURL(blob);
        $("screenshot-box").classList.remove("hidden");
      });
    });

    // Processes
    $("btn-refresh-procs").addEventListener("click", loadProcessesAndWindows);
    $("proc-sort").addEventListener("change", loadProcessesAndWindows);
    $("btn-launch-app").addEventListener("click", function () {
      var key = $("approved-apps-select").value;
      if (key) {
        api.request("/api/apps/launch", { method: "POST", json: { app_key: key } }).then(loadProcessesAndWindows);
      }
    });

    // Analytics
    $("analytics-range").addEventListener("change", loadAnalytics);
    $("btn-refresh-analytics").addEventListener("click", loadAnalytics);

    // Media
    var mediaBtns = document.querySelectorAll("[data-media]");
    for (var m = 0; m < mediaBtns.length; m += 1) {
      mediaBtns[m].addEventListener("click", function () {
        var act = this.getAttribute("data-media");
        api.request("/api/media/action", { method: "POST", json: { action: act } })
          .then(function (r) { setText("media-feedback", r.message); loadMediaStatus(); })
          .catch(function (e) { setText("media-feedback", e.message); });
      });
    }
    $("media-vol-slider").addEventListener("change", function () {
      var v = parseInt(this.value, 10);
      api.request("/api/media/action", { method: "POST", json: { action: "volume_set", volume_percent: v } })
        .then(function (r) { setText("media-feedback", r.message); loadMediaStatus(); });
    });
    $("btn-media-mute").addEventListener("click", function () {
      api.request("/api/media/action", { method: "POST", json: { action: "toggle_mute" } })
        .then(function (r) { setText("media-feedback", r.message); loadMediaStatus(); });
    });

    // Files
    $("files-root-select").addEventListener("change", function () {
      currentFileRoot = parseInt(this.value, 10) || 0;
      loadDirectory("");
    });
    $("files-refresh-btn").addEventListener("click", function () { loadDirectory(currentFilePath); });
    $("files-up-btn").addEventListener("click", function () {
      if (!currentFilePath) { return; }
      var parts = currentFilePath.split("/");
      parts.pop();
      loadDirectory(parts.join("/"));
    });
    $("files-upload-btn").addEventListener("click", function () {
      var input = $("files-upload-input");
      if (!input.files || !input.files.length) { return; }
      $("files-upload-bar").style.width = "0%";
      api.uploadFile(currentFileRoot, currentFilePath, input.files[0], function (pct) {
        $("files-upload-bar").style.width = pct + "%";
      }).then(function (res) {
        setText("files-status", "Uploaded: " + res.relative_path);
        input.value = "";
        loadDirectory(currentFilePath);
      }).catch(function (e) {
        setText("files-status", e.message);
      });
    });

    // System controls
    $("sys-lock-btn").addEventListener("click", function () {
      api.request("/api/system/action", { method: "POST", json: { action: "lock" } })
        .then(function (r) { setText("sys-feedback", r.message); })
        .catch(function (e) { setText("sys-feedback", e.message); });
    });
    $("sys-sleep-btn").addEventListener("click", function () {
      showConfirm("SLEEP WINDOWS", "Put the laptop to sleep now?", function () {
        api.request("/api/system/action", { method: "POST", json: { action: "sleep", confirm: true } })
          .then(function (r) { setText("sys-feedback", r.message); })
          .catch(function (e) { setText("sys-feedback", e.message); });
      });
    });
    $("sys-restart-btn").addEventListener("click", function () {
      showConfirm("RESTART WINDOWS", "Restart the laptop in 5 seconds?", function () {
        api.request("/api/system/action", { method: "POST", json: { action: "restart", confirm: true } })
          .then(function (r) { setText("sys-feedback", r.message); })
          .catch(function (e) { setText("sys-feedback", e.message); });
      });
    });
    $("sys-shutdown-btn").addEventListener("click", function () {
      showConfirm("SHUT DOWN WINDOWS", "Shut down the laptop in 5 seconds?", function () {
        api.request("/api/system/action", { method: "POST", json: { action: "shutdown", confirm: true } })
          .then(function (r) { setText("sys-feedback", r.message); })
          .catch(function (e) { setText("sys-feedback", e.message); });
      });
    });
    $("sys-bright-slider").addEventListener("change", function () {
      var val = parseInt(this.value, 10);
      api.request("/api/system/action", { method: "POST", json: { action: "brightness_set", value: val } })
        .then(function (r) { setText("sys-bright-tag", val + "%"); setText("sys-feedback", r.message); })
        .catch(function (e) { setText("sys-feedback", e.message); });
    });
    $("sys-power-apply").addEventListener("click", function () {
      var guid = $("sys-power-plan").value;
      api.request("/api/system/action", { method: "POST", json: { action: "power_plan_set", value: guid } })
        .then(function (r) { setText("sys-feedback", r.message); })
        .catch(function (e) { setText("sys-feedback", e.message); });
    });

    // Settings
    $("set-refresh-ms").addEventListener("change", function () {
      var ms = parseInt(this.value, 10) || 2000;
      api.setRefreshMs(ms);
      if (telemetryWs && telemetryWs.readyState === 1) {
        telemetryWs.send(JSON.stringify({ type: "set_interval", interval_ms: ms }));
      }
    });
    $("btn-unpair-local").addEventListener("click", function () {
      api.setToken("");
      showAuthScreen();
    });
    $("btn-load-sessions").addEventListener("click", function () {
      var allPerms = ["telemetry", "processes_read", "processes_control", "media", "remote_input", "system_controls", "files_read", "files_write", "admin"];
      api.request("/api/auth/sessions").then(function (list) {
        var el = $("settings-sessions-list");
        clearChildren(el);
        for (var i = 0; i < list.length; i += 1) {
          (function (s) {
            var btns = [];
            if (!s.revoked) {
              btns.push(makeBtn("FULL PERMS", "btn-primary", function () {
                api.request("/api/auth/sessions/" + s.device_id + "/permissions", {
                  method: "PUT",
                  json: { permissions: allPerms },
                }).then(function () {
                  $("btn-load-sessions").click();
                  loadSettingsView();
                });
              }));
              btns.push(makeBtn("REVOKE", "btn-danger", function () {
                api.request("/api/auth/sessions/" + s.device_id + "/revoke", { method: "POST" }).then(function () {
                  $("btn-load-sessions").click();
                });
              }));
            }
            el.appendChild(makeRow(s.device_name + (s.is_current ? " (THIS)" : ""), (s.revoked ? "REVOKED" : "ACTIVE") + " | " + (s.permissions || []).join(","), btns));
          })(list[i]);
        }
      }).catch(function () {});
    });
    $("btn-load-audit").addEventListener("click", function () {
      api.request("/api/auth/audit?limit=40").then(function (events) {
        var el = $("settings-audit-list");
        clearChildren(el);
        for (var i = 0; i < events.length; i += 1) {
          var ev = events[i];
          el.appendChild(makeRow(ev.action + " [" + ev.status + "]", ev.actor + " @ " + ev.ip_address + (ev.target ? " -> " + ev.target : ""), []));
        }
      }).catch(function () {});
    });
  }

  function pad2(n) {
    return n < 10 ? ("0" + n) : String(n);
  }

  function updateClockView() {
    var now = new Date();
    var days = ["SUNDAY", "MONDAY", "TUESDAY", "WEDNESDAY", "THURSDAY", "FRIDAY", "SATURDAY"];
    var months = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"];
    var h24 = now.getHours();
    var ampm = h24 >= 12 ? "PM" : "AM";
    var h12 = h24 % 12;
    if (h12 === 0) { h12 = 12; }
    setText("clock-day", days[now.getDay()]);
    setText("clock-hms", pad2(h12) + ":" + pad2(now.getMinutes()) + ":" + pad2(now.getSeconds()));
    setText("clock-ampm", ampm);
    setText("clock-date", pad2(now.getDate()) + " " + months[now.getMonth()] + " " + now.getFullYear());
  }

  function startClock() {
    updateClockView();
    if (!clockTimer) {
      clockTimer = setInterval(updateClockView, 500);
    }
  }

  function stopClock() {
    if (clockTimer) {
      clearInterval(clockTimer);
      clockTimer = null;
    }
  }

  function init() {
    bindEvents();
    if ("serviceWorker" in navigator && window.isSecureContext) {
      navigator.serviceWorker.register("/sw.js").catch(function () {});
    }
    if (!api.token) {
      showAuthScreen();
      return;
    }
    api.request("/api/auth/me").then(function () {
      showAppScreen();
      connectTelemetryWs();
    }).catch(function () {
      showAuthScreen();
    });
  }

  init();
})();
