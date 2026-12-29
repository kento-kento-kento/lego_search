(() => {
  const video = document.getElementById("camera");
  const canvas = document.getElementById("overlay");
  const ctx = canvas.getContext("2d");
  const startButton = document.getElementById("startButton");
  const stopButton = document.getElementById("stopButton");
  const identifyButton = document.getElementById("identifyButton");
  const statusNode = document.getElementById("status");
  const targetStatusNode = document.getElementById("targetStatus");
  const frameCountNode = document.getElementById("frameCount");
  const regionCountNode = document.getElementById("regionCount");
  const latencyNode = document.getElementById("latency");
  const partIdInput = document.getElementById("partId");
  const tokenInput = document.getElementById("accessToken");

  let stream = null;
  let socket = null;
  let frameTimer = null;
  let frameId = 0;
  let isSending = false;
  let selectedTarget = null;
  const sampleIntervalMs = 300;
  const captureCanvas = document.createElement("canvas");
  const captureContext = captureCanvas.getContext("2d", { willReadFrequently: false });

  function setStatus(message) { statusNode.textContent = message; }

  function clearOverlay() {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    regionCountNode.textContent = "0";
  }

  async function connectSocket() {
    const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
    const token = encodeURIComponent(tokenInput.value.trim());
    const url = `${protocol}//${window.location.host}/ws?token=${token}`;
    socket = new WebSocket(url);
    socket.binaryType = "arraybuffer";
    await new Promise((resolve, reject) => {
      socket.addEventListener("open", resolve, { once: true });
      socket.addEventListener("error", () => reject(new Error("WebSocket接続に失敗しました")), { once: true });
      socket.addEventListener("close", (event) => {
        if (!event.wasClean) setStatus(`WebSocket切断（code=${event.code}）`);
      });
    });
    socket.addEventListener("message", handleServerMessage);
  }

  function handleServerMessage(event) {
    let data;
    try { data = JSON.parse(event.data); } catch { return; }
    if (data.type === "error") {
      setStatus(`サーバーエラー: ${data.message}`);
      return;
    }
    if (data.type === "target_recognition") {
      if (data.found && data.target) {
        selectedTarget = data.target;
        targetStatusNode.textContent =
          `認識成功：${data.target.name || data.target.part_id} / 部品ID ${data.target.part_id} / 追跡ID ${data.target.track_id} / 類似度 ${Number(data.target.score).toFixed(2)}`;
        identifyButton.disabled = false;
      } else {
        selectedTarget = null;
        targetStatusNode.textContent = data.message || "対象部品を認識できませんでした。";
      }
      setStatus(data.message || "対象部品の認識処理が終了しました。");
      return;
    }
    if (data.type !== "result") return;
    regionCountNode.textContent = String((data.regions || []).length);
    latencyNode.textContent = data.client_timestamp_ms
      ? `${Math.max(0, Date.now() - Number(data.client_timestamp_ms))} ms（往復目安）`
      : "-";
    if (data.target) {
      selectedTarget = data.target;
      const stateText = {
        visible: "画面内で追跡中",
        merged_region: "他の領域と結合（遮蔽の可能性）",
        temporarily_missing: "一時的に未検出（推定範囲を表示）",
        not_tracked: "追跡できていません",
      }[data.target.status] || data.target.status;
      targetStatusNode.textContent = `対象 ${data.target.part_id} / 追跡ID ${data.target.track_id}：${stateText}`;
    }
    drawRegions(data);
    setStatus(data.message || data.status || "処理中");
  }

  function drawBox(box, color, label, dashed = false) {
    if (!box) return;
    ctx.save();
    ctx.strokeStyle = color;
    ctx.fillStyle = color;
    ctx.lineWidth = Math.max(2, canvas.width / 360);
    ctx.setLineDash(dashed ? [Math.max(5, canvas.width / 100), Math.max(4, canvas.width / 140)] : []);
    ctx.strokeRect(box.x, box.y, box.w, box.h);
    ctx.setLineDash([]);
    ctx.font = `${Math.max(12, canvas.width / 48)}px sans-serif`;
    ctx.fillText(label, box.x, Math.max(16, box.y - 5));
    ctx.restore();
  }

  function drawRegions(data) {
    const width = Number(data.image_width || captureCanvas.width);
    const height = Number(data.image_height || captureCanvas.height);
    if (canvas.width !== width || canvas.height !== height) {
      canvas.width = width;
      canvas.height = height;
    }
    ctx.clearRect(0, 0, width, height);

    const target = data.target || selectedTarget;
    if (target) {
      if (target.status === "visible" && target.bbox) {
        drawBox(target.bbox, "#16803c",
          `対象 ${target.part_id} / ID ${target.track_id}`);
      } else if (target.prediction && target.prediction.search_bbox) {
        drawBox(target.prediction.search_bbox, "#1565c0",
          `対象の推定範囲 ${target.part_id} / ID ${target.track_id}`, true);
      } else if (target.status === "merged_region") {
        const merged = (data.regions || []).find(r =>
          (r.track_ids || []).includes(Number(target.track_id)) && r.tracking_status === "merged");
        if (merged) drawBox(merged, "#d32f2f", `対象を含む結合領域 / ID ${target.track_id}`);
      }
      return;
    }

    (data.regions || []).forEach((region, index) => {
      const color = region.tracking_status === "merged" ? "#d32f2f" : "#ff8c00";
      const label = region.tracking_status === "merged"
        ? `merged: ID ${(region.track_ids || []).join(", ")}`
        : `ID ${region.track_id ?? index + 1}`;
      drawBox(region, color, label);
    });
    (data.predictions || []).forEach(prediction => {
      drawBox(prediction.search_bbox, "#1565c0",
        `推定範囲 ID ${prediction.track_id}`, true);
    });
  }

  async function sendFrame() {
    if (isSending || !socket || socket.readyState !== WebSocket.OPEN || video.readyState < 2) return;
    if (socket.bufferedAmount > 1_000_000) return;
    isSending = true;
    try {
      const width = 640;
      const ratio = video.videoWidth / Math.max(1, video.videoHeight);
      const height = Math.round(width / ratio);
      captureCanvas.width = width;
      captureCanvas.height = height;
      captureContext.drawImage(video, 0, 0, width, height);

      const blob = await new Promise(resolve => captureCanvas.toBlob(resolve, "image/jpeg", 0.72));
      if (!blob || socket.readyState !== WebSocket.OPEN) return;
      const currentId = ++frameId;
      const sentAt = Date.now();
      socket.send(JSON.stringify({
        type: "frame_meta",
        frame_id: currentId,
        timestamp_ms: sentAt,
        target_part_id: partIdInput.value.trim(),
      }));
      socket.send(await blob.arrayBuffer());
      frameCountNode.textContent = String(currentId);
    } finally {
      isSending = false;
    }
  }

  function identifyTarget() {
    if (!socket || socket.readyState !== WebSocket.OPEN) {
      setStatus("先にカメラを開始してください。");
      return;
    }
    const partId = partIdInput.value.trim();
    if (!partId) {
      setStatus("対象部品IDを入力してください。");
      return;
    }
    selectedTarget = null;
    targetStatusNode.textContent = `部品ID ${partId} を認識中...`;
    identifyButton.disabled = true;
    socket.send(JSON.stringify({ type: "identify_target", target_part_id: partId }));
  }

  async function start() {
    startButton.disabled = true;
    try {
      if (!navigator.mediaDevices?.getUserMedia) {
        throw new Error("カメラAPIが利用できません。HTTPSで開いているか確認してください。");
      }
      stream = await navigator.mediaDevices.getUserMedia({
        audio: false,
        video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 }, height: { ideal: 720 } },
      });
      video.srcObject = stream;
      await video.play();
      await connectSocket();
      frameTimer = window.setInterval(sendFrame, sampleIntervalMs);
      stopButton.disabled = false;
      identifyButton.disabled = false;
      setStatus("カメラ・WebSocket接続済み。対象部品を置いて「対象部品を認識」を押してください。");
    } catch (error) {
      stop();
      setStatus(error?.message || String(error));
    } finally {
      startButton.disabled = false;
    }
  }

  function stop() {
    if (frameTimer !== null) window.clearInterval(frameTimer);
    frameTimer = null;
    if (socket) {
      socket.close();
      socket = null;
    }
    if (stream) {
      stream.getTracks().forEach(track => track.stop());
      stream = null;
    }
    video.srcObject = null;
    stopButton.disabled = true;
    identifyButton.disabled = true;
    selectedTarget = null;
    targetStatusNode.textContent = "対象部品は未指定です。";
    clearOverlay();
    setStatus("停止しました");
  }

  video.addEventListener("loadedmetadata", () => {
    if (video.videoWidth && video.videoHeight) {
      video.parentElement.style.aspectRatio = `${video.videoWidth} / ${video.videoHeight}`;
    }
  });

  startButton.addEventListener("click", start);
  stopButton.addEventListener("click", stop);
  identifyButton.addEventListener("click", identifyTarget);
  window.addEventListener("beforeunload", stop);
})();
