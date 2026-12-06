/* Low-latency Touchpad & WebSocket input controller (Android 8.1 ES6-safe) */
(function (global) {
  "use strict";

  function RemoteTrackpad(surfaceEl, api, getSensitivity, isSessionActive, onBlocked) {
    this.surface = surfaceEl;
    this.api = api;
    this.getSensitivity = getSensitivity;
    this.isSessionActive = isSessionActive;
    this.onBlocked = onBlocked || null;
    this.ws = null;
    this.lastX = null;
    this.lastY = null;
    this.startTime = 0;
    this.movedDistance = 0;
    this.maxFingers = 0;
    this.pendingDx = 0;
    this.pendingDy = 0;
    this.remX = 0;
    this.remY = 0;
    this.scrollRem = 0;
    this.rafId = null;
    this.httpInFlight = false;
    this._bindEvents();
  }

  RemoteTrackpad.prototype.connectWs = function () {
    var self = this;
    if (!self.api.token) {
      return;
    }
    if (self.ws && (self.ws.readyState === 0 || self.ws.readyState === 1)) {
      return;
    }
    try {
      var sock = new WebSocket(self.api.wsUrl("/ws/input"));
      sock.onclose = function () {
        if (self.ws === sock) {
          self.ws = null;
        }
        if (self.isSessionActive()) {
          setTimeout(function () {
            if (self.isSessionActive()) {
              self.connectWs();
            }
          }, 800);
        }
      };
      self.ws = sock;
    } catch (e) {
      self.ws = null;
    }
  };

  RemoteTrackpad.prototype.disconnectWs = function () {
    if (this.ws) {
      try {
        this.ws.close();
      } catch (e) {}
      this.ws = null;
    }
  };

  RemoteTrackpad.prototype.sendPayload = function (payload) {
    var self = this;
    if (!self.isSessionActive()) {
      if (typeof self.onBlocked === "function" && payload.type !== "move") {
        self.onBlocked("Tap ENABLE CONTROL first to use trackpad, keys, or tab shortcuts.");
      }
      return;
    }
    if (self.ws && self.ws.readyState === 1) {
      self.ws.send(JSON.stringify(payload));
      return;
    }
    if (payload.type === "move") {
      // Avoid flooding HTTP fetch requests if WS is still connecting
      if (self.ws && self.ws.readyState === 0) {
        return;
      }
      self.connectWs();
      if (self.httpInFlight) {
        return;
      }
      self.httpInFlight = true;
      self.api.request("/api/desktop/mouse/move", {
        method: "POST",
        json: { dx: payload.dx, dy: payload.dy },
      }).then(function () {
        self.httpInFlight = false;
      }).catch(function () {
        self.httpInFlight = false;
      });
    } else if (payload.type === "click") {
      self.api.request("/api/desktop/mouse/click", { method: "POST", json: { button: payload.button, double: !!payload.double } }).catch(function () {});
    } else if (payload.type === "scroll") {
      self.api.request("/api/desktop/mouse/scroll", { method: "POST", json: { dx: payload.dx || 0, dy: payload.dy || 0 } }).catch(function () {});
    } else if (payload.type === "key") {
      self.api.request("/api/desktop/keyboard", {
        method: "POST",
        json: { text: payload.text || null, key: payload.key || null, modifiers: payload.modifiers || [] },
      }).catch(function () {});
    }
  };

  RemoteTrackpad.prototype._flushMove = function () {
    this.rafId = null;
    var totalX = this.pendingDx + this.remX;
    var totalY = this.pendingDy + this.remY;
    var sendX = totalX < 0 ? Math.ceil(totalX) : Math.floor(totalX);
    var sendY = totalY < 0 ? Math.ceil(totalY) : Math.floor(totalY);
    this.remX = totalX - sendX;
    this.remY = totalY - sendY;
    this.pendingDx = 0;
    this.pendingDy = 0;

    if (sendX !== 0 || sendY !== 0) {
      this.sendPayload({ type: "move", dx: sendX, dy: sendY });
    }
  };

  RemoteTrackpad.prototype._queueMove = function (dx, dy) {
    var self = this;
    self.pendingDx += dx;
    self.pendingDy += dy;
    if (!self.rafId) {
      if (typeof window.requestAnimationFrame === "function") {
        self.rafId = window.requestAnimationFrame(function () {
          self._flushMove();
        });
      } else {
        self.rafId = setTimeout(function () {
          self._flushMove();
        }, 16);
      }
    }
  };

  RemoteTrackpad.prototype._bindEvents = function () {
    var self = this;
    var el = self.surface;
    if (!el) {
      return;
    }

    el.addEventListener("touchstart", function (ev) {
      ev.preventDefault();
      if (!ev.touches || ev.touches.length === 0) {
        return;
      }
      self.maxFingers = Math.max(self.maxFingers, ev.touches.length);
      if (ev.touches.length === 1) {
        self.lastX = ev.touches[0].clientX;
        self.lastY = ev.touches[0].clientY;
        self.startTime = Date.now();
        self.movedDistance = 0;
      }
      if (self.isSessionActive() && (!self.ws || self.ws.readyState > 1)) {
        self.connectWs();
      }
    }, { passive: false });

    el.addEventListener("touchmove", function (ev) {
      ev.preventDefault();
      if (!ev.touches || ev.touches.length === 0 || self.lastX === null) {
        return;
      }
      var touch = ev.touches[0];
      var dx = touch.clientX - self.lastX;
      var dy = touch.clientY - self.lastY;
      self.lastX = touch.clientX;
      self.lastY = touch.clientY;
      self.movedDistance += Math.abs(dx) + Math.abs(dy);

      if (ev.touches.length >= 2) {
        self.scrollRem += dy * 4;
        var wheel = self.scrollRem < 0 ? Math.ceil(self.scrollRem) : Math.floor(self.scrollRem);
        if (Math.abs(wheel) >= 12) {
          self.scrollRem -= wheel;
          self.sendPayload({ type: "scroll", dx: 0, dy: wheel });
        }
      } else {
        var sens = self.getSensitivity();
        self._queueMove(dx * sens, dy * sens);
      }
    }, { passive: false });

    el.addEventListener("touchend", function (ev) {
      ev.preventDefault();
      if (ev.touches && ev.touches.length > 0) {
        return;
      }
      var elapsed = Date.now() - self.startTime;
      if (elapsed < 260 && self.movedDistance < 12) {
        if (self.maxFingers >= 2) {
          self.sendPayload({ type: "click", button: "right", double: false });
        } else {
          self.sendPayload({ type: "click", button: "left", double: false });
        }
      }
      self.lastX = null;
      self.lastY = null;
      self.maxFingers = 0;
    }, { passive: false });

    // Mouse fallback for desktop testing
    var mouseDown = false;
    el.addEventListener("mousedown", function (ev) {
      mouseDown = true;
      self.lastX = ev.clientX;
      self.lastY = ev.clientY;
      self.startTime = Date.now();
      self.movedDistance = 0;
    });
    window.addEventListener("mousemove", function (ev) {
      if (!mouseDown || self.lastX === null) {
        return;
      }
      var dx = ev.clientX - self.lastX;
      var dy = ev.clientY - self.lastY;
      self.lastX = ev.clientX;
      self.lastY = ev.clientY;
      self.movedDistance += Math.abs(dx) + Math.abs(dy);
      var sens = self.getSensitivity();
      self._queueMove(dx * sens, dy * sens);
    });
    window.addEventListener("mouseup", function () {
      if (!mouseDown) {
        return;
      }
      mouseDown = false;
      if (Date.now() - self.startTime < 220 && self.movedDistance < 6) {
        self.sendPayload({ type: "click", button: "left", double: false });
      }
      self.lastX = null;
      self.lastY = null;
    });
  };

  global.RemoteTrackpad = RemoteTrackpad;
})(window);
