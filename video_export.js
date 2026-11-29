function quantizeFrame(rgbaData, width, height, maxColors) {
  maxColors = maxColors || 256;
  var len = rgbaData.length;
  var colorMap = new Map();
  for (var i = 0; i < len; i += 4) {
    var rgb = (rgbaData[i] << 16) | (rgbaData[i+1] << 8) | rgbaData[i+2];
    colorMap.set(rgb, (colorMap.get(rgb) || 0) + 1);
  }
  var palette = Array.from(colorMap.keys());
  if (palette.length > maxColors) {
    palette.sort(function(a, b) { return colorMap.get(b) - colorMap.get(a); });
    palette = palette.slice(0, maxColors);
  }
  var targetLen = 2;
  while (targetLen < palette.length && targetLen < 256) targetLen <<= 1;
  while (palette.length < targetLen) palette.push(0);

  var paletteIndexMap = new Map();
  for (var i = 0; i < palette.length; i++) paletteIndexMap.set(palette[i], i);

  function getClosest(rgb) {
    if (paletteIndexMap.has(rgb)) return paletteIndexMap.get(rgb);
    var r = (rgb >> 16) & 0xff, g = (rgb >> 8) & 0xff, b = rgb & 0xff;
    var minD = Infinity, best = 0;
    for (var i = 0; i < targetLen; i++) {
      var pr = (palette[i] >> 16) & 0xff, pg = (palette[i] >> 8) & 0xff, pb = palette[i] & 0xff;
      var d = (r - pr)*(r - pr) + (g - pg)*(g - pg) + (b - pb)*(b - pb);
      if (d < minD) { minD = d; best = i; }
    }
    paletteIndexMap.set(rgb, best);
    return best;
  }
  var numPixels = len / 4;
  var indexed = new Uint8Array(numPixels);
  for (var i = 0, p = 0; i < len; i += 4, p++) {
    var rgb = (rgbaData[i] << 16) | (rgbaData[i+1] << 8) | rgbaData[i+2];
    indexed[p] = getClosest(rgb);
  }
  return { palette: palette, indexed: indexed };
}

