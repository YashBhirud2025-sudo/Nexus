/* NEXUS API client (Android 8.1 ES6-safe: no optional chaining or nullish coalescing) */
(function (global) {
  "use strict";

  var TOKEN_KEY = "nexus_auth_token";
  var REFRESH_KEY = "nexus_refresh_ms";

  function NexusApi() {
    this.token = localStorage.getItem(TOKEN_KEY) || "";
    this.onUnauthorized = null;
  }

  NexusApi.prototype.setToken = function (token) {
    this.token = token || "";
    if (this.token) {
      localStorage.setItem(TOKEN_KEY, this.token);
    } else {
      localStorage.removeItem(TOKEN_KEY);
    }
  };

  NexusApi.prototype.getRefreshMs = function () {
    var raw = parseInt(localStorage.getItem(REFRESH_KEY) || "2000", 10);
    return isNaN(raw) ? 2000 : raw;
  };

  NexusApi.prototype.setRefreshMs = function (ms) {
    localStorage.setItem(REFRESH_KEY, String(ms));
  };

  NexusApi.prototype.request = function (path, options) {
    var self = this;
    var opts = options || {};
    var headers = Object.assign({}, opts.headers || {});
    if (self.token) {
      headers["Authorization"] = "Bearer " + self.token;
    }
    if (opts.json !== undefined) {
      headers["Content-Type"] = "application/json";
    }

    return fetch(path, {
      method: opts.method || "GET",
      headers: headers,
      body: opts.json !== undefined ? JSON.stringify(opts.json) : opts.body,
    }).then(function (res) {
      if (res.status === 401 && path !== "/api/auth/pair") {
        self.setToken("");
        if (typeof self.onUnauthorized === "function") {
          self.onUnauthorized();
        }
      }
      if (opts.rawBlob) {
        if (!res.ok) {
          return res.text().then(function (txt) {
            throw new Error(txt || "HTTP " + res.status);
          });
        }
        return res.blob();
      }
      return res.text().then(function (txt) {
        var data = null;
        try {
          data = txt ? JSON.parse(txt) : {};
        } catch (e) {
          data = { detail: txt };
        }
        if (!res.ok) {
          var msg = (data && data.detail) ? data.detail : ("HTTP " + res.status);
          throw new Error(msg);
        }
        return data;
      });
    });
  };

  NexusApi.prototype.wsUrl = function (wsPath) {
    var proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    return proto + "//" + window.location.host + wsPath + "?token=" + encodeURIComponent(this.token);
  };

  NexusApi.prototype.uploadFile = function (rootId, relPath, file, onProgress) {
    var self = this;
    return new Promise(function (resolve, reject) {
      var xhr = new XMLHttpRequest();
      var form = new FormData();
      form.append("root_id", String(rootId));
      form.append("path", relPath || "");
      form.append("file", file);

      xhr.open("POST", "/api/files/upload", true);
      if (self.token) {
        xhr.setRequestHeader("Authorization", "Bearer " + self.token);
      }
      xhr.upload.onprogress = function (ev) {
        if (ev.lengthComputable && typeof onProgress === "function") {
          onProgress(Math.round((ev.loaded / ev.total) * 100));
        }
      };
      xhr.onload = function () {
        var data = {};
        try {
          data = JSON.parse(xhr.responseText || "{}");
        } catch (e) {}
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve(data);
        } else {
          reject(new Error(data.detail || ("Upload failed (" + xhr.status + ")")));
        }
      };
      xhr.onerror = function () {
        reject(new Error("Network error during upload."));
      };
      xhr.send(form);
    });
  };

  global.NexusApi = NexusApi;
})(window);
