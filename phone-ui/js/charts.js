/* Lightweight Canvas time-series renderer for NEXUS Analytics */
(function (global) {
  "use strict";

  function drawTimeSeriesChart(canvas, seriesList, options) {
    if (!canvas || !canvas.getContext) {
      return;
    }
    var ctx = canvas.getContext("2d");
    var opts = options || {};
    var width = canvas.clientWidth || 300;
    var height = canvas.height || 140;
    if (canvas.width !== width) {
      canvas.width = width;
    }

    ctx.clearRect(0, 0, width, height);
    ctx.fillStyle = "#050908";
    ctx.fillRect(0, 0, width, height);

    var padLeft = 34;
    var padRight = 8;
    var padTop = 18;
    var padBottom = 14;
    var plotW = Math.max(10, width - padLeft - padRight);
    var plotH = Math.max(10, height - padTop - padBottom);

    var maxVal = opts.fixedMax || 100;
    if (!opts.fixedMax) {
      var computedMax = 1;
      for (var s = 0; s < seriesList.length; s += 1) {
        var vals = seriesList[s].values || [];
        for (var i = 0; i < vals.length; i += 1) {
          if (vals[i] !== null && vals[i] !== undefined && vals[i] > computedMax) {
            computedMax = vals[i];
          }
        }
      }
      maxVal = computedMax * 1.15;
    }

    // Horizontal grid lines
    ctx.strokeStyle = "#13261f";
    ctx.lineWidth = 1;
    ctx.fillStyle = "#7aa38e";
    ctx.font = "10px Consolas, monospace";
    for (var g = 0; g <= 4; g += 1) {
      var gy = padTop + (plotH * g) / 4;
      ctx.beginPath();
      ctx.moveTo(padLeft, gy);
      ctx.lineTo(padLeft + plotW, gy);
      ctx.stroke();

      var labelVal = Math.round(maxVal * (1 - g / 4));
      ctx.fillText(String(labelVal), 3, gy + 3);
    }

    // Draw each series and legend
    var legendX = padLeft;
    for (var idx = 0; idx < seriesList.length; idx += 1) {
      var ser = seriesList[idx];
      var color = ser.color || "#00ff88";

      ctx.fillStyle = color;
      ctx.fillRect(legendX, 5, 8, 8);
      ctx.fillStyle = "#dcfce7";
      ctx.fillText(ser.label || "", legendX + 12, 13);
      legendX += 78;

      var pts = ser.values || [];
      if (pts.length < 2) {
        continue;
      }
      ctx.strokeStyle = color;
      ctx.lineWidth = 1.6;
      ctx.beginPath();
      var started = false;
      for (var p = 0; p < pts.length; p += 1) {
        var v = pts[p];
        if (v === null || v === undefined) {
          started = false;
          continue;
        }
        var x = padLeft + (plotW * p) / Math.max(1, pts.length - 1);
        var clamped = Math.max(0, Math.min(maxVal, v));
        var y = padTop + plotH - (clamped / maxVal) * plotH;
        if (!started) {
          ctx.moveTo(x, y);
          started = true;
        } else {
          ctx.lineTo(x, y);
        }
      }
      ctx.stroke();
    }
  }

  global.NexusCharts = {
    drawTimeSeriesChart: drawTimeSeriesChart,
  };
})(window);