function buildShinyPlotlyTraces(targetMonthIdx, msg) {
  var xCol = msg.x_metric;
  var yCol = msg.y_metric;
  var logX = !!msg.x_log;
  var logY = !!msg.y_log;
  var records = msg.records || [];
  var allFamilies = msg.all_families || [];
  var activeFamilies = msg.active_families || allFamilies;
  var familyColors = msg.family_colors || {};
  var familyLegendLabels = msg.family_legend_labels || {};
  var familyDevelopers = msg.family_developers || {
    "GPT": "OpenAI",
    "Claude": "Anthropic",
    "Gemini": "Google",
    "Llama": "Meta",
    "Mistral": "Mistral AI",
    "Qwen": "Alibaba",
    "DeepSeek": "DeepSeek",
    "Grok": "xAI"
  };

  function getFamilyLegendName(fName) {
    if (familyLegendLabels && familyLegendLabels[fName]) {
      return familyLegendLabels[fName];
    }
    var dev = familyDevelopers[fName];
    return dev ? (fName + " (" + dev + ")") : fName;
  }

  var initMilestones = msg.initial_milestones || [];
  var trailStyle = msg.trail_style || "comet";
  var cometLen = msg.comet_len || 12;
  var showLabels = !!msg.show_labels;
  var bubbleScale = msg.bubble_scale || 24;
  var sizeMetric = msg.size_metric || "params_b";

  var curMonthData = records.filter(function(d) { return d.month_idx === targetMonthIdx; });
  var histData = records.filter(function(d) { return d.month_idx <= targetMonthIdx; });

  var traces = [];

  // Slots 0..7: Trajectory Line Trails
  for (var f = 0; f < allFamilies.length; f++) {
    var fam = allFamilies[f];
    var col = familyColors[fam] || "#2563EB";
    var initM = initMilestones.find(function(d) { return d.family === fam; });
    var initX = (initM && typeof initM[xCol] === "number") ? initM[xCol] : 1;
    var initY = (initM && typeof initM[yCol] === "number") ? initM[yCol] : 1;
    if (logX && initX <= 0) initX = 0.1;
    if (logY && initY <= 0) initY = 0.1;

    var isFamActive = activeFamilies.includes(fam);
    var famHist = isFamActive ? histData.filter(function(d) { return d.family === fam && typeof d[xCol] === "number" && typeof d[yCol] === "number"; }) : [];

    if (trailStyle === "off" || !isFamActive || famHist.length < 2) {
      traces.push({
        x: [initX, initX],
        y: [initY, initY],
        type: "scatter",
        mode: "lines+markers",
        line: { color: col, width: 0, dash: "solid" },
        marker: { size: [0.001, 0.001], color: col, opacity: [0, 0] },
        opacity: 0,
        showlegend: false,
        hoverinfo: "none"
      });
    } else if (trailStyle === "full") {
      var xPts = famHist.map(function(d) { var v = d[xCol]; return (logX && v <= 0) ? 0.1 : v; });
      var yPts = famHist.map(function(d) { var v = d[yCol]; return (logY && v <= 0) ? 0.1 : v; });
      traces.push({
        x: xPts,
        y: yPts,
        type: "scatter",
        mode: "lines+markers",
        line: { color: col, width: 1.6, dash: "solid" },
        marker: {
          size: new Array(xPts.length).fill(0.001),
          color: col,
          opacity: new Array(xPts.length).fill(0)
        },
        opacity: 0.35,
        showlegend: false,
        hoverinfo: "none"
      });
    } else {
      var cometSlice = famHist.slice(-cometLen);
      if (cometSlice.length < 2) {
        traces.push({
          x: [initX, initX],
          y: [initY, initY],
          type: "scatter",
          mode: "lines+markers",
          line: { color: col, width: 0, dash: "solid" },
          marker: { size: [0.001, 0.001], color: col, opacity: [0, 0] },
          opacity: 0,
          showlegend: false,
          hoverinfo: "none"
        });
      } else {
        var xPts = cometSlice.map(function(d) { var v = d[xCol]; return (logX && v <= 0) ? 0.1 : v; });
        var yPts = cometSlice.map(function(d) { var v = d[yCol]; return (logY && v <= 0) ? 0.1 : v; });
        var K = cometSlice.length;
        var markerSizes = cometSlice.map(function(_, i) { return (K <= 1 ? 3 : (2.5 + 5.0 * (i / (K - 1)))); });
        var markerOpacities = cometSlice.map(function(_, i) { return (K <= 1 ? 0.1 : (0.08 + 0.77 * Math.pow(i / (K - 1), 1.5))); });
        traces.push({
          x: xPts,
          y: yPts,
          type: "scatter",
          mode: "lines+markers",
          line: { color: col, width: 2.0, dash: "solid" },
          marker: { size: markerSizes, color: col, opacity: markerOpacities },
          opacity: 0.85,
          showlegend: false,
          hoverinfo: "none"
        });
      }
    }
  }

  // Slots 8..15: Active Month Bubbles
  for (var f = 0; f < allFamilies.length; f++) {
    var fam = allFamilies[f];
    var col = familyColors[fam] || "#2563EB";
    var initM = initMilestones.find(function(d) { return d.family === fam; });
    var initX = (initM && typeof initM[xCol] === "number") ? initM[xCol] : 1;
    var initY = (initM && typeof initM[yCol] === "number") ? initM[yCol] : 1;
    if (logX && initX <= 0) initX = 0.1;
    if (logY && initY <= 0) initY = 0.1;

    var isFamActive = activeFamilies.includes(fam);
    var famRow = isFamActive ? curMonthData.find(function(d) { return d.family === fam; }) : null;

    if (famRow && typeof famRow[xCol] === "number" && typeof famRow[yCol] === "number") {
      var isClosed = famRow.access === "Closed";
      var xVal = famRow[xCol];
      var yVal = famRow[yCol];
      if (logX && xVal <= 0) xVal = 0.1;
      if (logY && yVal <= 0) yVal = 0.1;

      var bSize = bubbleScale;
      if (sizeMetric === "params_b") {
        bSize = Math.max(14, Math.min(48, (famRow.params_b / 1000) * (bubbleScale * 1.2) + 12));
      } else if (sizeMetric === "active_params_b") {
        bSize = Math.max(14, Math.min(48, (famRow.active_params_b / 400) * (bubbleScale * 1.2) + 12));
      } else if (sizeMetric === "context_k") {
        bSize = Math.max(12, Math.min(50, (Math.log10(famRow.context_k) / Math.log10(4000)) * (bubbleScale * 1.2) + 10));
      } else if (sizeMetric === "cost_per_m") {
        bSize = Math.max(12, Math.min(45, (famRow.cost_per_m / 45) * (bubbleScale * 1.1) + 12));
      }

      traces.push({
        x: [xVal],
        y: [yVal],
        type: "scatter",
        mode: showLabels ? "markers+text" : "markers",
        name: getFamilyLegendName(fam),
        text: [fam + " (" + famRow.model_version + ")"],
        textposition: "top right",
        textfont: { size: 11, color: "#1E293B", family: "sans-serif" },
        opacity: 1,
        marker: {
          size: [bSize],
          color: isClosed ? col : "white",
          symbol: "circle",
          opacity: 0.9,
          line: { width: isClosed ? 1.5 : 3.2, color: col }
        },
        showlegend: true
      });
    } else {
      traces.push({
        x: [initX],
        y: [initY],
        type: "scatter",
        mode: showLabels ? "markers+text" : "markers",
        name: getFamilyLegendName(fam),
        text: [fam + " (" + (initM ? initM.model_version : "") + ")"],
        textposition: "top right",
        textfont: { size: 11, color: "#1E293B", family: "sans-serif" },
        hoverinfo: "none",
        opacity: 0,
        marker: { size: [0.001], color: col, symbol: "circle", opacity: 0, line: { width: 0, color: col } },
        showlegend: true
      });
    }
  }

  return traces;
}

