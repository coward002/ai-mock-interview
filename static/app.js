(() => {
  const $ = (id) => document.getElementById(id);

  // ===== Toast 通知系统 =====
  const toastContainer = document.createElement('div');
  toastContainer.className = 'toast-container';
  document.body.appendChild(toastContainer);

  function showToast(message, type = 'info', duration = 3000) {
    const toast = document.createElement('div');
    toast.className = `toast toast-${type}`;
    const icons = {
      success: '✓',
      error: '✕',
      warning: '⚠',
      info: 'ℹ'
    };
    toast.innerHTML = `
      <span class="toast-icon">${icons[type] || icons.info}</span>
      <span class="toast-message">${escapeHtml(message)}</span>
      <button class="toast-close" onclick="this.parentElement.remove()">✕</button>
    `;
    toastContainer.appendChild(toast);
    setTimeout(() => {
      toast.style.opacity = '0';
      toast.style.transform = 'translateX(100%)';
      setTimeout(() => toast.remove(), 300);
    }, duration);
  }

  // ===== 打字指示器 =====
  function showTypingIndicator() {
    const indicator = document.createElement('div');
    indicator.className = 'typing-indicator';
    indicator.id = 'typing-indicator';
    indicator.innerHTML = '<span></span><span></span><span></span>';
    elMessages.appendChild(indicator);
    elMessages.scrollTop = elMessages.scrollHeight;
  }

  function hideTypingIndicator() {
    const indicator = $('typing-indicator');
    if (indicator) indicator.remove();
  }

  // ===== 按钮加载状态 =====
  function setButtonLoading(btn, loading) {
    if (loading) {
      btn.dataset.originalText = btn.textContent;
      btn.classList.add('btn-loading');
      btn.disabled = true;
    } else {
      btn.classList.remove('btn-loading');
      btn.textContent = btn.dataset.originalText || btn.textContent;
      btn.disabled = false;
    }
  }

  const elRole = $("role");
  const elStart = $("start");
  const elSetup = $("setup");
  const elChat = $("chat-panel");
  const elMessages = $("messages");
  const elMessagesWrap = $("messages-wrap");
  const elAnswer = $("answer");
  const elSend = $("send");
  const elReset = $("reset");
  const elStatus = $("status");
  const elChatStatus = $("chat-status");
  const elBadge = $("role-badge");
  const elReport = $("report");
  const elReportPanel = $("report-panel");
  const elReportContent = $("report-content");
  const elHistoryList = $("history-list");
  const elHistoryDetail = $("history-detail");
  const elTtsOutputBar = $("tts-output-bar");
  const elTtsPause = $("tts-pause");
  const elTtsSkip = $("tts-skip");
  const elChartEmpty = $("chart-empty");
  const elTabText = $("tab-text");
  const elTabVoice = $("tab-voice");
  const elPanelText = $("panel-text");
  const elPanelVoice = $("panel-voice");
  const elModeHint = $("mode-hint");
  const elPttBtn = $("ptt-btn");
  const elCallLine = $("call-line");
  const elVoiceShowLog = $("voice-show-log");
  const elLogout = $("logout");

  /** 语音模式底部提示区：单行状态文案 */
  function setCallLineStatus(message) {
    if (!elCallLine) return;
    elCallLine.innerHTML = "";
    elCallLine.className = "call-line-wrap";
    const p = document.createElement("p");
    p.className = "call-line-status";
    p.textContent = message;
    elCallLine.appendChild(p);
  }

  let growthChart = null;
  const MODE_STORAGE_KEY = "interview_ui_mode";

  /** @type {"text"|"voice"} */
  let uiMode = "text";

  /** 用于检测「切入语音模式」时补播（用户点击 tab 仍算用户手势，可绕过异步后 TTS 被拦截） */
  let previousUiMode = null;

  /** 最近一次已完整播完的面试官话术（用于避免重复播报） */
  let speechSpokenForContent = null;

  /** 用户是否点了暂停（不依赖 speechSynthesis.paused，部分浏览器该属性不可靠） */
  let ttsUserPaused = false;

  /** 完全终止当前及队列中的朗读（新回复、发消息前调用） */
  function cancelTts() {
    ttsUserPaused = false;
    if (window.speechSynthesis) window.speechSynthesis.cancel();
    updateTtsControlUi();
  }

  function updateTtsControlUi() {
    const s = window.speechSynthesis;
    if (!elTtsPause || !s) return;
    if (!s.speaking) {
      ttsUserPaused = false;
      elTtsPause.textContent = "暂无播放";
      elTtsPause.disabled = true;
      return;
    }
    if (ttsUserPaused) {
      elTtsPause.textContent = "继续播放";
      elTtsPause.disabled = false;
    } else {
      elTtsPause.textContent = "暂停朗读";
      elTtsPause.disabled = false;
    }
  }

  function pauseOrResumeTts() {
    const s = window.speechSynthesis;
    if (!s || !s.speaking) return;
    if (ttsUserPaused) {
      s.resume();
      ttsUserPaused = false;
    } else {
      s.pause();
      ttsUserPaused = true;
    }
    updateTtsControlUi();
  }

  function pickZhVoice() {
    const synth = window.speechSynthesis;
    if (!synth) return null;
    const vs = synth.getVoices();
    return (
      vs.find((v) => v.lang.startsWith("zh")) ||
      vs.find((v) => /chinese|hui|yaoy/i.test(v.name)) ||
      vs[0] ||
      null
    );
  }

  function speakAssistant(text) {
    if (!window.speechSynthesis) return;
    if (uiMode !== "voice") return;
    const plain = String(text || "").trim();
    if (!plain) return;
    cancelTts();
    const synth = window.speechSynthesis;
    try {
      if (synth.paused) synth.resume();
    } catch {
      /* ignore */
    }

    const doSpeak = () => {
      const u = new SpeechSynthesisUtterance(plain);
      u.lang = "zh-CN";
      const voice = pickZhVoice();
      if (voice) u.voice = voice;
      u.rate = 1;
      u.pitch = 1;
      u.onend = () => {
        speechSpokenForContent = plain;
        updateTtsControlUi();
      };
      u.onerror = () => updateTtsControlUi();
      synth.speak(u);
      requestAnimationFrame(() => updateTtsControlUi());
    };

    if (typeof synth.getVoices === "function" && synth.getVoices().length === 0) {
      synth.addEventListener("voiceschanged", () => doSpeak(), { once: true });
    } else {
      doSpeak();
    }
  }

  if (window.speechSynthesis) {
    window.speechSynthesis.addEventListener("voiceschanged", () => {}, { once: true });
  }

  if (elTtsPause) {
    elTtsPause.addEventListener("click", () => pauseOrResumeTts());
  }
  if (elTtsSkip) {
    elTtsSkip.addEventListener("click", () => {
      cancelTts();
    });
  }

  /** @type {{ role: string, roleName: string, messages: {role: string, content: string, meta?: object}[] }} */
  let state = { role: "", roleName: "", messages: [] };

  function setStatus(text, isError = false) {
    elStatus.textContent = text || "";
    elStatus.classList.toggle("error", isError);
    if (elChatStatus) {
      elChatStatus.textContent = text || "";
      elChatStatus.classList.toggle("error", isError);
    }
  }

  function applyModeUi() {
    const isVoice = uiMode === "voice";
    const wasVoice = previousUiMode === "voice";
    if (!isVoice) cancelTts();
    if (elTtsOutputBar) elTtsOutputBar.classList.toggle("hidden", !isVoice);
    if (elPanelText) elPanelText.classList.toggle("hidden", isVoice);
    if (elPanelVoice) elPanelVoice.classList.toggle("hidden", !isVoice);
    if (elTabText) {
      elTabText.classList.toggle("active", !isVoice);
      elTabText.setAttribute("aria-selected", String(!isVoice));
    }
    if (elTabVoice) {
      elTabVoice.classList.toggle("active", isVoice);
      elTabVoice.setAttribute("aria-selected", String(isVoice));
    }
    if (elModeHint) {
      elModeHint.textContent = isVoice
        ? "语音：麦克风开始/结束录音，回复可朗读；可关闭完整记录以简化界面。"
        : "文字：输入后 Enter 发送。";
    }
    applyMessagesLayout();
    try {
      localStorage.setItem(MODE_STORAGE_KEY, uiMode);
    } catch {
      /* ignore */
    }
    if (!isVoice && elAnswer) elAnswer.focus();

    if (isVoice && !wasVoice && elChat && !elChat.classList.contains("hidden")) {
      const last = state.messages.filter((m) => m.role === "assistant").pop();
      if (last && last.content !== speechSpokenForContent) {
        speakAssistant(last.content);
      }
    }
    previousUiMode = uiMode;
  }

  function applyMessagesLayout() {
    if (!elMessagesWrap) return;
    elMessagesWrap.classList.remove("messages-hidden", "messages-compact");
    if (uiMode === "voice" && elVoiceShowLog && !elVoiceShowLog.checked) {
      elMessagesWrap.classList.add("messages-hidden");
    }
  }

  if (elVoiceShowLog) {
    elVoiceShowLog.addEventListener("change", applyMessagesLayout);
  }

  function setMode(mode) {
    uiMode = mode === "voice" ? "voice" : "text";
    applyModeUi();
  }

  try {
    const saved = localStorage.getItem(MODE_STORAGE_KEY);
    if (saved === "voice") uiMode = "voice";
  } catch {
    /* ignore */
  }

  if (elTabText) {
    elTabText.addEventListener("click", () => setMode("text"));
  }
  if (elTabVoice) {
    elTabVoice.addEventListener("click", () => setMode("voice"));
  }

  function setConnPill(ok) {
    const el = $("conn-pill");
    if (!el) return;
    el.textContent = ok ? "已连接" : "离线";
    el.classList.toggle("live-pill--warn", !ok);
  }

  async function fetchJson(url, options = {}) {
    const res = await fetch(url, {
      credentials: "include",
      ...options,
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
        ...(options.headers || {}),
      },
    });
    const text = await res.text();
    let data = null;
    try {
      data = text ? JSON.parse(text) : null;
    } catch {
      /* ignore */
    }
    if (!res.ok) {
      if (res.status === 401) {
        window.location.href = "/login";
        throw new Error("未登录或会话已过期");
      }
      const detail =
        data && data.detail !== undefined
          ? typeof data.detail === "string"
            ? data.detail
            : JSON.stringify(data.detail)
          : text || res.statusText;
      throw new Error(detail || `HTTP ${res.status}`);
    }
    return data;
  }

  async function loadRoles() {
    setStatus("正在加载岗位列表…");
    elStart.disabled = true;
    try {
      const roles = await fetchJson("/interview/roles");
      elRole.innerHTML = "";
      if (!roles.length) {
        elRole.innerHTML = "<option value=\"\">（暂无岗位数据）</option>";
        setStatus("请在 data/ 目录下配置题库 JSON。", true);
        setConnPill(true);
        return;
      }
      const opt0 = document.createElement("option");
      opt0.value = "";
      opt0.textContent = "请选择岗位";
      elRole.appendChild(opt0);
      for (const r of roles) {
        const o = document.createElement("option");
        o.value = r.role_id;
        o.textContent = `${r.role_name}（${r.role_id}）`;
        o.title = r.description || "";
        elRole.appendChild(o);
      }
      setStatus("");
      setConnPill(true);
    } catch (e) {
      setStatus(String(e.message || e), true);
      setConnPill(false);
    } finally {
      elStart.disabled = false;
    }
  }

  function updateVoiceLinePreview(userText, assistantText) {
    if (!elCallLine) return;
    elCallLine.innerHTML = "";
    elCallLine.className = "call-line-wrap";
    const defaultMsg = "点麦克风开始录音，再点一次结束并发送。";
    if (!userText && !assistantText) {
      const p = document.createElement("p");
      p.className = "call-line-status";
      p.textContent = defaultMsg;
      elCallLine.appendChild(p);
      return;
    }
    if (userText) {
      const p = document.createElement("p");
      p.className = "call-line-seg call-line-user";
      const strong = document.createElement("strong");
      strong.textContent = "你：";
      p.appendChild(strong);
      const u = userText.slice(0, 200) + (userText.length > 200 ? "…" : "");
      p.appendChild(document.createTextNode(u));
      elCallLine.appendChild(p);
    }
    if (assistantText) {
      const p = document.createElement("p");
      p.className = "call-line-seg call-line-ai";
      const strong = document.createElement("strong");
      strong.textContent = "面试官：";
      p.appendChild(strong);
      const a = assistantText.slice(0, 280) + (assistantText.length > 280 ? "…" : "");
      p.appendChild(document.createTextNode(a));
      elCallLine.appendChild(p);
    }
  }

  function appendBubble(role, content) {
    const wrap = document.createElement("div");
    wrap.className = `msg ${role === "user" ? "user" : "assistant"}`;
    const who = document.createElement("div");
    who.className = "who";
    who.textContent = role === "user" ? "你" : "面试官";
    const bubble = document.createElement("div");
    bubble.className = "bubble";
    bubble.textContent = content;
    wrap.appendChild(who);
    wrap.appendChild(bubble);
    elMessages.appendChild(wrap);
    elMessages.scrollTop = elMessages.scrollHeight;
  }

  function renderOpening() {
    elMessages.innerHTML = "";
    const last = state.messages.filter((m) => m.role === "assistant").pop();
    if (last) {
      appendBubble("assistant", last.content);
      updateVoiceLinePreview("", last.content);
    }
  }

  async function sendUserMessage(text, opts = {}) {
    const trimmed = String(text || "").trim();
    if (!trimmed) return;

    elSend.disabled = true;
    if (elAnswer) elAnswer.disabled = true;
    cancelTts();
    setStatus("思考中…");
    appendBubble("user", trimmed);
    const meta =
      opts.meta ||
      (uiMode === "text" ? { input_mode: "text" } : undefined);
    const userMsg = meta
      ? { role: "user", content: trimmed, meta }
      : { role: "user", content: trimmed };
    state.messages.push(userMsg);
    if (uiMode === "voice") {
      updateVoiceLinePreview(trimmed, "");
    }
    if (elAnswer) elAnswer.value = "";

    // 显示打字指示器
    showTypingIndicator();

    try {
      const data = await fetchJson("/chat", {
        method: "POST",
        body: JSON.stringify({
          messages: state.messages,
          temperature: 0.7,
          role_id: state.role || undefined,
        }),
      });
      hideTypingIndicator();
      const reply = (data && data.content) || "";
      state.messages.push({ role: "assistant", content: reply });
      appendBubble("assistant", reply);
      speakAssistant(reply);
      if (uiMode === "voice") {
        updateVoiceLinePreview(trimmed, reply);
      }
      setStatus("");
      showToast("收到回复", "success", 2000);
    } catch (e) {
      hideTypingIndicator();
      state.messages.pop();
      setStatus(String(e.message || e), true);
      showToast("发送失败: " + (e.message || e), "error");
    } finally {
      elSend.disabled = false;
      if (elAnswer) {
        elAnswer.disabled = false;
        if (uiMode === "text") elAnswer.focus();
      }
    }
  }

  elStart.addEventListener("click", async () => {
    const roleId = elRole.value;
    if (!roleId) {
      setStatus("请先选择一个岗位。", true);
      showToast("请先选择一个岗位", "warning");
      return;
    }
    elStart.disabled = true;
    setButtonLoading(elStart, true);
    setStatus("正在初始化会话…");
    try {
      const data = await fetchJson("/interview/start", {
        method: "POST",
        body: JSON.stringify({ role_id: roleId }),
      });
      state = {
        role: data.role_id,
        roleName: data.role_name,
        messages: [
          { role: "system", content: data.system_prompt },
          { role: "assistant", content: data.assistant_message },
        ],
      };
      elBadge.textContent = `当前岗位：${state.roleName}`;
      elSetup.classList.add("hidden");
      elChat.classList.remove("hidden");
      applyModeUi();
      renderOpening();
      const opening = state.messages.filter((m) => m.role === "assistant").pop();
      if (opening && uiMode === "voice") {
        const openingText = opening.content;
        speakAssistant(openingText);
        /* fetch 返回后已脱离「点击开始面试」的用户手势，部分浏览器会静默不播；短时若仍未在播则再试一次 */
        setTimeout(() => {
          if (uiMode !== "voice") return;
          const s = window.speechSynthesis;
          if (!s) return;
          if (speechSpokenForContent === openingText) return;
          if (s.speaking) return;
          speakAssistant(openingText);
        }, 450);
      }
      setStatus("");
      showToast("面试已开始，祝你好运！", "success");
      if (uiMode === "text" && elAnswer) elAnswer.focus();
    } catch (e) {
      setStatus(String(e.message || e), true);
      showToast("启动失败: " + (e.message || e), "error");
    } finally {
      setButtonLoading(elStart, false);
      elStart.disabled = false;
    }
  });

  elSend.addEventListener("click", async () => {
    const text = elAnswer ? elAnswer.value.trim() : "";
    await sendUserMessage(text);
  });

  if (elAnswer) {
    elAnswer.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" && !ev.shiftKey) {
        ev.preventDefault();
        elSend.click();
      }
    });
  }

  /**
   * 语音识别：使用 MediaRecorder 录音 + 服务端百炼 Qwen-ASR 识别
   * （Web Speech API 在中国大陆因网络问题无法使用）
   */
  let pttMediaRecorder = null;
  let pttAudioChunks = [];
  let pttFull = "";
  let pttSkipSendOnEnd = false;
  let pttStartMs = 0;
  let pttStream = null;

  function bindPtt() {
    if (!elPttBtn) return;

    // 检查是否支持录音
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      elPttBtn.disabled = true;
      elPttBtn.title = "当前浏览器不支持录音，请使用Chrome或Edge";
      if (elCallLine) setCallLineStatus("当前浏览器不支持录音功能。");
      return;
    }

    // 检查是否是安全上下文
    const isSecure = location.protocol === 'https:' || location.hostname === 'localhost' || location.hostname === '127.0.0.1';
    if (!isSecure) {
      elPttBtn.disabled = true;
      elPttBtn.title = "录音需要HTTPS或localhost环境";
      if (elCallLine) setCallLineStatus("录音需要HTTPS或localhost环境，请使用 http://localhost:8000/ui 访问。");
      return;
    }

    const micLabel = () => elPttBtn.querySelector(".mic-label");

    const resetMicUi = () => {
      elPttBtn.classList.remove("recording");
      elPttBtn.setAttribute("aria-pressed", "false");
      const ml = micLabel();
      if (ml) ml.textContent = "点击开始说话";
    };

    // 将 AudioBuffer 转换为 WAV 格式
    const audioBufferToWav = (buffer) => {
      const numChannels = buffer.numberOfChannels;
      const sampleRate = buffer.sampleRate;
      const format = 1; // PCM
      const bitDepth = 16;

      const bytesPerSample = bitDepth / 8;
      const blockAlign = numChannels * bytesPerSample;

      const dataLength = buffer.length * blockAlign;
      const bufferLength = 44 + dataLength;

      const arrayBuffer = new ArrayBuffer(bufferLength);
      const view = new DataView(arrayBuffer);

      // WAV header
      const writeString = (offset, string) => {
        for (let i = 0; i < string.length; i++) {
          view.setUint8(offset + i, string.charCodeAt(i));
        }
      };
      writeString(0, 'RIFF');
      view.setUint32(4, bufferLength - 8, true);
      writeString(8, 'WAVE');
      writeString(12, 'fmt ');
      view.setUint32(16, 16, true);
      view.setUint16(20, format, true);
      view.setUint16(22, numChannels, true);
      view.setUint32(24, sampleRate, true);
      view.setUint32(28, sampleRate * blockAlign, true);
      view.setUint16(32, blockAlign, true);
      view.setUint16(34, bitDepth, true);
      writeString(36, 'data');
      view.setUint32(40, dataLength, true);

      // 写入音频数据
      const offset = 44;
      const channelData = [];
      for (let i = 0; i < numChannels; i++) {
        channelData.push(buffer.getChannelData(i));
      }

      let pos = offset;
      for (let i = 0; i < buffer.length; i++) {
        for (let ch = 0; ch < numChannels; ch++) {
          const sample = Math.max(-1, Math.min(1, channelData[ch][i]));
          const intSample = sample < 0 ? sample * 0x8000 : sample * 0x7FFF;
          view.setInt16(pos, intSample, true);
          pos += 2;
        }
      }

      return new Blob([arrayBuffer], { type: 'audio/wav' });
    };

    const startRec = async () => {
      if (!state.messages.length) {
        setStatus("请先开始面试。", true);
        return;
      }
      cancelTts();
      pttFull = "";
      pttAudioChunks = [];
      pttSkipSendOnEnd = false;
      pttStartMs = typeof performance !== "undefined" ? performance.now() : Date.now();

      try {
        // 请求麦克风权限
        pttStream = await navigator.mediaDevices.getUserMedia({ audio: true });

        elPttBtn.classList.add("recording");
        elPttBtn.setAttribute("aria-pressed", "true");
        const ml = micLabel();
        if (ml) ml.textContent = "录音中…（再点结束）";
        if (elCallLine) setCallLineStatus("正在聆听，说完请再点一次麦克风。");

        // 创建 MediaRecorder - 优先使用 webm，后续转换为 wav
        const mimeType = MediaRecorder.isTypeSupported('audio/webm;codecs=opus')
          ? 'audio/webm;codecs=opus'
          : MediaRecorder.isTypeSupported('audio/webm')
          ? 'audio/webm'
          : 'audio/mp4';
        pttMediaRecorder = new MediaRecorder(pttStream, { mimeType });

        pttMediaRecorder.ondataavailable = (e) => {
          if (e.data.size > 0) {
            pttAudioChunks.push(e.data);
          }
        };

        pttMediaRecorder.onerror = (e) => {
          console.error("录音错误:", e);
          setStatus("录音出错，请重试。", true);
          stopRec();
        };

        pttMediaRecorder.start(100); // 每100ms收集一次数据
        console.log("录音已启动，格式:", mimeType);
      } catch (err) {
        console.error("启动录音失败:", err);
        resetMicUi();
        if (err.name === 'NotAllowedError' || err.name === 'PermissionDeniedError') {
          setStatus("请允许麦克风权限后重试。在浏览器地址栏左侧点击锁图标，允许麦克风访问。", true);
        } else if (err.name === 'NotFoundError') {
          setStatus("未检测到麦克风，请检查设备连接。", true);
        } else {
          setStatus("启动录音失败: " + (err.message || err), true);
        }
      }
    };

    const stopRec = async () => {
      if (!pttMediaRecorder) return;

      const recorder = pttMediaRecorder;
      const stream = pttStream;
      pttMediaRecorder = null;
      pttStream = null;

      return new Promise((resolve) => {
        recorder.onstop = async () => {
          resetMicUi();

          if (pttSkipSendOnEnd) {
            pttSkipSendOnEnd = false;
            resolve();
            return;
          }

          // 停止麦克风
          if (stream) {
            stream.getTracks().forEach(track => track.stop());
          }

          // 合并音频数据
          const webmBlob = new Blob(pttAudioChunks, { type: 'audio/webm' });

          if (webmBlob.size < 1000) {
            if (elCallLine) setCallLineStatus("录音时间太短，请重试。");
            resolve();
            return;
          }

          if (elCallLine) setCallLineStatus("正在处理音频…");
          setStatus("正在处理音频…");

          try {
            // 使用 AudioContext 将 webm 转换为 wav
            const audioContext = new (window.AudioContext || window.webkitAudioContext)();
            const arrayBuffer = await webmBlob.arrayBuffer();
            const audioBuffer = await audioContext.decodeAudioData(arrayBuffer);
            const wavBlob = audioBufferToWav(audioBuffer);
            audioContext.close();

            if (elCallLine) setCallLineStatus("正在识别语音…");
            setStatus("正在识别语音…");

            // 上传到服务端进行语音识别
            const formData = new FormData();
            formData.append('file', wavBlob, 'recording.wav');
            formData.append('language', 'zh');
            if (state.role) formData.append('role_id', state.role);

            const res = await fetch("/audio/analyze", {
              method: "POST",
              credentials: "include",
              body: formData,
            });

            if (res.status === 401) {
              window.location.href = "/login";
              resolve();
              return;
            }
            if (!res.ok) {
              const errText = await res.text();
              throw new Error(errText || `HTTP ${res.status}`);
            }

            const data = await res.json();
            const transcript = data.transcript || {};
            const text = transcript.text || "";
            pttFull = text;

            if (text.trim()) {
              const meta = { input_mode: "voice" };
              const endMs = typeof performance !== "undefined" ? performance.now() : Date.now();
              meta.speech_duration_sec = transcript.duration_sec || Math.max(0, (endMs - pttStartMs) / 1000);
              meta.transcript_char_count = text.length;
              if (transcript.confidence_avg) {
                meta.stt_confidence_avg = transcript.confidence_avg;
              }

              // 保存音频分析结果供报告使用
              meta.audio_analysis = data;

              if (elCallLine) updateVoiceLinePreview(text, "");
              setStatus("");
              await sendUserMessage(text, { meta });
            } else {
              if (elCallLine) setCallLineStatus("未识别到内容，请重试。");
              setStatus("未识别到内容，请重试。");
            }
          } catch (err) {
            console.error("语音识别失败:", err);
            setStatus("语音识别失败: " + (err.message || err), true);
            if (elCallLine) setCallLineStatus("语音识别失败，请重试或改用文字模式。");
          }

          resolve();
        };

        recorder.stop();
      });
    };

    elPttBtn.addEventListener("click", async () => {
      if (!state.messages.length) return;
      if (pttMediaRecorder) {
        await stopRec();
      } else {
        await startRec();
      }
    });
  }

  bindPtt();

  function scoreLabel(v) {
    return v === null || v === undefined || v === "" ? "—" : escapeHtml(String(v));
  }

  function renderReportHtml(data) {
    const s = data.scores || {};
    const overall = scoreLabel(s.overall);
    const tech = scoreLabel(s.technical);
    const comm = scoreLabel(s.communication);
    const logic = scoreLabel(s.logic);
    const struct = scoreLabel(s.structure);
    const roleFit = scoreLabel(s.role_fit);
    const strengths = Array.isArray(data.strengths) ? data.strengths : [];
    const improvements = Array.isArray(data.improvements) ? data.improvements : [];
    const tips = Array.isArray(data.practice_suggestions) ? data.practice_suggestions : [];
    const summary = data.summary || "";
    const ea = data.expression_analysis && typeof data.expression_analysis === "object" ? data.expression_analysis : {};
    const eaHi = Array.isArray(ea.highlights) ? ea.highlights : [];
    const eaIs = Array.isArray(ea.issues) ? ea.issues : [];
    const eaInt = typeof ea.interaction === "string" ? ea.interaction : "";
    const pp = data.personalized_plan && typeof data.personalized_plan === "object" ? data.personalized_plan : {};
    const ppFocus = Array.isArray(pp.focus_areas) ? pp.focus_areas : [];
    const ppNext = Array.isArray(pp.next_steps) ? pp.next_steps : [];
    const ppMock = Array.isArray(pp.mock_topics) ? pp.mock_topics : [];
    const meta =
      data.report_id || data.saved_at
        ? `<p class="report-meta">${
            data.report_id ? `已保存 · ID ${escapeHtml(String(data.report_id))}` : ""
          }${data.saved_at ? ` · ${escapeHtml(String(data.saved_at))}` : ""}</p>`
        : "";

    const li = (arr) => arr.map((t) => `<li>${escapeHtml(String(t))}</li>`).join("");
    const hasMm =
      typeof ea.multimodal_notes === "string" && ea.multimodal_notes.trim();
    const hasExprBlock = eaHi.length || eaIs.length || eaInt.trim() || hasMm;
    const hasPlanBlock = ppFocus.length || ppNext.length || ppMock.length;

    // 表达分析指标
    const em = data.expression_metrics || {};
    const speedScore = em.speed_score;
    const speedCpm = em.speed_cpm;
    const speedLevel = em.speed_level;
    const clarityScore = em.clarity_score;
    const clarityLevel = em.clarity_level;
    const confidenceScore = em.confidence_score;
    const confidenceLevel = em.confidence_level;
    const voiceRatio = em.voice_turn_ratio;
    const sttConf = em.stt_confidence_avg;
    const fillerCount = em.filler_count;
    const hedgeCount = em.hedge_count;
    const structCount = em.structure_signal_count;

    const hasMetrics = speedScore != null || clarityScore != null || confidenceScore != null;

    // 等级中文映射
    const levelMap = {
      slow: "偏慢", normal: "正常", fast: "偏快",
      excellent: "优秀", good: "良好", average: "一般", needs_improvement: "待提升",
      high: "较高"
    };

    // 生成指标卡片
    function metricCard(title, score, level, note, icon) {
      if (score == null) return "";
      const levelText = levelMap[level] || level || "";
      const levelClass = level === "excellent" || level === "high" || level === "normal" ? "metric-good" :
                         level === "good" || level === "average" ? "metric-average" : "metric-needs-improve";
      return `
        <div class="metric-card ${levelClass}">
          <div class="metric-icon">${icon}</div>
          <div class="metric-content">
            <div class="metric-title">${title}</div>
            <div class="metric-score">${score}<span class="metric-unit">分</span></div>
            <div class="metric-level">${levelText}</div>
            ${note ? `<div class="metric-note">${escapeHtml(note)}</div>` : ""}
          </div>
        </div>
      `;
    }

    const metricsHtml = hasMetrics ? `
      <h3>表达分析指标</h3>
      <div class="metrics-grid">
        ${metricCard("语速", speedScore, speedLevel, speedCpm ? `${speedCpm} 字/分钟` : null, "⚡")}
        ${metricCard("清晰度", clarityScore, clarityLevel, null, "🎯")}
        ${metricCard("自信度", confidenceScore, confidenceLevel, null, "💪")}
      </div>
      <div class="metrics-detail">
        ${voiceRatio != null ? `<span class="metric-tag">语音输入占比 ${Math.round(voiceRatio * 100)}%</span>` : ""}
        ${sttConf != null ? `<span class="metric-tag">识别置信度 ${(sttConf * 100).toFixed(1)}%</span>` : ""}
        ${fillerCount != null ? `<span class="metric-tag">填充词 ${fillerCount} 次</span>` : ""}
        ${hedgeCount != null ? `<span class="metric-tag">迟疑表述 ${hedgeCount} 次</span>` : ""}
        ${structCount != null ? `<span class="metric-tag">结构化信号 ${structCount} 次</span>` : ""}
      </div>
    ` : "";

    return `
      ${meta}
      <h3>综合得分（用于成长曲线）</h3>
      <div class="score-overall"><span class="score-overall-num">${overall}</span><span class="score-overall-hint">分</span></div>
      <h3>多维度得分</h3>
      <div class="score-row score-row--core">
        <span>技术 ${tech}</span>
        <span>表达 ${comm}</span>
        <span>逻辑 ${logic}</span>
      </div>
      <div class="score-row score-row--more">
        <span>结构化 ${struct}</span>
        <span>岗位匹配 ${roleFit}</span>
      </div>
      ${metricsHtml}
      ${
        hasExprBlock
          ? `<h3>表达与互动分析</h3>
      <div class="report-block report-block--expr">
        ${eaHi.length ? `<p class="report-subhead">表达亮点</p><ul>${li(eaHi)}</ul>` : ""}
        ${eaIs.length ? `<p class="report-subhead">可改进</p><ul>${li(eaIs)}</ul>` : ""}
        ${eaInt.trim() ? `<p class="report-interaction">${escapeHtml(eaInt.trim())}</p>` : ""}
        ${
          typeof ea.multimodal_notes === "string" && ea.multimodal_notes.trim()
            ? `<p class="report-subhead">语音与表达侧综合（文本统计 + STT 元数据）</p><p class="report-interaction">${escapeHtml(
                ea.multimodal_notes.trim()
              )}</p>`
            : ""
        }
      </div>`
          : ""
      }
      <h3>综合亮点</h3>
      <ul>${li(strengths)}</ul>
      <h3>综合可改进</h3>
      <ul>${li(improvements)}</ul>
      <h3>整体评价</h3>
      <div class="summary">${escapeHtml(summary)}</div>
      ${
        hasPlanBlock
          ? `<h3>个性化提升计划</h3>
      <div class="report-block report-block--plan">
        ${ppFocus.length ? `<p class="report-subhead">优先补强</p><ul>${li(ppFocus)}</ul>` : ""}
        ${ppNext.length ? `<p class="report-subhead">下一步行动</p><ul>${li(ppNext)}</ul>` : ""}
        ${ppMock.length ? `<p class="report-subhead">建议专题</p><ul>${li(ppMock)}</ul>` : ""}
      </div>`
          : ""
      }
      <h3>通用练习建议</h3>
      <ul>${li(tips)}</ul>
    `;
  }

  function escapeHtml(s) {
    return s
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  elReport.addEventListener("click", async () => {
    if (!state.role || !state.messages.length) {
      setStatus("请先完成面试对话。", true);
      showToast("请先完成面试对话", "warning");
      return;
    }
    const ua = state.messages.filter((m) => m.role === "user").length;
    if (ua < 1) {
      setStatus("请至少完成一轮作答后再生成报告。", true);
      showToast("请至少完成一轮作答", "warning");
      return;
    }
    elReport.disabled = true;
    setButtonLoading(elReport, true);
    setStatus("正在生成评估报告…");
    elReportContent.innerHTML = `
      <div class="skeleton skeleton-title"></div>
      <div class="skeleton skeleton-text" style="width:80%"></div>
      <div class="skeleton skeleton-text" style="width:60%"></div>
      <div class="skeleton skeleton-card"></div>
    `;
    try {
      const data = await fetchJson("/interview/report", {
        method: "POST",
        body: JSON.stringify({
          role_id: state.role,
          role_name: state.roleName,
          messages: state.messages,
        }),
      });
      elReportContent.innerHTML = renderReportHtml(data);
      elReportPanel.classList.remove("hidden");
      elReportPanel.scrollIntoView({ behavior: "smooth", block: "start" });
      setStatus("");
      showToast("评估报告已生成", "success");
      loadHistory();
      drawGrowthChart();
    } catch (e) {
      setStatus(String(e.message || e), true);
      elReportContent.innerHTML = "";
      showToast("生成报告失败: " + (e.message || e), "error");
    } finally {
      setButtonLoading(elReport, false);
      elReport.disabled = false;
    }
  });

  async function loadHistory() {
    if (!elHistoryList) return;
    try {
      const rows = await fetchJson("/interview/history?limit=30");
      elHistoryList.innerHTML = "";
      if (!rows.length) {
        elHistoryList.innerHTML = "<li>暂无记录</li>";
        return;
      }
      for (const row of rows) {
        const li = document.createElement("li");
        li.dataset.id = row.id;
        li.innerHTML = `<span>${escapeHtml(row.created_at || "")}</span>
          <span>${escapeHtml(row.role_name || row.role_id || "")}</span>
          <span>综${row.overall ?? "—"} 技${row.technical ?? "—"} 表${row.communication ?? "—"} 逻${row.logic ?? "—"}</span>
          <span class="hid">${escapeHtml(row.id)}</span>`;
        elHistoryList.appendChild(li);
      }
    } catch {
      elHistoryList.innerHTML = "<li>加载失败</li>";
    }
  }

  elHistoryList.addEventListener("click", (ev) => {
    const li = ev.target.closest("li[data-id]");
    if (!li) return;
    const id = li.dataset.id;
    fetchJson(`/interview/history/${id}`)
      .then((data) => {
        const r = data.report || {};
        elHistoryDetail.innerHTML = renderReportHtml({
          ...r,
          report_id: data.id,
          saved_at: data.created_at,
        });
        elHistoryDetail.classList.remove("hidden");
        elHistoryDetail.scrollIntoView({ behavior: "smooth", block: "start" });
      })
      .catch((e) => setStatus(String(e.message || e), true));
  });

  function drawGrowthChart() {
    const canvas = document.getElementById("growth-chart");
    if (!canvas || typeof Chart === "undefined") {
      if (elChartEmpty) elChartEmpty.textContent = "图表库加载中或不可用。";
      return;
    }
    fetchJson("/interview/stats/series")
      .then((data) => {
        const points = data.points || [];
        if (!points.length) {
          if (elChartEmpty)
            elChartEmpty.textContent = "暂无已保存报告，生成评估报告后将显示曲线。";
          if (growthChart) {
            growthChart.destroy();
            growthChart = null;
          }
          return;
        }
        if (elChartEmpty) elChartEmpty.textContent = "";
        const labels = points.map((p) =>
          String(p.created_at || "").replace("T", " ").slice(0, 16)
        );
        if (growthChart) growthChart.destroy();
        growthChart = new Chart(canvas.getContext("2d"), {
          type: "line",
          data: {
            labels,
            datasets: [
              {
                label: "综合",
                data: points.map((p) => p.overall),
                borderColor: "#0a4d4d",
                backgroundColor: "rgba(13, 110, 110, 0.08)",
                borderWidth: 2.5,
                tension: 0.2,
              },
              {
                label: "技术",
                data: points.map((p) => p.technical),
                borderColor: "#0d6e6e",
                tension: 0.2,
              },
              {
                label: "表达",
                data: points.map((p) => p.communication),
                borderColor: "#2e7d8f",
                tension: 0.2,
              },
              {
                label: "逻辑",
                data: points.map((p) => p.logic),
                borderColor: "#6a8f9f",
                tension: 0.2,
              },
            ],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: { y: { min: 0, max: 100 } },
          },
        });
      })
      .catch(() => {
        if (elChartEmpty) elChartEmpty.textContent = "统计数据加载失败。";
      });
  }

  elReset.addEventListener("click", () => {
    cancelTts();
    speechSpokenForContent = null;
    state = { role: "", roleName: "", messages: [] };
    elMessages.innerHTML = "";
    elChat.classList.add("hidden");
    elSetup.classList.remove("hidden");
    elBadge.textContent = "";
    elReportPanel.classList.add("hidden");
    elReportContent.innerHTML = "";
    if (elHistoryDetail) {
      elHistoryDetail.innerHTML = "";
      elHistoryDetail.classList.add("hidden");
    }
    if (elCallLine)
      setCallLineStatus("点击麦克风开始录音，再次点击结束并发送。");
    setStatus("");
    elRole.value = "";
    showToast("会话已重置", "info");
  });

  fetch("/auth/check", { credentials: "include" })
    .then((r) => r.json())
    .then((j) => {
      if (j.skip_login && elLogout) elLogout.classList.add("hidden");
    })
    .catch(() => {});

  if (elLogout) {
    elLogout.addEventListener("click", async () => {
      try {
        await fetch("/auth/logout", { method: "POST", credentials: "include" });
      } catch {
        /* ignore */
      }
      window.location.href = "/login";
    });
  }

  applyModeUi();
  loadRoles();
  loadHistory();
  drawGrowthChart();
})();
