// ---------------------------------------------------------------------------
// Trust Indicator Panel — executive-facing real-time trust event feed
// Shows business-language labels for cryptographic operations as they happen.
// ---------------------------------------------------------------------------

const TrustPanel = (() => {
    let _events = [];
    let _panelEl = null;
    let _feedEl = null;
    let _counterEl = null;
    let _visible = false;

    // Map of technical phase/step → business trust event
    // Each entry: { icon, label, detail? }
    // detail can be a function(data) → string for dynamic text
    const FLOW5_MAP = {
        init:     { icon: '🤖', label: 'Agent identity verified' },
        catalog:  { icon: '📦', label: 'Product catalog accessed securely' },
        select:   { icon: '🧠', label: 'AI selected product within authorized budget',
                    detail: d => d.product ? `${d.product.title} — $${d.product.price}` : null },
        session:  { icon: '🛒', label: 'Checkout session created with mandate binding' },
        attach:   { icon: '🔗', label: 'AP2 mandate chain attached to session',
                    detail: () => 'Intent → Cart chain validated' },
        mandates: { icon: '✍️', label: 'Agent signed L3a + L3b with delegated key',
                    detail: d => d.transaction_id ? `Cross-reference hash bound — replay-proof` : null },
        complete: { icon: '💳', label: 'Payment authorized by card network',
                    detail: d => d.order ? `${(d.order.network||'visa').toUpperCase()} auth ${d.order.authorization_code||''}` : null },
        done:     { icon: '✅', label: 'Order confirmed — full VI chain verified' },
    };

    // Flow 4 (UCP+AP2) step mapping — keyed by step index 0-7
    const FLOW4_MAP = [
        { icon: '📦', label: 'Product verified via UCP catalog' },
        { icon: '🔍', label: 'Processor confirms AP2 mandate support' },
        { icon: '🛒', label: 'Checkout session activated with AP2 mode' },
        { icon: '✍️', label: 'Merchant signed checkout state (HMAC-SHA256)' },
        { icon: '🛡️', label: 'Baseline fraud score calculated (no mandates)',
          detail: d => d.wouldDecline ? '⚠️ Would decline without AP2' : null },
        { icon: '📜', label: 'User signed Intent + Cart mandates (ECDSA P-256)',
          detail: () => 'Cryptographic shopping authorization created' },
        { icon: '🔗', label: 'Mandate chain attached — intent → cart validated' },
        { icon: '💳', label: 'Payment authorized — AP2 reduced fraud score',
          detail: d => d.reduction ? `Fraud score reduced by ${d.reduction}` : null },
    ];

    // Flow 2 (UCP REST) step mapping
    const FLOW2_MAP = [
        { icon: '🛒', label: 'UCP checkout session created' },
        { icon: '🛡️', label: 'Fraud scored & payment authorized',
          detail: d => d.network ? `${d.network.toUpperCase()} — Authorized` : null },
    ];

    // Flow 3 (UCP A2A) step mapping
    const FLOW3_MAP = [
        { icon: '📨', label: 'Checkout message routed via A2A server',
          detail: () => 'dev.ucp.checkout.create delivered' },
        { icon: '📨', label: 'Payment completed via A2A message bus',
          detail: () => 'dev.ucp.checkout.complete delivered' },
    ];

    // Flow 1 (AP2 Streaming) phase mapping
    const FLOW1_MAP = {
        auth:     { icon: '🔐', label: 'User authenticated via DID' },
        step_1:   { icon: '🔍', label: 'Intent mandate verified' },
        step_2:   { icon: '🧠', label: 'AI interpreted shopping intent' },
        step_3:   { icon: '🔎', label: 'Products searched via agent network' },
        step_4:   { icon: '⚖️', label: 'AI compared and selected best match' },
        step_5:   { icon: '🛒', label: 'Cart mandate created — items locked' },
        step_6:   { icon: '📜', label: 'Payment mandate signed (ECDSA)',
                    detail: () => 'Agent authorization credential attached' },
        step_7:   { icon: '✅', label: 'Order finalized' },
        merchant: { icon: '🏪', label: 'Merchant agent processed cart' },
        fraud:    { icon: '🛡️', label: 'Fraud detection — risk assessed',
                    detail: () => 'AP2 mandate chain lowered risk signal' },
        payment:  { icon: '💳', label: 'Payment authorized by card network',
                    detail: d => d.auth_code ? `Auth code: ${d.auth_code}` : null },
        complete: { icon: '✅', label: 'Transaction complete — all agents verified' },
    };

    function init() {
        if (_panelEl) return;
        _createPanel();
    }

    function _createPanel() {
        // Floating toggle button
        const toggle = document.createElement('div');
        toggle.id = 'trust-panel-toggle';
        toggle.innerHTML = '🔒';
        toggle.title = 'Trust Indicator Panel';
        toggle.style.cssText = `
            position:fixed; bottom:24px; right:24px; z-index:10001;
            width:52px; height:52px; border-radius:50%;
            background:linear-gradient(135deg,#1e3a5f,#2563eb); color:white;
            display:flex; align-items:center; justify-content:center;
            font-size:24px; cursor:pointer;
            box-shadow:0 4px 16px rgba(37,99,235,.4);
            transition:transform .15s;
        `;
        toggle.addEventListener('mouseenter', () => toggle.style.transform = 'scale(1.1)');
        toggle.addEventListener('mouseleave', () => toggle.style.transform = 'scale(1)');
        toggle.addEventListener('click', () => _toggle());

        // Counter badge
        _counterEl = document.createElement('span');
        _counterEl.id = 'trust-panel-counter';
        _counterEl.style.cssText = `
            position:absolute; top:-4px; right:-4px;
            background:#10b981; color:white; font-size:11px; font-weight:700;
            min-width:20px; height:20px; border-radius:10px;
            display:none; align-items:center; justify-content:center;
            padding:0 5px;
        `;
        toggle.appendChild(_counterEl);

        // Panel
        _panelEl = document.createElement('div');
        _panelEl.id = 'trust-panel';
        _panelEl.style.cssText = `
            position:fixed; top:0; right:-420px; z-index:10000;
            width:400px; height:100vh;
            background:#0f172a; color:#e2e8f0;
            box-shadow:-4px 0 24px rgba(0,0,0,.3);
            transition:right .3s ease;
            display:flex; flex-direction:column;
            font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;
        `;

        // Header
        const header = document.createElement('div');
        header.style.cssText = `
            padding:20px 24px; border-bottom:1px solid #1e293b;
            display:flex; align-items:center; gap:12px;
        `;
        header.innerHTML = `
            <span style="font-size:24px;">🔒</span>
            <div style="flex:1;">
                <div style="font-size:16px;font-weight:700;color:#f1f5f9;">Trust Indicator</div>
                <div style="font-size:12px;color:#64748b;">Real-time cryptographic verification</div>
            </div>
            <button id="trust-panel-close" style="background:none;border:none;color:#64748b;font-size:20px;cursor:pointer;padding:4px 8px;">✕</button>
        `;

        // Feed
        _feedEl = document.createElement('div');
        _feedEl.id = 'trust-panel-feed';
        _feedEl.style.cssText = `
            flex:1; overflow-y:auto; padding:16px 20px;
        `;
        _feedEl.innerHTML = `<div style="text-align:center;color:#475569;padding:40px 20px;font-size:13px;">
            Run a flow to see trust events appear here in real time.
        </div>`;

        _panelEl.appendChild(header);
        _panelEl.appendChild(_feedEl);
        document.body.appendChild(_panelEl);
        document.body.appendChild(toggle);

        document.getElementById('trust-panel-close').addEventListener('click', () => _toggle());
    }

    function _toggle() {
        _visible = !_visible;
        _panelEl.style.right = _visible ? '0' : '-420px';
        if (_visible) {
            _counterEl.style.display = 'none';
        }
    }

    function clear(flowLabel) {
        _events = [];
        if (!_feedEl) init();
        _feedEl.innerHTML = '';
        // Flow header
        const hdr = document.createElement('div');
        hdr.style.cssText = `
            padding:10px 14px; margin-bottom:12px;
            background:#1e293b; border-radius:8px;
            font-size:12px; color:#94a3b8; font-weight:600;
            text-transform:uppercase; letter-spacing:.5px;
        `;
        hdr.textContent = flowLabel || 'Flow';
        _feedEl.appendChild(hdr);
        _updateCounter();
    }

    function push(icon, label, detail, status) {
        if (!_feedEl) init();
        const evt = { icon, label, detail, status: status || 'done', ts: new Date() };
        _events.push(evt);
        _renderEvent(evt);
        _updateCounter();
    }

    function _renderEvent(evt) {
        const el = document.createElement('div');
        el.style.cssText = `
            display:flex; gap:12px; padding:12px 14px; margin-bottom:8px;
            background:#1e293b; border-radius:8px;
            border-left:3px solid ${evt.status === 'done' ? '#10b981' : evt.status === 'running' ? '#3b82f6' : '#ef4444'};
            animation: trustSlideIn .3s ease;
        `;
        el.innerHTML = `
            <span style="font-size:22px;flex-shrink:0;margin-top:2px;">${evt.icon}</span>
            <div style="flex:1;min-width:0;">
                <div style="font-size:13px;font-weight:600;color:#f1f5f9;">${evt.label}</div>
                ${evt.detail ? `<div style="font-size:11px;color:#94a3b8;margin-top:3px;">${evt.detail}</div>` : ''}
                <div style="font-size:10px;color:#475569;margin-top:4px;">${evt.ts.toLocaleTimeString()}</div>
            </div>
            <span style="font-size:14px;margin-top:2px;">${evt.status === 'done' ? '✓' : evt.status === 'running' ? '⏳' : '✗'}</span>
        `;
        _feedEl.appendChild(el);
        _feedEl.scrollTop = _feedEl.scrollHeight;
    }

    function _updateCounter() {
        if (!_counterEl) return;
        const count = _events.length;
        if (count > 0 && !_visible) {
            _counterEl.textContent = count;
            _counterEl.style.display = 'flex';
        } else {
            _counterEl.style.display = 'none';
        }
    }

    // --- Convenience: emit from Flow 5 SSE event ---
    function emitFlow5(evt) {
        const map = FLOW5_MAP[evt.phase];
        if (!map) return;
        if (evt.status !== 'completed' && evt.status !== 'success') return;
        const detail = map.detail ? map.detail(evt) : null;
        push(map.icon, map.label, detail, 'done');
    }

    // --- Convenience: emit from Flow 4 step index ---
    function emitFlow4(stepIndex, extraData) {
        const map = FLOW4_MAP[stepIndex];
        if (!map) return;
        const detail = map.detail ? map.detail(extraData || {}) : null;
        push(map.icon, map.label, detail, 'done');
    }

    // --- Convenience: emit from Flow 2 step index ---
    function emitFlow2(stepIndex, extraData) {
        const map = FLOW2_MAP[stepIndex];
        if (!map) return;
        const detail = map.detail ? map.detail(extraData || {}) : null;
        push(map.icon, map.label, detail, 'done');
    }

    // --- Convenience: emit from Flow 3 step index ---
    function emitFlow3(stepIndex, extraData) {
        const map = FLOW3_MAP[stepIndex];
        if (!map) return;
        const detail = map.detail ? map.detail(extraData || {}) : null;
        push(map.icon, map.label, detail, 'done');
    }

    // --- Convenience: emit from Flow 1 SSE phase ---
    function emitFlow1(phaseData) {
        const map = FLOW1_MAP[phaseData.phase];
        if (!map) return;
        if (phaseData.status !== 'completed' && phaseData.status !== 'success') return;
        const detail = map.detail ? map.detail(phaseData) : null;
        push(map.icon, map.label, detail, 'done');
    }

    // --- Summary card at end of flow ---
    function showSummary(checks) {
        if (!_feedEl) return;
        const el = document.createElement('div');
        el.style.cssText = `
            margin-top:16px; padding:16px;
            background:linear-gradient(135deg,#064e3b,#065f46);
            border-radius:10px; border:1px solid #10b981;
        `;
        el.innerHTML = `
            <div style="font-size:13px;font-weight:700;color:#6ee7b7;margin-bottom:10px;text-transform:uppercase;letter-spacing:.5px;">
                Trust Chain Summary
            </div>
            ${checks.map(c => `
                <div style="display:flex;align-items:center;gap:8px;padding:4px 0;font-size:13px;color:#d1fae5;">
                    <span style="color:#10b981;">✓</span> ${c}
                </div>
            `).join('')}
        `;
        _feedEl.appendChild(el);
        _feedEl.scrollTop = _feedEl.scrollHeight;
    }

    return { init, clear, push, emitFlow1, emitFlow2, emitFlow3, emitFlow4, emitFlow5, showSummary };
})();

// Inject animation keyframes
(() => {
    const style = document.createElement('style');
    style.textContent = `
        @keyframes trustSlideIn {
            from { opacity:0; transform:translateX(20px); }
            to   { opacity:1; transform:translateX(0); }
        }
        #trust-panel::-webkit-scrollbar { width:6px; }
        #trust-panel::-webkit-scrollbar-thumb { background:#334155; border-radius:3px; }
    `;
    document.head.appendChild(style);
})();

// Auto-init on DOM ready
document.addEventListener('DOMContentLoaded', () => TrustPanel.init());