function buildShinyPlotlyLayout(targetMonthStr, msg, transitionDur) {
  var xCol = msg.x_metric;
  var yCol = msg.y_metric;
  var xMeta = (msg.metric_defs && msg.metric_defs[xCol]) ? msg.metric_defs[xCol] : null;
  var yMeta = (msg.metric_defs && msg.metric_defs[yCol]) ? msg.metric_defs[yCol] : null;
  var xTitle = (xMeta && xMeta.label) ? xMeta.label : xCol;
  var yTitle = (yMeta && yMeta.label) ? yMeta.label : yCol;
  var dur = (typeof transitionDur === "number") ? transitionDur : 0;
  var parts = (msg.res || "1280x720").split("x");
  var W = parseInt(parts[0]) || 1280;
  var rMargin = Math.max(185, Math.round(W * 0.12));

  return {
    uirevision: "constant",
    annotations: [
      {
        x: 0.5,
        y: 0.5,
        xref: "paper",
        yref: "paper",
        text: targetMonthStr.toUpperCase(),
        font: { size: 85, color: "rgba(226, 232, 240, 0.7)", family: "sans-serif" },
        showarrow: false
      }
    ],
    xaxis: {
      title: { text: "<b>" + xTitle + "</b>", font: { size: 13, color: "#1E293B" } },
      type: msg.x_log ? "log" : "linear",
      range: msg.x_range || null,
      gridcolor: "#F1F5F9",
      zerolinecolor: "#E2E8F0"
    },
    yaxis: {
      title: { text: "<b>" + yTitle + "</b>", font: { size: 13, color: "#1E293B" } },
      type: msg.y_log ? "log" : "linear",
      range: msg.y_range || null,
      gridcolor: "#F1F5F9",
      zerolinecolor: "#E2E8F0"
    },
    plot_bgcolor: "#FAFAF9",
    paper_bgcolor: "#FAFAF9",
    legend: {
      title: { text: "<b>Model Family</b>" },
      orientation: "v",
      x: 1.02,
      y: 0.95
    },
    transition: {
      duration: dur
    },
    margin: { t: 20, r: rMargin, b: 60, l: 75 }
  };
}

