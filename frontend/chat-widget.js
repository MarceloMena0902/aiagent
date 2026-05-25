class ChatWidget {
  constructor(config = {}) {
    this.apiUrl = config.apiUrl || 'http://localhost:8000';
    this.storageKey = config.storageKey || 'nextech_auth';
    this.onProductsRefresh = config.onProductsRefresh || null;
    this.sessionId = null;
    this.isOpen = false;
    this.isTyping = false;
    this.currentReader = null;

    // Voice
    this.isRecording = false;
    this.recognition = null;
    this.mediaRecorder = null;
    this.audioChunks = [];
    this.pendingTranscript = '';
    this._initSpeechRecognition();

    this._injectStyles();
    this._buildDOM();
    this._bindEvents();
    this._init();
  }

  _injectStyles() {
    if (document.getElementById('nextech-widget-styles')) return;
    const style = document.createElement('style');
    style.id = 'nextech-widget-styles';
    style.textContent = `
      .hidden { display: none !important; }
      #nextech-fab {
        position: fixed;
        bottom: 28px;
        right: 28px;
        width: 60px;
        height: 60px;
        border-radius: 50%;
        background: #1a1a1a;
        color: #fff;
        border: none;
        cursor: pointer;
        display: flex;
        align-items: center;
        justify-content: center;
        box-shadow: 0 4px 20px rgba(0,0,0,0.35);
        z-index: 9998;
        transition: transform 0.2s, box-shadow 0.2s;
      }
      #nextech-fab:hover {
        transform: scale(1.08);
        box-shadow: 0 6px 28px rgba(0,0,0,0.4);
      }
      #nextech-panel {
        position: fixed;
        bottom: 100px;
        right: 28px;
        width: 380px;
        height: 580px;
        background: #fff;
        border-radius: 16px;
        box-shadow: 0 8px 40px rgba(0,0,0,0.22);
        display: flex;
        flex-direction: column;
        overflow: hidden;
        z-index: 9999;
        opacity: 0;
        transform: translateY(20px) scale(0.96);
        pointer-events: none;
        transition: opacity 0.25s ease, transform 0.25s ease;
      }
      #nextech-panel.open {
        opacity: 1;
        transform: translateY(0) scale(1);
        pointer-events: all;
      }
      .nw-header {
        background: #1a1a1a;
        padding: 16px 18px;
        display: flex;
        align-items: center;
        gap: 12px;
        flex-shrink: 0;
      }
      .nw-header-avatar {
        width: 38px;
        height: 38px;
        border-radius: 50%;
        background: #2563EB;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 18px;
        flex-shrink: 0;
      }
      .nw-header-info { flex: 1; }
      .nw-header-title {
        color: #fff;
        font-weight: 700;
        font-size: 15px;
        line-height: 1.2;
      }
      .nw-header-sub {
        color: #9ca3af;
        font-size: 12px;
        margin-top: 2px;
      }
      .nw-logout-btn {
        background: transparent;
        border: none;
        cursor: pointer;
        color: #9ca3af;
        padding: 6px;
        border-radius: 8px;
        display: flex;
        align-items: center;
        transition: color 0.15s, background 0.15s;
      }
      .nw-logout-btn:hover { color: #ef4444; background: rgba(239,68,68,0.1); }
      .nw-body {
        flex: 1;
        overflow: hidden;
        display: flex;
        flex-direction: column;
        min-height: 0;
      }

      /* AUTH SCREEN */
      .nw-auth {
        flex: 1;
        display: flex;
        flex-direction: column;
        padding: 20px;
        overflow-y: auto;
      }
      .nw-auth-logo {
        text-align: center;
        margin-bottom: 18px;
      }
      .nw-auth-logo-text {
        font-size: 22px;
        font-weight: 800;
        color: #1a1a1a;
        letter-spacing: -0.5px;
      }
      .nw-auth-logo-sub {
        font-size: 12px;
        color: #6b7280;
        margin-top: 2px;
      }
      .nw-tabs {
        display: flex;
        background: #f3f4f6;
        border-radius: 10px;
        padding: 4px;
        margin-bottom: 18px;
      }
      .nw-tab {
        flex: 1;
        padding: 8px;
        border: none;
        background: transparent;
        border-radius: 8px;
        font-size: 13px;
        font-weight: 600;
        cursor: pointer;
        color: #6b7280;
        transition: all 0.2s;
      }
      .nw-tab.active {
        background: #fff;
        color: #1a1a1a;
        box-shadow: 0 1px 4px rgba(0,0,0,0.1);
      }
      .nw-form { display: flex; flex-direction: column; gap: 12px; }
      .nw-form.hidden { display: none; }
      .nw-input-group { display: flex; flex-direction: column; gap: 4px; }
      .nw-label { font-size: 12px; font-weight: 600; color: #374151; }
      .nw-input {
        padding: 10px 12px;
        border: 1.5px solid #e5e7eb;
        border-radius: 8px;
        font-size: 14px;
        color: #1a1a1a;
        outline: none;
        transition: border-color 0.2s;
        background: #fff;
      }
      .nw-input:focus { border-color: #2563EB; }
      .nw-btn-primary {
        padding: 11px;
        background: #1a1a1a;
        color: #fff;
        border: none;
        border-radius: 10px;
        font-size: 14px;
        font-weight: 700;
        cursor: pointer;
        margin-top: 4px;
        transition: background 0.2s;
      }
      .nw-btn-primary:hover { background: #2563EB; }
      .nw-btn-primary:disabled { background: #9ca3af; cursor: not-allowed; }
      .nw-error {
        background: #fef2f2;
        color: #dc2626;
        border: 1px solid #fecaca;
        border-radius: 8px;
        padding: 10px 12px;
        font-size: 13px;
        display: none;
      }
      .nw-error.show { display: block; }
      .nw-success {
        background: #f0fdf4;
        color: #16a34a;
        border: 1px solid #bbf7d0;
        border-radius: 8px;
        padding: 10px 12px;
        font-size: 13px;
        display: none;
      }
      .nw-success.show { display: block; }

      /* CHAT SCREEN */
      .nw-chat { flex: 1; display: flex; flex-direction: column; min-height: 0; }
      .nw-chat.hidden { display: none; }
      .nw-messages {
        flex: 1;
        overflow-y: auto;
        min-height: 0;
        padding: 16px;
        display: flex;
        flex-direction: column;
        gap: 10px;
        scroll-behavior: smooth;
      }
      .nw-msg {
        display: flex;
        flex-direction: column;
        max-width: 82%;
        animation: nwFadeIn 0.2s ease;
      }
      @keyframes nwFadeIn {
        from { opacity: 0; transform: translateY(6px); }
        to   { opacity: 1; transform: translateY(0); }
      }
      .nw-msg.user { align-self: flex-end; align-items: flex-end; }
      .nw-msg.agent { align-self: flex-start; align-items: flex-start; }
      .nw-bubble {
        padding: 10px 14px;
        font-size: 13.5px;
        line-height: 1.5;
        word-break: break-word;
        white-space: pre-wrap;
      }
      .nw-msg.user .nw-bubble {
        background: #2563EB;
        color: #fff;
        border-radius: 18px 18px 4px 18px;
      }
      .nw-msg.agent .nw-bubble {
        background: #fff;
        color: #1a1a1a;
        border: 1.5px solid #e5e7eb;
        border-radius: 18px 18px 18px 4px;
      }
      .nw-typing {
        align-self: flex-start;
        padding: 10px 14px;
        background: #fff;
        border: 1.5px solid #e5e7eb;
        border-radius: 18px 18px 18px 4px;
        display: flex;
        gap: 4px;
        align-items: center;
      }
      .nw-dot {
        width: 6px; height: 6px;
        background: #9ca3af;
        border-radius: 50%;
        animation: nwBounce 1.2s ease infinite;
      }
      .nw-dot:nth-child(2) { animation-delay: 0.2s; }
      .nw-dot:nth-child(3) { animation-delay: 0.4s; }
      @keyframes nwBounce {
        0%,60%,100% { transform: translateY(0); }
        30% { transform: translateY(-5px); }
      }
      .nw-input-bar {
        padding: 12px;
        border-top: 1px solid #e5e7eb;
        display: flex;
        gap: 8px;
        background: #fff;
        flex-shrink: 0;
      }
      .nw-textarea {
        flex: 1;
        padding: 10px 12px;
        border: 1.5px solid #e5e7eb;
        border-radius: 10px;
        font-size: 13.5px;
        font-family: inherit;
        resize: none;
        outline: none;
        line-height: 1.4;
        max-height: 100px;
        overflow-y: auto;
        transition: border-color 0.2s;
      }
      .nw-textarea:focus { border-color: #2563EB; }
      .nw-textarea:disabled { background: #f9fafb; color: #9ca3af; }
      .nw-send-btn {
        width: 38px; height: 38px;
        background: #2563EB;
        color: #fff;
        border: none;
        border-radius: 10px;
        cursor: pointer;
        display: flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
        align-self: flex-end;
        transition: background 0.2s;
      }
      .nw-send-btn:hover { background: #1d4ed8; }
      .nw-send-btn:disabled { background: #9ca3af; cursor: not-allowed; }

      .nw-mic-btn {
        width: 38px; height: 38px;
        background: #f3f4f6;
        color: #6b7280;
        border: 1.5px solid #e5e7eb;
        border-radius: 10px;
        cursor: pointer;
        display: flex;
        align-items: center;
        justify-content: center;
        flex-shrink: 0;
        align-self: flex-end;
        transition: all 0.2s;
      }
      .nw-mic-btn:hover { background: #e5e7eb; color: #374151; }
      .nw-mic-btn.recording {
        background: #fee2e2;
        border-color: #ef4444;
        color: #ef4444;
        animation: nwPulse 1s ease infinite;
      }
      .nw-mic-btn:disabled { opacity: 0.4; cursor: not-allowed; }
      @keyframes nwPulse {
        0%,100% { box-shadow: 0 0 0 0 rgba(239,68,68,0.4); }
        50%      { box-shadow: 0 0 0 6px rgba(239,68,68,0); }
      }
      .nw-voice-indicator {
        display: flex;
        align-items: center;
        gap: 6px;
        font-size: 12px;
        color: #ef4444;
        padding: 4px 12px;
        background: #fff5f5;
        border-top: 1px solid #fee2e2;
        flex-shrink: 0;
      }
      .nw-voice-indicator.hidden { display: none; }
      .nw-voice-dot {
        width: 8px; height: 8px;
        background: #ef4444;
        border-radius: 50%;
        animation: nwBounce 0.8s ease infinite;
      }
      .nw-speak-btn {
        background: none;
        border: none;
        cursor: pointer;
        color: #9ca3af;
        padding: 2px 4px;
        border-radius: 4px;
        font-size: 13px;
        transition: color 0.15s;
        flex-shrink: 0;
        margin-top: 2px;
      }
      .nw-speak-btn:hover { color: #2563EB; }
      .nw-speak-btn.speaking { color: #2563EB; }
      .nw-msg-row {
        display: flex;
        align-items: flex-end;
        gap: 4px;
      }
      .nw-msg.agent .nw-msg-row { flex-direction: row; }
      .nw-msg.user  .nw-msg-row { flex-direction: row-reverse; }
      .nw-voice-badge {
        font-size: 10px;
        color: #9ca3af;
        margin-top: 2px;
        display: flex;
        align-items: center;
        gap: 3px;
      }
      .nw-msg.user .nw-voice-badge { justify-content: flex-end; }
      .nw-voice-bubble { min-width: 200px; }
      .nw-voice-bubble audio::-webkit-media-controls-panel { background: rgba(255,255,255,0.15); }
      .nw-voice-bubble audio { filter: invert(1) hue-rotate(180deg); border-radius: 6px; }

      @media (max-width: 440px) {
        #nextech-panel { width: calc(100vw - 16px); right: 8px; bottom: 80px; }
        #nextech-fab { right: 16px; bottom: 16px; }
      }
    `;
    document.head.appendChild(style);
  }

  _buildDOM() {
    // FAB button
    this.fab = document.createElement('button');
    this.fab.id = 'nextech-fab';
    this.fab.setAttribute('aria-label', 'Abrir chat con Nexo');
    this.fab.innerHTML = `<svg width="26" height="26" fill="none" viewBox="0 0 24 24"><path d="M20 2H4a2 2 0 0 0-2 2v18l4-4h14a2 2 0 0 0 2-2V4a2 2 0 0 0-2-2z" fill="currentColor"/></svg>`;

    // Panel
    this.panel = document.createElement('div');
    this.panel.id = 'nextech-panel';
    this.panel.setAttribute('role', 'dialog');
    this.panel.setAttribute('aria-label', 'Chat con Nexo');

    this.panel.innerHTML = `
      <div class="nw-header">
        <div class="nw-header-avatar">⚡</div>
        <div class="nw-header-info">
          <div class="nw-header-title">Nexo — NexTech Store</div>
          <div class="nw-header-sub">Asistente IA</div>
        </div>
        <button class="nw-logout-btn" id="nw-logout-btn" title="Cerrar sesión" style="display:none">
          <svg width="18" height="18" fill="none" viewBox="0 0 24 24"><path d="M17 7l-1.41 1.41L18.17 11H8v2h10.17l-2.58 2.58L17 17l5-5-5-5zM4 5h8V3H4c-1.1 0-2 .9-2 2v14c0 1.1.9 2 2 2h8v-2H4V5z" fill="currentColor"/></svg>
        </button>
      </div>
      <div class="nw-body">
        <!-- AUTH SCREEN -->
        <div class="nw-auth" id="nw-auth">
          <div class="nw-auth-logo">
            <div class="nw-auth-logo-text">⚡ NexTech Store</div>
            <div class="nw-auth-logo-sub">Tu tienda de tecnología en Bolivia</div>
          </div>
          <div class="nw-tabs">
            <button class="nw-tab active" id="nw-tab-login">Iniciar Sesión</button>
            <button class="nw-tab" id="nw-tab-register">Registrarse</button>
          </div>
          <!-- Login Form -->
          <form class="nw-form" id="nw-form-login" autocomplete="on">
            <div class="nw-input-group">
              <label class="nw-label" for="nw-login-email">Correo electrónico</label>
              <input class="nw-input" type="email" id="nw-login-email" placeholder="tu@correo.com" required autocomplete="email">
            </div>
            <div class="nw-input-group">
              <label class="nw-label" for="nw-login-pin">PIN (4 dígitos)</label>
              <input class="nw-input" type="password" id="nw-login-pin" placeholder="••••" maxlength="4" pattern="[0-9]{4}" inputmode="numeric" required autocomplete="current-password">
            </div>
            <div class="nw-error" id="nw-login-error"></div>
            <button class="nw-btn-primary" type="submit" id="nw-login-btn">Ingresar</button>
          </form>
          <!-- Register Form -->
          <form class="nw-form hidden" id="nw-form-register" autocomplete="off">
            <div class="nw-input-group">
              <label class="nw-label" for="nw-reg-nombre">Nombre completo</label>
              <input class="nw-input" type="text" id="nw-reg-nombre" placeholder="Ej: Juan Pérez Mamani" required>
            </div>
            <div class="nw-input-group">
              <label class="nw-label" for="nw-reg-ci">CI / NIT</label>
              <input class="nw-input" type="text" id="nw-reg-ci" placeholder="Ej: 12345678" required>
            </div>
            <div class="nw-input-group">
              <label class="nw-label" for="nw-reg-email">Correo electrónico</label>
              <input class="nw-input" type="email" id="nw-reg-email" placeholder="tu@correo.com" required autocomplete="email">
            </div>
            <div class="nw-input-group">
              <label class="nw-label" for="nw-reg-pin">PIN (4 dígitos)</label>
              <input class="nw-input" type="password" id="nw-reg-pin" placeholder="••••" maxlength="4" pattern="[0-9]{4}" inputmode="numeric" required>
            </div>
            <div class="nw-input-group">
              <label class="nw-label" for="nw-reg-pin2">Confirmar PIN</label>
              <input class="nw-input" type="password" id="nw-reg-pin2" placeholder="••••" maxlength="4" pattern="[0-9]{4}" inputmode="numeric" required>
            </div>
            <div class="nw-error" id="nw-reg-error"></div>
            <button class="nw-btn-primary" type="submit" id="nw-reg-btn">Crear cuenta</button>
          </form>
        </div>
        <!-- CHAT SCREEN -->
        <div class="nw-chat hidden" id="nw-chat">
          <div class="nw-messages" id="nw-messages"></div>
          <div class="nw-voice-indicator hidden" id="nw-voice-indicator">
            <div class="nw-voice-dot"></div>
            <span id="nw-voice-text">Escuchando...</span>
          </div>
          <div class="nw-input-bar">
            <button class="nw-mic-btn" id="nw-mic-btn" title="Hablar">
              <svg width="16" height="16" fill="none" viewBox="0 0 24 24"><path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z" fill="currentColor"/><path d="M19 10v2a7 7 0 0 1-14 0v-2H3v2a9 9 0 0 0 8 8.94V23h2v-2.06A9 9 0 0 0 21 12v-2h-2z" fill="currentColor"/></svg>
            </button>
            <textarea class="nw-textarea" id="nw-textarea" placeholder="Escribe o usa el micrófono..." rows="1" maxlength="1000"></textarea>
            <button class="nw-send-btn" id="nw-send-btn" title="Enviar">
              <svg width="18" height="18" fill="none" viewBox="0 0 24 24"><path d="M2.01 21L23 12 2.01 3 2 10l15 2-15 2z" fill="currentColor"/></svg>
            </button>
          </div>
        </div>
      </div>
    `;

    document.body.appendChild(this.fab);
    document.body.appendChild(this.panel);

    // Cache DOM refs
    this.authScreen = this.panel.querySelector('#nw-auth');
    this.chatScreen = this.panel.querySelector('#nw-chat');
    this.messagesEl = this.panel.querySelector('#nw-messages');
    this.textarea = this.panel.querySelector('#nw-textarea');
    this.sendBtn = this.panel.querySelector('#nw-send-btn');
    this.micBtn = this.panel.querySelector('#nw-mic-btn');
    this.voiceIndicator = this.panel.querySelector('#nw-voice-indicator');
    this.voiceText = this.panel.querySelector('#nw-voice-text');
    this.logoutBtn = this.panel.querySelector('#nw-logout-btn');
    this.tabLogin = this.panel.querySelector('#nw-tab-login');
    this.tabReg = this.panel.querySelector('#nw-tab-register');
    this.formLogin = this.panel.querySelector('#nw-form-login');
    this.formReg = this.panel.querySelector('#nw-form-register');
    this.loginError = this.panel.querySelector('#nw-login-error');
    this.regError = this.panel.querySelector('#nw-reg-error');
  }

  _bindEvents() {
    this.fab.addEventListener('click', () => this._togglePanel());

    // Tab switching
    this.tabLogin.addEventListener('click', () => this._switchTab('login'));
    this.tabReg.addEventListener('click', () => this._switchTab('register'));

    // Login form
    this.formLogin.addEventListener('submit', (e) => {
      e.preventDefault();
      this._doLogin();
    });

    // Register form
    this.formReg.addEventListener('submit', (e) => {
      e.preventDefault();
      this._doRegister();
    });

    // Logout
    this.logoutBtn.addEventListener('click', () => this._logout());

    // Mic button
    this.micBtn.addEventListener('click', () => this._toggleRecording().catch(() => {}));

    // Send message
    this.sendBtn.addEventListener('click', () => this._sendMessage());
    this.textarea.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        this._sendMessage();
      }
    });

    // Auto-resize textarea
    this.textarea.addEventListener('input', () => {
      this.textarea.style.height = 'auto';
      this.textarea.style.height = Math.min(this.textarea.scrollHeight, 100) + 'px';
    });
  }

  _togglePanel() {
    this.isOpen = !this.isOpen;
    if (this.isOpen) {
      this.panel.classList.add('open');
    } else {
      this.panel.classList.remove('open');
    }
  }

  _switchTab(tab) {
    if (tab === 'login') {
      this.tabLogin.classList.add('active');
      this.tabReg.classList.remove('active');
      this.formLogin.classList.remove('hidden');
      this.formReg.classList.add('hidden');
    } else {
      this.tabReg.classList.add('active');
      this.tabLogin.classList.remove('active');
      this.formReg.classList.remove('hidden');
      this.formLogin.classList.add('hidden');
    }
    this._hideErrors();
  }

  _hideErrors() {
    this.loginError.classList.remove('show');
    this.regError.classList.remove('show');
  }

  _showError(el, msg) {
    el.textContent = msg;
    el.classList.add('show');
  }

  async _init() {
    const stored = localStorage.getItem(this.storageKey);
    if (stored) {
      try {
        const data = JSON.parse(stored);
        if (data.session_id) {
          this.sessionId = data.session_id;
          this._showChat();
          await this._loadWelcome();
          return;
        }
      } catch (_) {}
    }
    this._showAuth();
  }

  _showAuth() {
    this.authScreen.classList.remove('hidden');
    this.chatScreen.classList.add('hidden');
    this.logoutBtn.style.display = 'none';
  }

  _showChat() {
    this.authScreen.classList.add('hidden');
    this.chatScreen.classList.remove('hidden');
    this.logoutBtn.style.display = 'flex';
  }

  async _loadWelcome() {
    if (!this.sessionId) return;
    try {
      const res = await fetch(`${this.apiUrl}/chat/welcome/${this.sessionId}`);
      if (res.ok) {
        const data = await res.json();
        this._appendMessage('agent', data.message);
      } else if (res.status === 401) {
        localStorage.removeItem(this.storageKey);
        this._showAuth();
      }
    } catch (err) {
      this._appendMessage('agent', '¡Hola! Bienvenido a NexTech Store. ¿En qué te puedo ayudar?');
    }
  }

  async _doLogin() {
    const email = this.panel.querySelector('#nw-login-email').value.trim();
    const pin = this.panel.querySelector('#nw-login-pin').value.trim();
    const btn = this.panel.querySelector('#nw-login-btn');

    this._hideErrors();
    if (!email || !pin || pin.length !== 4) {
      this._showError(this.loginError, 'Ingresa tu correo y PIN de 4 dígitos.');
      return;
    }

    btn.disabled = true;
    btn.textContent = 'Ingresando...';
    try {
      const res = await fetch(`${this.apiUrl}/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ correo_electronico: email, pin }),
      });
      const data = await res.json();
      if (res.ok && data.success) {
        this.sessionId = data.session_id;
        localStorage.setItem(this.storageKey, JSON.stringify({ session_id: data.session_id }));
        this._showChat();
        this._clearMessages();
        await this._loadWelcome();
      } else {
        this._showError(this.loginError, data.detail || 'Correo o PIN incorrecto.');
      }
    } catch (err) {
      this._showError(this.loginError, 'Error de conexión. ¿Está corriendo el servidor?');
    } finally {
      btn.disabled = false;
      btn.textContent = 'Ingresar';
    }
  }

  async _doRegister() {
    const nombre = this.panel.querySelector('#nw-reg-nombre').value.trim();
    const ci = this.panel.querySelector('#nw-reg-ci').value.trim();
    const email = this.panel.querySelector('#nw-reg-email').value.trim();
    const pin = this.panel.querySelector('#nw-reg-pin').value.trim();
    const pin2 = this.panel.querySelector('#nw-reg-pin2').value.trim();
    const btn = this.panel.querySelector('#nw-reg-btn');

    this._hideErrors();
    if (!nombre || !ci || !email || !pin || !pin2) {
      this._showError(this.regError, 'Por favor completa todos los campos.');
      return;
    }
    if (pin.length !== 4 || !/^\d{4}$/.test(pin)) {
      this._showError(this.regError, 'El PIN debe ser de 4 dígitos numéricos.');
      return;
    }
    if (pin !== pin2) {
      this._showError(this.regError, 'Los PINs no coinciden. Verifica e intenta nuevamente.');
      return;
    }

    btn.disabled = true;
    btn.textContent = 'Creando cuenta...';
    try {
      const res = await fetch(`${this.apiUrl}/auth/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          nombre_completo: nombre,
          ci_nit: ci,
          correo_electronico: email,
          pin,
        }),
      });
      const data = await res.json();
      if (res.ok && data.success) {
        this.sessionId = data.session_id;
        localStorage.setItem(this.storageKey, JSON.stringify({ session_id: data.session_id }));
        this._showChat();
        this._clearMessages();
        this._appendMessage(
          'agent',
          `¡Hola ${data.nombre}! Bienvenido a NexTech Store. ¿En qué te puedo ayudar hoy? Puedo ayudarte a consultar productos y realizar pedidos.`
        );
      } else {
        const msg = data.detail || 'Error al crear la cuenta.';
        if (msg.toLowerCase().includes('correo') || msg.toLowerCase().includes('registrado')) {
          this._showError(this.regError, 'Este correo ya está registrado. Por favor inicia sesión.');
        } else {
          this._showError(this.regError, msg);
        }
      }
    } catch (err) {
      this._showError(this.regError, 'Error de conexión. ¿Está corriendo el servidor?');
    } finally {
      btn.disabled = false;
      btn.textContent = 'Crear cuenta';
    }
  }

  _logout() {
    localStorage.removeItem(this.storageKey);
    this.sessionId = null;
    this._clearMessages();
    this._showAuth();
    this._switchTab('login');
    // Reset forms
    this.formLogin.reset();
    this.formReg.reset();
  }

  _clearMessages() {
    this.messagesEl.innerHTML = '';
  }

  _appendMessage(role, text, fromVoice = false) {
    const div = document.createElement('div');
    div.className = `nw-msg ${role}`;
    const bubble = document.createElement('div');
    bubble.className = 'nw-bubble';
    bubble.textContent = text;
    div.appendChild(bubble);
    // Voice badge on user messages sent by mic
    if (fromVoice && role === 'user') {
      const badge = document.createElement('div');
      badge.className = 'nw-voice-badge';
      badge.innerHTML = `<svg width="10" height="10" fill="currentColor" viewBox="0 0 24 24"><path d="M12 1a3 3 0 0 0-3 3v8a3 3 0 0 0 6 0V4a3 3 0 0 0-3-3z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2H3v2a9 9 0 0 0 8 8.94V23h2v-2.06A9 9 0 0 0 21 12v-2h-2z"/></svg> voz`;
      div.appendChild(badge);
    }
    this.messagesEl.appendChild(div);
    this._scrollToBottom();
    return bubble;
  }

  _showTyping() {
    const div = document.createElement('div');
    div.id = 'nw-typing';
    div.className = 'nw-typing';
    div.innerHTML = `<div class="nw-dot"></div><div class="nw-dot"></div><div class="nw-dot"></div>`;
    this.messagesEl.appendChild(div);
    this._scrollToBottom();
  }

  _hideTyping() {
    const el = document.getElementById('nw-typing');
    if (el) el.remove();
  }

  _scrollToBottom() {
    requestAnimationFrame(() => {
      this.messagesEl.scrollTop = this.messagesEl.scrollHeight;
    });
  }

  _renderBubbleContent(bubble, text) {
    const qrPattern = /\[QR_IMAGE\](https?:\/\/\S+?)\[\/QR_IMAGE\]/g;
    if (!qrPattern.test(text)) return;
    qrPattern.lastIndex = 0;

    bubble.textContent = '';
    let lastIndex = 0;
    let match;

    while ((match = qrPattern.exec(text)) !== null) {
      if (match.index > lastIndex) {
        bubble.appendChild(document.createTextNode(text.slice(lastIndex, match.index)));
      }
      const img = document.createElement('img');
      img.src = match[1];
      img.alt = 'QR de pago';
      img.style.cssText = 'display:block;margin:10px auto;border-radius:10px;border:3px solid #e5e7eb;max-width:200px;cursor:pointer;';
      img.title = 'Escanea este QR para ver tu pedido';
      img.onclick = () => window.open(match[1], '_blank');
      bubble.appendChild(img);
      lastIndex = match.index + match[0].length;
    }

    if (lastIndex < text.length) {
      bubble.appendChild(document.createTextNode(text.slice(lastIndex)));
    }
    this._scrollToBottom();
  }

  async _sendMessage() {
    const text = this.textarea.value.trim();
    if (!text || this.isTyping) return;
    if (!this.sessionId) {
      this._showAuth();
      return;
    }

    this._appendMessage('user', text);
    this.textarea.value = '';
    this.textarea.style.height = 'auto';
    this._sendTextToAgent(text);
  }

  async _sendTextToAgent(text) {
    this.textarea.disabled = true;
    this.sendBtn.disabled = true;
    this.micBtn.disabled = true;
    this.isTyping = true;
    this._showTyping();

    try {
      const response = await fetch(`${this.apiUrl}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ session_id: this.sessionId, mensaje: text }),
      });

      if (response.status === 401) {
        this._hideTyping();
        localStorage.removeItem(this.storageKey);
        this.sessionId = null;
        this._showAuth();
        return;
      }

      if (!response.ok) {
        this._hideTyping();
        this._appendMessage('agent', 'Error al conectar con el servidor. Intenta nuevamente.');
        return;
      }

      this._hideTyping();
      const bubble = this._appendMessage('agent', '');
      bubble.textContent = '';
      let fullAgentText = '';

      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        const lines = buffer.split('\n');
        buffer = lines.pop() || '';

        for (const line of lines) {
          if (line.startsWith('data: ')) {
            const raw = line.slice(6).trim();
            if (!raw) continue;
            try {
              const parsed = JSON.parse(raw);
              if (parsed.chunk) {
                fullAgentText += parsed.chunk;
                bubble.textContent += parsed.chunk;
                this._scrollToBottom();
              }
                      if (parsed.done) {
                this._renderBubbleContent(bubble, fullAgentText);
                if (this.onProductsRefresh) this.onProductsRefresh();
              }
            } catch (_) {}
          }
        }
      }

    } catch (err) {
      this._hideTyping();
      this._appendMessage('agent', 'Error de conexión. Verifica que el servidor esté activo.');
    } finally {
      this.isTyping = false;
      this.textarea.disabled = false;
      this.sendBtn.disabled = false;
      this.micBtn.disabled = false;
      this.textarea.focus();
    }
  }

  // ── VOICE METHODS ────────────────────────────────────────────────────────

  _initSpeechRecognition() {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition || !navigator.mediaDevices) {
      if (this.micBtn) {
        this.micBtn.disabled = true;
        this.micBtn.title = 'Tu navegador no soporta grabación de voz. Usa Chrome o Edge.';
      }
      return;
    }

    this.recognition = new SpeechRecognition();
    this.recognition.lang = 'es-BO';
    this.recognition.continuous = false;
    this.recognition.interimResults = true;
    this.recognition.maxAlternatives = 1;

    this.recognition.onresult = (event) => {
      let interim = '';
      let final = '';
      for (let i = event.resultIndex; i < event.results.length; i++) {
        const transcript = event.results[i][0].transcript;
        if (event.results[i].isFinal) final += transcript;
        else interim += transcript;
      }
      this.pendingTranscript = final || interim;
      this.voiceText.textContent = '"' + this.pendingTranscript.slice(0, 50) + (this.pendingTranscript.length > 50 ? '...' : '') + '"';
    };

    this.recognition.onerror = (event) => {
      const msgs = {
        'not-allowed': 'Permiso de micrófono denegado. Actívalo en la barra del navegador.',
        'no-speech': 'No se detectó voz. Intenta de nuevo.',
        'network': 'Error de red en reconocimiento de voz.',
      };
      this._stopRecording();
      this._appendMessage('agent', msgs[event.error] || 'Error de micrófono: ' + event.error);
    };

    this.recognition.onend = () => {
      // SpeechRecognition ended — stop MediaRecorder too
      if (this.mediaRecorder && this.mediaRecorder.state === 'recording') {
        this.mediaRecorder.stop();
      }
    };
  }

  async _toggleRecording() {
    if (this.isTyping) return;
    if (this.isRecording) {
      this._stopRecording();
    } else {
      await this._startRecording();
    }
  }

  async _startRecording() {
    if (!this.recognition) return;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });

      // Set up MediaRecorder to capture real audio
      this.audioChunks = [];
      this.pendingTranscript = '';
      const mimeType = MediaRecorder.isTypeSupported('audio/webm') ? 'audio/webm' : 'audio/ogg';
      this.mediaRecorder = new MediaRecorder(stream, { mimeType });

      this.mediaRecorder.ondataavailable = (e) => {
        if (e.data.size > 0) this.audioChunks.push(e.data);
      };

      this.mediaRecorder.onstop = () => {
        // Stop all tracks to release mic
        stream.getTracks().forEach(t => t.stop());

        const transcript = this.pendingTranscript.trim();
        if (!transcript) {
          this._stopRecordingUI();
          return;
        }

        // Build audio blob and URL
        const blob = new Blob(this.audioChunks, { type: mimeType });
        const audioUrl = URL.createObjectURL(blob);

        // Put transcript in textarea, then send with audio URL
        this.textarea.value = transcript;
        this._stopRecordingUI();
        setTimeout(() => this._sendVoiceMessage(transcript, audioUrl), 200);
      };

      this.mediaRecorder.start();
      this.recognition.start();

      // Update UI
      this.isRecording = true;
      this.micBtn.classList.add('recording');
      this.voiceIndicator.classList.remove('hidden');
      this.voiceText.textContent = 'Escuchando...';
      this.textarea.value = '';
      this.textarea.placeholder = 'Hablando...';

    } catch (err) {
      this._appendMessage('agent', 'No se pudo acceder al micrófono. Verifica los permisos del navegador.');
    }
  }

  _stopRecording() {
    if (this.recognition) {
      try { this.recognition.stop(); } catch (_) {}
    }
    if (this.mediaRecorder && this.mediaRecorder.state === 'recording') {
      this.mediaRecorder.stop();
    }
  }

  _stopRecordingUI() {
    this.isRecording = false;
    this.micBtn.classList.remove('recording');
    this.voiceIndicator.classList.add('hidden');
    this.textarea.value = '';
    this.textarea.placeholder = 'Escribe o usa el micrófono...';
  }

  _sendVoiceMessage(transcript, audioUrl) {
    if (!transcript || this.isTyping || !this.sessionId) return;

    // Build user bubble with audio player + transcript
    const div = document.createElement('div');
    div.className = 'nw-msg user';

    const bubble = document.createElement('div');
    bubble.className = 'nw-bubble nw-voice-bubble';

    // Audio player
    const audio = document.createElement('audio');
    audio.controls = true;
    audio.src = audioUrl;
    audio.style.cssText = 'width:100%;margin-bottom:6px;height:32px;';
    bubble.appendChild(audio);

    // Transcription label
    const label = document.createElement('div');
    label.style.cssText = 'font-size:12px;opacity:0.85;line-height:1.4;';
    label.textContent = transcript;
    bubble.appendChild(label);

    div.appendChild(bubble);
    this.messagesEl.appendChild(div);
    this._scrollToBottom();

    // Now send transcript to agent as normal text
    this._sendTextToAgent(transcript);
  }

  openAndAsk(message) {
    if (!this.isOpen) this._togglePanel();
    if (!this.sessionId) return;
    this.textarea.value = message;
    this.textarea.focus();
  }
}
