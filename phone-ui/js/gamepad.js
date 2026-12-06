/* PlayStation DualShock / DualSense Multi-Touch + Gyro Controller (Android 8.1 ES6-safe) */
(function (global) {
  "use strict";

  var PS_PRESETS = {
    fps: {
      lstick: { up: "w", down: "s", left: "a", right: "d" },
      dpad: { up: "up", down: "down", left: "left", right: "right" },
      rstickMode: "mouse",
      map: {
        l2: { mouse: "right", hint: "AIM" },
        l1: { key: "q", hint: "Q" },
        r2: { mouse: "left", hint: "FIRE" },
        r1: { key: "e", hint: "E" },
        tri: { key: "f", hint: "F" },
        cir: { key: "ctrl", hint: "CTRL" },
        crs: { key: "space", hint: "JUMP" },
        sqr: { key: "r", hint: "RELOAD" },
        l3: { key: "shift", hint: "SPRINT" },
        r3: { key: "v", hint: "MELEE" },
        share: { key: "tab", hint: "TAB" },
        options: { key: "escape", hint: "ESC" },
        ps: { key: "win", hint: "WIN" }
      }
    },
    racing: {
      lstick: { up: "w", down: "s", left: "a", right: "d" },
      dpad: { up: "up", down: "down", left: "left", right: "right" },
      rstickMode: "mouse",
      map: {
        l2: { key: "s", hint: "BRAKE" },
        l1: { key: "q", hint: "SHIFT-" },
        r2: { key: "w", hint: "GAS" },
        r1: { key: "e", hint: "SHIFT+" },
        tri: { key: "c", hint: "CAM" },
        cir: { key: "shift", hint: "NITRO" },
        crs: { key: "space", hint: "DRIFT" },
        sqr: { key: "r", hint: "RESET" },
        l3: { key: "h", hint: "HORN" },
        r3: { key: "b", hint: "LOOK" },
        share: { key: "m", hint: "MAP" },
        options: { key: "escape", hint: "ESC" },
        ps: { key: "win", hint: "WIN" }
      }
    },
    retro: {
      lstick: { up: "up", down: "down", left: "left", right: "right" },
      dpad: { up: "up", down: "down", left: "left", right: "right" },
      rstickMode: "mouse",
      map: {
        l2: { key: "1", hint: "1" },
        l1: { key: "q", hint: "L1" },
        r2: { key: "2", hint: "2" },
        r1: { key: "e", hint: "R1" },
        tri: { key: "s", hint: "S" },
        cir: { key: "x", hint: "X" },
        crs: { key: "z", hint: "Z" },
        sqr: { key: "a", hint: "A" },
        l3: { key: "shift", hint: "L3" },
        r3: { key: "ctrl", hint: "R3" },
        share: { key: "shift", hint: "SEL" },
        options: { key: "enter", hint: "START" },
        ps: { key: "escape", hint: "ESC" }
      }
    }
  };

  function GameController(opts) {
    this.trackpad = opts.trackpad;
    this.isSessionActive = opts.isSessionActive;
    this.onStatus = opts.onStatus || function () {};
    this.onSensorStatus = opts.onSensorStatus || function () {};

    this.lStickEl = opts.lStickEl;
    this.lKnobEl = opts.lKnobEl;
    this.rStickEl = opts.rStickEl;
    this.rKnobEl = opts.rKnobEl;
    this.touchpadEl = opts.touchpadEl;

    this.presetName = "fps";
    this.gyroMode = "off";
    this.gyroSens = 1.6;
    this.invertY = false;

    this.heldStickKeys = {};
    this.heldTiltKeys = {};
    this.heldDpadKeys = {};
    this.heldButtons = {};

    this.lStickTouchId = null;
    this.rStickTouchId = null;
    this.rStickVec = { x: 0, y: 0 };
    this.rStickTimer = null;

    this.padTouchId = null;
    this.padLastX = 0;
    this.padLastY = 0;
    this.padStart = 0;
    this.padMoved = 0;

    this.sensorsStarted = false;
    this.hasRotationRate = false;
    this.lastMotionTs = 0;
    this.lastOrient = null;
    this.zeroOrient = { beta: 0, gamma: 0 };
    this.latestOrient = { alpha: 0, beta: 0, gamma: 0 };
    this.sensorWatchTimer = null;
    this.receivedSensorEvent = false;

    this._bindStick(this.lStickEl, this.lKnobEl, true);
    this._bindStick(this.rStickEl, this.rKnobEl, false);
    this._bindPsButtons();
    this._bindPsTouchpad();
    this.setPreset("fps");
  }

  GameController.prototype._sendKeyState = function (key, isDown) {
    this.trackpad.sendPayload({ type: "key", key: key, state: isDown ? "down" : "up" });
  };

  GameController.prototype._sendMouseState = function (button, isDown) {
    this.trackpad.sendPayload({ type: "mouse_state", button: button, state: isDown ? "down" : "up" });
  };

  GameController.prototype.setPreset = function (name) {
    this.releaseAll();
    this.presetName = PS_PRESETS[name] ? name : "fps";
    var map = PS_PRESETS[this.presetName].map;
    var els = document.querySelectorAll("[data-psbtn]");
    for (var i = 0; i < els.length; i += 1) {
      var id = els[i].getAttribute("data-psbtn");
      var hintEl = els[i].querySelector(".ps-hint");
      if (hintEl && map[id]) {
        hintEl.textContent = map[id].hint || "";
      }
    }
  };

  GameController.prototype._bindPsButtons = function () {
    var self = this;
    var btns = document.querySelectorAll("[data-psbtn]");
    for (var i = 0; i < btns.length; i += 1) {
      (function (btn) {
        var id = btn.getAttribute("data-psbtn");
        var press = function (ev) {
          if (ev) { ev.preventDefault(); }
          if (!self.isSessionActive()) {
            self.onStatus("Tap ENABLE CONTROL first.");
            return;
          }
          if (self.heldButtons[id]) { return; }
          var def = PS_PRESETS[self.presetName].map[id];
          if (!def) { return; }
          self.heldButtons[id] = def;
          btn.classList.add("pressed");
          if (def.mouse) {
            self._sendMouseState(def.mouse, true);
          } else if (def.key) {
            self._sendKeyState(def.key, true);
          }
        };
        var release = function (ev) {
          if (ev) { ev.preventDefault(); }
          var def = self.heldButtons[id];
          if (!def) { return; }
          delete self.heldButtons[id];
          btn.classList.remove("pressed");
          if (def.mouse) {
            self._sendMouseState(def.mouse, false);
          } else if (def.key) {
            self._sendKeyState(def.key, false);
          }
        };
        btn.addEventListener("touchstart", press, { passive: false });
        btn.addEventListener("touchend", release, { passive: false });
        btn.addEventListener("touchcancel", release, { passive: false });
        btn.addEventListener("mousedown", press);
        btn.addEventListener("mouseup", release);
        btn.addEventListener("mouseleave", release);
      })(btns[i]);
    }

    var dpadBtns = document.querySelectorAll("[data-dpad]");
    for (var d = 0; d < dpadBtns.length; d += 1) {
      (function (btn) {
        var dir = btn.getAttribute("data-dpad");
        var press = function (ev) {
          if (ev) { ev.preventDefault(); }
          if (!self.isSessionActive()) {
            self.onStatus("Tap ENABLE CONTROL first.");
            return;
          }
          var key = PS_PRESETS[self.presetName].dpad[dir];
          if (!key || self.heldDpadKeys[dir]) { return; }
          self.heldDpadKeys[dir] = key;
          btn.classList.add("pressed");
          self._sendKeyState(key, true);
        };
        var release = function (ev) {
          if (ev) { ev.preventDefault(); }
          var key = self.heldDpadKeys[dir];
          if (!key) { return; }
          delete self.heldDpadKeys[dir];
          btn.classList.remove("pressed");
          self._sendKeyState(key, false);
        };
        btn.addEventListener("touchstart", press, { passive: false });
        btn.addEventListener("touchend", release, { passive: false });
        btn.addEventListener("touchcancel", release, { passive: false });
        btn.addEventListener("mousedown", press);
        btn.addEventListener("mouseup", release);
        btn.addEventListener("mouseleave", release);
      })(dpadBtns[d]);
    }
  };

  GameController.prototype._bindPsTouchpad = function () {
    var self = this;
    var el = self.touchpadEl;
    if (!el) { return; }

    el.addEventListener("touchstart", function (ev) {
      ev.preventDefault();
      if (!ev.changedTouches || !ev.changedTouches.length) { return; }
      var t = ev.changedTouches[0];
      self.padTouchId = t.identifier;
      self.padLastX = t.clientX;
      self.padLastY = t.clientY;
      self.padStart = Date.now();
      self.padMoved = 0;
    }, { passive: false });

    el.addEventListener("touchmove", function (ev) {
      ev.preventDefault();
      if (self.padTouchId === null || !ev.touches) { return; }
      for (var i = 0; i < ev.touches.length; i += 1) {
        if (ev.touches[i].identifier === self.padTouchId) {
          var t = ev.touches[i];
          var dx = t.clientX - self.padLastX;
          var dy = t.clientY - self.padLastY;
          self.padLastX = t.clientX;
          self.padLastY = t.clientY;
          self.padMoved += Math.abs(dx) + Math.abs(dy);
          if (self.isSessionActive()) {
            self.trackpad._queueMove(dx * 1.8, dy * 1.8);
          }
          break;
        }
      }
    }, { passive: false });

    el.addEventListener("touchend", function (ev) {
      ev.preventDefault();
      if (self.padTouchId === null) { return; }
      if (Date.now() - self.padStart < 240 && self.padMoved < 10 && self.isSessionActive()) {
        self.trackpad.sendPayload({ type: "click", button: "left", double: false });
      }
      self.padTouchId = null;
    }, { passive: false });
  };

  GameController.prototype._syncKeyMap = function (targetMap, activeMap) {
    var k;
    for (k in activeMap) {
      if (activeMap.hasOwnProperty(k) && !targetMap[k]) {
        delete activeMap[k];
        this._sendKeyState(k, false);
      }
    }
    for (k in targetMap) {
      if (targetMap.hasOwnProperty(k) && !activeMap[k]) {
        activeMap[k] = true;
        this._sendKeyState(k, true);
      }
    }
  };

  GameController.prototype._startRStickLoop = function () {
    var self = this;
    if (self.rStickTimer) { return; }
    self.rStickTimer = setInterval(function () {
      if (!self.isSessionActive()) { return; }
      var vx = self.rStickVec.x;
      var vy = self.rStickVec.y;
      if (Math.abs(vx) > 0.14 || Math.abs(vy) > 0.14) {
        var speed = 13 * self.gyroSens;
        self.trackpad._queueMove(vx * speed, vy * speed * (self.invertY ? -1 : 1));
      }
    }, 16);
  };

  GameController.prototype._stopRStickLoop = function () {
    if (this.rStickTimer) {
      clearInterval(this.rStickTimer);
      this.rStickTimer = null;
    }
  };

  GameController.prototype._updateStickFromPoint = function (el, knob, isLeft, clientX, clientY) {
    if (!el || !knob) { return; }
    var rect = el.getBoundingClientRect();
    var cx = rect.left + rect.width / 2;
    var cy = rect.top + rect.height / 2;
    var maxR = Math.max(16, rect.width * 0.34);

    var dx = clientX - cx;
    var dy = clientY - cy;
    var dist = Math.sqrt(dx * dx + dy * dy);
    if (dist > maxR) {
      dx = (dx / dist) * maxR;
      dy = (dy / dist) * maxR;
    }
    knob.style.transform = "translate(" + Math.round(dx) + "px, " + Math.round(dy) + "px)";

    if (!this.isSessionActive()) { return; }
    var nx = dx / maxR;
    var ny = dy / maxR;
    if (isLeft) {
      var map = PS_PRESETS[this.presetName].lstick;
      var nextKeys = {};
      if (ny < -0.3) { nextKeys[map.up] = true; }
      if (ny > 0.3) { nextKeys[map.down] = true; }
      if (nx < -0.3) { nextKeys[map.left] = true; }
      if (nx > 0.3) { nextKeys[map.right] = true; }
      this._syncKeyMap(nextKeys, this.heldStickKeys);
    } else {
      this.rStickVec = { x: nx, y: ny };
      this._startRStickLoop();
    }
  };

  GameController.prototype._resetStick = function (isLeft) {
    if (isLeft) {
      this.lStickTouchId = null;
      if (this.lKnobEl) { this.lKnobEl.style.transform = "translate(0px, 0px)"; }
      this._syncKeyMap({}, this.heldStickKeys);
    } else {
      this.rStickTouchId = null;
      this.rStickVec = { x: 0, y: 0 };
      this._stopRStickLoop();
      if (this.rKnobEl) { this.rKnobEl.style.transform = "translate(0px, 0px)"; }
    }
  };

  GameController.prototype._bindStick = function (el, knob, isLeft) {
    var self = this;
    if (!el) { return; }

    el.addEventListener("touchstart", function (ev) {
      ev.preventDefault();
      if (!self.isSessionActive()) {
        self.onStatus("Tap ENABLE CONTROL first.");
      }
      var curId = isLeft ? self.lStickTouchId : self.rStickTouchId;
      if (curId === null && ev.changedTouches && ev.changedTouches.length > 0) {
        var t = ev.changedTouches[0];
        if (isLeft) { self.lStickTouchId = t.identifier; } else { self.rStickTouchId = t.identifier; }
        self._updateStickFromPoint(el, knob, isLeft, t.clientX, t.clientY);
      }
    }, { passive: false });

    el.addEventListener("touchmove", function (ev) {
      ev.preventDefault();
      var curId = isLeft ? self.lStickTouchId : self.rStickTouchId;
      if (curId === null || !ev.touches) { return; }
      for (var i = 0; i < ev.touches.length; i += 1) {
        if (ev.touches[i].identifier === curId) {
          self._updateStickFromPoint(el, knob, isLeft, ev.touches[i].clientX, ev.touches[i].clientY);
          break;
        }
      }
    }, { passive: false });

    var endStick = function (ev) {
      ev.preventDefault();
      var curId = isLeft ? self.lStickTouchId : self.rStickTouchId;
      if (curId === null || !ev.changedTouches) { return; }
      for (var i = 0; i < ev.changedTouches.length; i += 1) {
        if (ev.changedTouches[i].identifier === curId) {
          self._resetStick(isLeft);
          break;
        }
      }
    };
    el.addEventListener("touchend", endStick, { passive: false });
    el.addEventListener("touchcancel", endStick, { passive: false });

    // Mouse fallback for desktop browser preview
    var mouseDown = false;
    el.addEventListener("mousedown", function (ev) {
      mouseDown = true;
      self._updateStickFromPoint(el, knob, isLeft, ev.clientX, ev.clientY);
    });
    window.addEventListener("mousemove", function (ev) {
      if (mouseDown) {
        self._updateStickFromPoint(el, knob, isLeft, ev.clientX, ev.clientY);
      }
    });
    window.addEventListener("mouseup", function () {
      if (mouseDown) {
        mouseDown = false;
        self._resetStick(isLeft);
      }
    });
  };

  GameController.prototype._attachSensors = function () {
    var self = this;
    if (self.sensorsStarted) { return; }
    self.sensorsStarted = true;
    self.receivedSensorEvent = false;

    if (self.sensorWatchTimer) { clearTimeout(self.sensorWatchTimer); }
    self.sensorWatchTimer = setTimeout(function () {
      if (!self.receivedSensorEvent && self.gyroMode !== "off") {
        self.onSensorStatus("NO SENSOR DATA (try --tls HTTPS)");
      }
    }, 2000);

    window.addEventListener("devicemotion", function (ev) {
      if (self.gyroMode !== "aim" || !self.isSessionActive()) {
        self.lastMotionTs = Date.now();
        return;
      }
      var rr = ev.rotationRate;
      if (!rr || (rr.alpha === null && rr.beta === null && rr.gamma === null)) { return; }
      self.receivedSensorEvent = true;
      self.hasRotationRate = true;
      self.onSensorStatus("GYRO: LIVE");

      var now = Date.now();
      var dt = self.lastMotionTs ? Math.min(0.08, (now - self.lastMotionTs) / 1000) : 0.016;
      self.lastMotionTs = now;

      var isLandscape = window.innerWidth > window.innerHeight;
      var yawRate = isLandscape ? (rr.alpha || 0) : (rr.beta || 0);
      var pitchRate = isLandscape ? (rr.beta || 0) : (rr.alpha || 0);
      if (Math.abs(yawRate) < 1.5) { yawRate = 0; }
      if (Math.abs(pitchRate) < 1.5) { pitchRate = 0; }

      var dx = -yawRate * dt * self.gyroSens * 3.2;
      var dy = -pitchRate * dt * self.gyroSens * 3.2 * (self.invertY ? -1 : 1);
      if (Math.abs(dx) > 0.05 || Math.abs(dy) > 0.05) {
        self.trackpad._queueMove(dx, dy);
      }
    });

    window.addEventListener("deviceorientation", function (ev) {
      if (ev.alpha === null && ev.beta === null && ev.gamma === null) { return; }
      self.receivedSensorEvent = true;
      var alpha = ev.alpha || 0;
      var beta = ev.beta || 0;
      var gamma = ev.gamma || 0;
      self.latestOrient = { alpha: alpha, beta: beta, gamma: gamma };

      if (!self.isSessionActive() || self.gyroMode === "off") {
        self.lastOrient = self.latestOrient;
        return;
      }

      if (self.gyroMode === "aim") {
        if (self.hasRotationRate) {
          self.lastOrient = self.latestOrient;
          return;
        }
        self.onSensorStatus("GYRO: TILT AIM");
        if (self.lastOrient) {
          var dAlpha = alpha - self.lastOrient.alpha;
          if (dAlpha > 180) { dAlpha -= 360; }
          if (dAlpha < -180) { dAlpha += 360; }
          var dBeta = beta - self.lastOrient.beta;
          var dx = -dAlpha * self.gyroSens * 4.0;
          var dy = -dBeta * self.gyroSens * 4.0 * (self.invertY ? -1 : 1);
          if (Math.abs(dx) > 0.1 || Math.abs(dy) > 0.1) {
            self.trackpad._queueMove(dx, dy);
          }
        }
        self.lastOrient = self.latestOrient;
        return;
      }

      var isLandscape = window.innerWidth > window.innerHeight;
      var relSteer = isLandscape ? (beta - self.zeroOrient.beta) : (gamma - self.zeroOrient.gamma);
      var relPitch = isLandscape ? (gamma - self.zeroOrient.gamma) : (beta - self.zeroOrient.beta);
      var stickMap = PS_PRESETS[self.presetName].lstick;
      var target = {};
      if (relSteer < -10) { target[stickMap.left] = true; }
      if (relSteer > 10) { target[stickMap.right] = true; }
      if (self.gyroMode === "tilt_wasd") {
        if (relPitch < -12) { target[stickMap.up] = true; }
        if (relPitch > 12) { target[stickMap.down] = true; }
      }
      self.onSensorStatus("TILT: " + Math.round(relSteer) + "°");
      self._syncKeyMap(target, self.heldTiltKeys);
    });
  };

  GameController.prototype.setGyroMode = function (mode) {
    var self = this;
    self.gyroMode = mode || "off";
    self._syncKeyMap({}, self.heldTiltKeys);
    self.lastOrient = null;
    if (self.gyroMode === "off") {
      self.onSensorStatus("GYRO: OFF");
      return;
    }
    if (typeof DeviceMotionEvent !== "undefined" && typeof DeviceMotionEvent.requestPermission === "function") {
      DeviceMotionEvent.requestPermission().then(function (state) {
        if (state === "granted") {
          self._attachSensors();
          self.calibrate();
        } else {
          self.onSensorStatus("GYRO DENIED");
        }
      }).catch(function () { self._attachSensors(); });
    } else {
      self._attachSensors();
      self.calibrate();
    }
  };

  GameController.prototype.calibrate = function () {
    this.zeroOrient = {
      beta: this.latestOrient.beta || 0,
      gamma: this.latestOrient.gamma || 0
    };
    this.lastOrient = null;
    this.onStatus("Gyro zeroed.");
  };

  GameController.prototype.releaseAll = function () {
    this._resetStick(true);
    this._resetStick(false);
    this._syncKeyMap({}, this.heldTiltKeys);
    var id;
    for (id in this.heldButtons) {
      if (this.heldButtons.hasOwnProperty(id)) {
        var def = this.heldButtons[id];
        if (def.mouse) { this._sendMouseState(def.mouse, false); }
        else if (def.key) { this._sendKeyState(def.key, false); }
      }
    }
    this.heldButtons = {};
    for (id in this.heldDpadKeys) {
      if (this.heldDpadKeys.hasOwnProperty(id)) {
        this._sendKeyState(this.heldDpadKeys[id], false);
      }
    }
    this.heldDpadKeys = {};
    var pressed = document.querySelectorAll(".pressed");
    for (var i = 0; i < pressed.length; i += 1) {
      pressed[i].classList.remove("pressed");
    }
    if (this.trackpad && this.trackpad.ws && this.trackpad.ws.readyState === 1) {
      this.trackpad.ws.send(JSON.stringify({ type: "release_all" }));
    }
  };

  global.GameController = GameController;
})(window);