function getBestVideoMimeType(preferredFormat) {
  var mp4Types = [
    "video/mp4;codecs=avc1.42E01E",
    "video/mp4;codecs=avc1",
    "video/mp4;codecs=h264",
    "video/mp4"
  ];
  var webmTypes = [
    "video/webm;codecs=vp8",
    "video/webm;codecs=vp9",
    "video/webm;codecs=h264",
    "video/webm"
  ];

  if (typeof MediaRecorder === "undefined") {
    return { mime: "", isNativeMp4: false };
  }

  if (preferredFormat === "mp4") {
    for (var i = 0; i < mp4Types.length; i++) {
      if (typeof MediaRecorder.isTypeSupported === "function" && MediaRecorder.isTypeSupported(mp4Types[i])) {
        return { mime: mp4Types[i], isNativeMp4: true };
      }
    }
    // MP4 not natively supported for recording in this browser. Find best supported WebM:
    for (var j = 0; j < webmTypes.length; j++) {
      if (typeof MediaRecorder.isTypeSupported === "function" && MediaRecorder.isTypeSupported(webmTypes[j])) {
        return { mime: webmTypes[j], isNativeMp4: false };
      }
    }
    return { mime: "", isNativeMp4: false };
  } else {
    // WebM requested
    for (var k = 0; k < webmTypes.length; k++) {
      if (typeof MediaRecorder.isTypeSupported === "function" && MediaRecorder.isTypeSupported(webmTypes[k])) {
        return { mime: webmTypes[k], isNativeMp4: false };
      }
    }
    return { mime: "", isNativeMp4: false };
  }
}

function base64ToBlob(base64, mimeType) {
  if (!base64 || typeof base64 !== "string") {
    throw new Error("Invalid base64 string provided");
  }
  var clean = base64;
  var marker = ";base64,";
  var markerIdx = clean.indexOf(marker);
  if (markerIdx !== -1) {
    clean = clean.substring(markerIdx + marker.length);
  } else {
    var commaIdx = clean.indexOf(",");
    if (commaIdx !== -1) clean = clean.substring(commaIdx + 1);
  }
  clean = clean.replace(/[\s\r\n]+/g, "");
  clean = clean.replace(/-/g, "+").replace(/_/g, "/");
  var pad = clean.length % 4;
  if (pad === 2) clean += "==";
  else if (pad === 3) clean += "=";

  var byteCharacters = atob(clean);
  var byteArrays = [];
  var sliceSize = 1024;
  for (var offset = 0; offset < byteCharacters.length; offset += sliceSize) {
    var slice = byteCharacters.slice(offset, offset + sliceSize);
    var byteNumbers = new Array(slice.length);
    for (var i = 0; i < slice.length; i++) {
      byteNumbers[i] = slice.charCodeAt(i);
    }
    byteArrays.push(new Uint8Array(byteNumbers));
  }
  return new Blob(byteArrays, { type: mimeType });
}

