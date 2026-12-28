(() => {
  const video = document.getElementById("camera");
  const canvas = document.getElementById("overlay");
  const ctx = canvas.getContext("2d");
  const startButton = document.getElementById("startButton");
  const stopButton = document.getElementById("stopButton");
  const statusNode = document.getElementById("status");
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
    if (data.type !== "result") return;
    regionCountNode.textContent = String((data.regions || []).length);
    latencyNode.textContent = data.client_timestamp_ms
      ? `${Math.max(0, Date.now() - Number(data.client_timestamp_ms))} ms（往復目安）`
      : "-";
    drawRegions(data);
    setStatus(data.message || data.status || "処理中");
  }

  function drawRegions(data) {
    const width = Number(data.image_width || captureCanvas.width);
    const height = Number(data.image_height || captureCanvas.height);
    if (canvas.width !== width || canvas.height !== height) {
      canvas.width = width;
      canvas.height = height;
    }
    ctx.clearRect(0, 0, width, height);
    ctx.lineWidth = Math.max(2, width / 400);
    ctx.font = `${Math.max(12, width / 48)}px sans-serif`;
    (data.regions || []).forEach((region, index) => {
      ctx.strokeStyle = region.tracking_status === "merged" ? "#d32f2f" : "#ff8c00";
      ctx.fillStyle = ctx.strokeStyle;
      ctx.strokeRect(region.x, region.y, region.w, region.h);
      const label = region.tracking_status === "merged"
        ? `merged: ID ${region.track_ids.join(", ")}`
        : `ID ${region.track_id ?? index + 1}`;
      ctx.fillText(label, region.x, Math.max(16, region.y - 5));
    });
  }

  async function sendFrame() {
    if (isSending || !socket || socket.readyState !== WebSocket.OPEN || video.readyState < 2) return;
    if (socket.bufferedAmount > 1_000_000) return; // avoid an ever-growing send queue
    isSending = true;
    try {
      const width = 640;
      const ratio = video.videoWidth / Math.max(1, video.videoHeight);
      const height = Math.round(width / ratio);
      captureCanvas.width = width;
      captureCanvas.height = height;
      captureContext.drawImage(video, 0, 0, width, height);

      const blob = await new Promise((resolve) => captureCanvas.toBlob(resolve, "image/jpeg", 0.72));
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
      setStatus("カメラ・WebSocket接続済み。領域分割プレビュー中です。");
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
      stream.getTracks().forEach((track) => track.stop());
      stream = null;
    }
    video.srcObject = null;
    stopButton.disabled = true;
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
  window.addEventListener("beforeunload", stop);
})();