Shiny.addCustomMessageHandler("download_server_file", function(msg) {
  var pStatus = document.getElementById("shiny_export_status_text");
  var pBar = document.getElementById("shiny_export_progress_bar");
  var pPct = document.getElementById("shiny_export_percent_text");
  var btnStart = document.getElementById("shiny_btn_start_export");
  var btnCancel = document.getElementById("shiny_btn_cancel_export");

  try {
    if (msg.url) {
      // Direct HTTP download from Shiny server
      var a = document.createElement("a");
      a.href = msg.url;
      a.download = msg.filename || "llm_race_export.mp4";
      document.body.appendChild(a);
      a.click();
      setTimeout(function() {
        document.body.removeChild(a);
      }, 2000);
    } else if (msg.base64) {
      // Blob download from sanitized Base64
      var mime = msg.mimeType || "video/mp4";
      var blob = base64ToBlob(msg.base64, mime);
      var a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = msg.filename || "llm_race_export.mp4";
      document.body.appendChild(a);
      a.click();
      setTimeout(function() {
        document.body.removeChild(a);
        URL.revokeObjectURL(a.href);
      }, 2000);
    }

    if (pBar) {
      pBar.classList.remove("progress-bar-animated");
      pBar.style.width = "100%";
    }
    if (pPct) pPct.innerText = "100%";

    if (msg.success) {
      if (pStatus) pStatus.innerHTML = '<span class="text-success fw-bold">✓ MP4 video (H.264) exported successfully!</span>';
    } else {
      if (pStatus) pStatus.innerHTML = '<span class="text-warning fw-bold">⚠ ' + (msg.error || "Export completed.") + '</span>';
    }
  } catch (err) {
    console.error(err);
    if (pStatus) pStatus.innerHTML = '<span class="text-danger fw-bold">Download failed: ' + err.message + '</span>';
  } finally {
    if (btnStart) btnStart.disabled = false;
    if (btnCancel) btnCancel.style.display = "none";
  }
});

Shiny.addCustomMessageHandler("start_shiny_video_export", async function(msg) {
  var pBox = document.getElementById("shiny_export_progress_box");
  var pBar = document.getElementById("shiny_export_progress_bar");
  var pStatus = document.getElementById("shiny_export_status_text");
  var pPct = document.getElementById("shiny_export_percent_text");
  var btnStart = document.getElementById("shiny_btn_start_export");
  var btnCancel = document.getElementById("shiny_btn_cancel_export");

  if (pBox) pBox.style.display = "block";
  if (btnStart) btnStart.disabled = true;
  if (btnCancel) btnCancel.style.display = "inline-block";

  var isCancelled = false;
  var waitingForServerTranscode = false;

  if (btnCancel) {
    btnCancel.onclick = function() {
      isCancelled = true;
      if (pStatus) pStatus.innerText = "Cancelling export...";
    };
  }

  var parts = msg.res.split("x");
  var W = parseInt(parts[0]);
  var H = parseInt(parts[1]);
  var fmt = msg.fmt;
  var frameDelay = (msg.speed === "detailed") ? 180 : ((msg.speed === "fast") ? 60 : 100);

  var canvas = document.createElement("canvas");
  canvas.width = W; canvas.height = H;
  var ctx = canvas.getContext("2d");

  var plotEl = document.getElementById("rosling_plot");
  if (!plotEl) {
    alert("Plot element rosling_plot not found");
    if (btnStart) btnStart.disabled = false;
    return;
  }

  try {
    if (fmt === "gif") {
      var N = msg.max_months;
      var maxBuf = W * H * 4 * N + 65536;
      var buf = new Uint8Array(maxBuf);
      var gif = new GifWriter(buf, W, H, { loop: 0 });
      var delayHundredths = Math.max(4, Math.round(frameDelay / 10));

      for (var m = 1; m <= N; m++) {
        if (isCancelled) break;
        var pct = Math.round((m / N) * 100);
        if (pBar) pBar.style.width = pct + "%";
        if (pPct) pPct.innerText = pct + "%";
        var mStr = msg.month_strings[m - 1];
        if (pStatus) pStatus.innerText = "Encoding GIF frame " + m + " of " + N + " (" + mStr + ")...";

        var traces = buildShinyPlotlyTraces(m, msg);
        var layout = buildShinyPlotlyLayout(mStr, msg, 0);
        await Plotly.react(plotEl, traces, layout);
        await new Promise(r => setTimeout(r, 40));

        var imgUrl = await Plotly.toImage(plotEl, { format: "png", width: W, height: H });
        var img = new Image();
        await new Promise(res => { img.onload = res; img.src = imgUrl; });

        ctx.fillStyle = "#FAFAF9";
        ctx.fillRect(0, 0, W, H);
        ctx.drawImage(img, 0, 0, W, H);

        if (msg.header) {
          ctx.save();
          ctx.fillStyle = "rgba(15, 23, 42, 0.88)";
          ctx.beginPath();
          if (ctx.roundRect) ctx.roundRect(24, 18, Math.min(500, W * 0.45), 40, 8);
          else ctx.rect(24, 18, Math.min(500, W * 0.45), 40);
          ctx.fill();
          ctx.fillStyle = "#FFFFFF";
          ctx.font = "bold 13px sans-serif";
          ctx.fillText("The Great LLM Race  •  " + mStr, 38, 43);
          ctx.restore();
        }

        var imgData = ctx.getImageData(0, 0, W, H);
        var q = quantizeFrame(imgData.data, W, H, 256);
        gif.addFrame(0, 0, W, H, q.indexed, { palette: q.palette, delay: delayHundredths, disposal: 2 });
      }

      if (!isCancelled && msg.hold) {
        var finalData = ctx.getImageData(0, 0, W, H);
        var qf = quantizeFrame(finalData.data, W, H, 256);
        gif.addFrame(0, 0, W, H, qf.indexed, { palette: qf.palette, delay: 180, disposal: 2 });
      }

      if (!isCancelled) {
        if (pStatus) pStatus.innerText = "Packaging GIF file...";
        var actLen = gif.end();
        var blob = new Blob([buf.subarray(0, actLen)], { type: "image/gif" });
        var fname = "llm_race_" + msg.x_metric + "_vs_" + msg.y_metric + ".gif";
        var a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = fname;
        document.body.appendChild(a);
        a.click();
        setTimeout(function() { document.body.removeChild(a); URL.revokeObjectURL(a.href); }, 2000);
        if (pStatus) pStatus.innerHTML = '<span class="text-success fw-bold">✓ GIF exported successfully!</span>';
      }

    } else {
      // In Shiny mode, when MP4 is selected, record using the universally supported WebM canvas codec
      // and let server-side FFmpeg transcode it into universal, faststart H.264 MP4:
      var codecInfo = (fmt === "mp4" && window.Shiny) ? getBestVideoMimeType("webm") : getBestVideoMimeType(fmt);
      var stream = canvas.captureStream(25);
      var recorder;
      var recorderOpts = { videoBitsPerSecond: 2500000 };
      if (codecInfo.mime) {
        recorderOpts.mimeType = codecInfo.mime;
      }
      try {
        recorder = new MediaRecorder(stream, recorderOpts);
      } catch (e1) {
        console.warn("MediaRecorder creation with mimeType failed (" + codecInfo.mime + "), falling back to default:", e1);
        try {
          recorder = new MediaRecorder(stream, { videoBitsPerSecond: 2500000 });
        } catch (e2) {
          try {
            recorder = new MediaRecorder(stream);
          } catch (e3) {
            throw new Error("MediaRecorder is not supported in this browser: " + e3.message);
          }
        }
      }

      var chunks = [];
      recorder.ondataavailable = function(e) { if (e.data && e.data.size > 0) chunks.push(e.data); };
      recorder.start(100);

      var N = msg.max_months;
      for (var m = 1; m <= N; m++) {
        if (isCancelled) break;
        var pct = Math.round((m / N) * 100);
        if (pBar) pBar.style.width = pct + "%";
        if (pPct) pPct.innerText = pct + "%";
        var mStr = msg.month_strings[m - 1];
        if (pStatus) pStatus.innerText = "Capturing frame " + m + " of " + N + " (" + mStr + ")...";

        var traces = buildShinyPlotlyTraces(m, msg);
        var layout = buildShinyPlotlyLayout(mStr, msg, 0);
        await Plotly.react(plotEl, traces, layout);
        await new Promise(r => setTimeout(r, 40));

        var imgUrl = await Plotly.toImage(plotEl, { format: "png", width: W, height: H });
        var img = new Image();
        await new Promise(res => { img.onload = res; img.src = imgUrl; });

        ctx.fillStyle = "#FAFAF9";
        ctx.fillRect(0, 0, W, H);
        ctx.drawImage(img, 0, 0, W, H);

        if (msg.header) {
          ctx.save();
          ctx.fillStyle = "rgba(15, 23, 42, 0.88)";
          ctx.beginPath();
          if (ctx.roundRect) ctx.roundRect(24, 18, Math.min(500, W * 0.45), 40, 8);
          else ctx.rect(24, 18, Math.min(500, W * 0.45), 40);
          ctx.fill();
          ctx.fillStyle = "#FFFFFF";
          ctx.font = "bold 13px sans-serif";
          ctx.fillText("The Great LLM Race  •  " + mStr, 38, 43);
          ctx.restore();
        }

        await new Promise(r => setTimeout(r, frameDelay));
      }

      if (!isCancelled && msg.hold) {
        if (pStatus) pStatus.innerText = "Holding final frame...";
        for (var k = 0; k < 8; k++) {
          if (isCancelled) break;
          // Continually draw the final frame so canvas stream does not stall
          ctx.drawImage(img, 0, 0, W, H);
          if (msg.header) {
            ctx.save();
            ctx.fillStyle = "rgba(15, 23, 42, 0.88)";
            ctx.beginPath();
            if (ctx.roundRect) ctx.roundRect(24, 18, Math.min(500, W * 0.45), 40, 8);
            else ctx.rect(24, 18, Math.min(500, W * 0.45), 40);
            ctx.fill();
            ctx.fillStyle = "#FFFFFF";
            ctx.font = "bold 13px sans-serif";
            ctx.fillText("The Great LLM Race  •  " + msg.month_strings[N - 1], 38, 43);
            ctx.restore();
          }
          await new Promise(r => setTimeout(r, 200));
        }
      }

      if (pStatus) pStatus.innerText = "Finalizing video recording...";

      await new Promise(function(resolve) {
        var completed = false;
        function finish() {
          if (!completed) {
            completed = true;
            resolve();
          }
        }

        // Safety timeout to prevent any possible hang on MediaRecorder
        var timeoutId = setTimeout(function() {
          console.warn("MediaRecorder onstop timeout reached; forcing completion.");
          finish();
        }, 2500);

        recorder.onstop = function() {
          clearTimeout(timeoutId);
          finish();
        };

        recorder.onerror = function(err) {
          console.error("MediaRecorder onerror event:", err);
          clearTimeout(timeoutId);
          finish();
        };

        try {
          if (recorder.state === "inactive") {
            clearTimeout(timeoutId);
            finish();
          } else {
            recorder.stop();
          }
        } catch (e) {
          console.warn("Exception during recorder.stop():", e);
          clearTimeout(timeoutId);
          finish();
        }
      });

      // Stop canvas stream tracks cleanly
      try {
        stream.getTracks().forEach(function(track) { track.stop(); });
      } catch (e) {}

      if (!isCancelled) {
        var recordedMime = recorder.mimeType || codecInfo.mime || "video/webm";

        if (!chunks || chunks.length === 0) {
          throw new Error("No video frames recorded (chunks array is empty).");
        }

        var webmBlob = new Blob(chunks, { type: recordedMime });
        if (!webmBlob || webmBlob.size === 0) {
          throw new Error("Recorded video file is empty (0 bytes).");
        }

        if (fmt === "mp4") {
          // Transcode recorded video via Shiny server-side FFmpeg for universal H.264 compatibility:
          if (window.Shiny && typeof Shiny.setInputValue === "function") {
            waitingForServerTranscode = true;
            if (pStatus) pStatus.innerHTML = '<span class="text-primary fw-bold"><i class="fa-solid fa-gear fa-spin"></i> Transcoding to universal H.264 MP4 via FFmpeg...</span>';
            if (pBar) {
              pBar.classList.add("progress-bar-striped", "progress-bar-animated");
              pBar.style.width = "100%";
            }
            if (pPct) pPct.innerText = "Processing...";
            if (btnCancel) btnCancel.style.display = "none";

            var reader = new FileReader();
            reader.onload = function() {
              try {
                var arrayBuffer = reader.result;
                var bytes = new Uint8Array(arrayBuffer);
                var binary = "";
                var len = bytes.byteLength;
                var chunkSize = 32768;
                for (var i = 0; i < len; i += chunkSize) {
                  binary += String.fromCharCode.apply(null, bytes.subarray(i, Math.min(i + chunkSize, len)));
                }
                var base64data = btoa(binary);

                if (!base64data || base64data.length === 0) {
                  throw new Error("Base64 encoding resulted in empty payload (0 bytes converted).");
                }

                if (pStatus) {
                  pStatus.innerHTML = '<span class="text-primary fw-bold"><i class="fa-solid fa-gear fa-spin"></i> Transcoding to universal H.264 MP4 via FFmpeg...</span>';
                }

                Shiny.setInputValue("convert_webm_to_mp4", {
                  base64: base64data,
                  filename: "llm_race_" + msg.x_metric + "_vs_" + msg.y_metric + ".mp4",
                  x_metric: msg.x_metric,
                  y_metric: msg.y_metric
                }, { priority: "event" });
              } catch (err) {
                console.error("MP4 conversion preparation failed:", err);
                if (pStatus) pStatus.innerHTML = '<span class="text-danger fw-bold">⚠ Recording conversion failed: ' + err.message + '</span>';
                if (btnStart) btnStart.disabled = false;
              }
            };
            reader.onerror = function(e) {
              console.error("FileReader error:", e);
              if (pStatus) pStatus.innerHTML = '<span class="text-danger fw-bold">FileReader failed: ' + e + '</span>';
              if (btnStart) btnStart.disabled = false;
            };
            reader.readAsArrayBuffer(webmBlob);
            return;
          } else {
            // Standalone fallback without Shiny
            var blob = new Blob(chunks, { type: recordedMime });
            var fname = "llm_race_" + msg.x_metric + "_vs_" + msg.y_metric + ".webm";
            var a = document.createElement("a");
            a.href = URL.createObjectURL(blob);
            a.download = fname;
            document.body.appendChild(a);
            a.click();
            setTimeout(function() { document.body.removeChild(a); URL.revokeObjectURL(a.href); }, 2000);
            if (pStatus) pStatus.innerHTML = '<span class="text-warning fw-bold">⚠ Browser does not support native MP4 recording; exported high-quality WebM instead.</span>';
          }
        } else {
          var ext = "webm";
          var blob = new Blob(chunks, { type: recordedMime });
          var fname = "llm_race_" + msg.x_metric + "_vs_" + msg.y_metric + "." + ext;
          var a = document.createElement("a");
          a.href = URL.createObjectURL(blob);
          a.download = fname;
          document.body.appendChild(a);
          a.click();
          setTimeout(function() { document.body.removeChild(a); URL.revokeObjectURL(a.href); }, 2000);
          if (pStatus) pStatus.innerHTML = '<span class="text-success fw-bold">✓ WEBM video exported successfully!</span>';
        }
      }
    }
  } catch (err) {
    console.error(err);
    if (pStatus) pStatus.innerHTML = '<span class="text-danger fw-bold">Export failed: ' + err.message + '</span>';
  } finally {
    if (msg.current_month_idx) {
      Shiny.setInputValue("month_idx", msg.current_month_idx, { priority: "event" });
      var restoreTraces = buildShinyPlotlyTraces(msg.current_month_idx, msg);
      var restoreLayout = buildShinyPlotlyLayout(msg.month_strings[msg.current_month_idx - 1], msg, 260);
      await Plotly.react(plotEl, restoreTraces, restoreLayout);
    }
    if (!waitingForServerTranscode) {
      if (btnStart) btnStart.disabled = false;
      if (btnCancel) btnCancel.style.display = "none";
    }
  }
});
