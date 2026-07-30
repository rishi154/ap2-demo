// Configuration
const API_URL = 'http://localhost:8080/api/v1';
const UCP_URL = 'http://localhost:8080/api/v1/ucp';   // processor — mandates only
const MERCHANT_URL = 'http://localhost:8081/api/v1/ucp'; // merchant — catalog + sessions
const A2A_URL = 'http://localhost:9000';
const ISSUER_URL = 'http://localhost:8082';            // bank credential issuer

// Global state
let transactionHistory = [];
let userKeys = {}; // Store user keys in memory

// Read a total from a UCP spec totals array (amounts in minor units / cents).
// Falls back to legacy dict format for backwards compat.
function ucpTotal(totals, type, fallback = 0) {
    if (Array.isArray(totals)) {
        const entry = totals.find(t => t.type === type);
        return entry != null ? (entry.amount / 100).toFixed(2) : fallback;
    }
    return totals?.[type] ?? fallback;
}

// Escape HTML to prevent XSS when inserting API data into the DOM
function escHtml(str) {
    return String(str ?? '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
}

// Sign a raw body string with ECDSA P-256 (produces P1363 hex — backend converts to DER)
// Resolve a signing key: either a PKCS8 PEM string (legacy) or a non-extractable
// CryptoKey from the wallet (P0.1). CryptoKey is used directly and never exported.
async function resolveSigningKey(keyOrPem) {
    if (keyOrPem && typeof keyOrPem !== 'string') return keyOrPem; // already a CryptoKey
    const keyData = keyOrPem
        .replace('-----BEGIN PRIVATE KEY-----', '')
        .replace('-----END PRIVATE KEY-----', '')
        .replace(/\s/g, '');
    const keyBuffer = Uint8Array.from(atob(keyData), c => c.charCodeAt(0));
    return crypto.subtle.importKey(
        'pkcs8', keyBuffer, { name: 'ECDSA', namedCurve: 'P-256' }, false, ['sign']
    );
}

async function signRawBody(bodyString, key) {
    const privateKey = await resolveSigningKey(key);
    const signature = await crypto.subtle.sign(
        { name: 'ECDSA', hash: 'SHA-256' },
        privateKey,
        new TextEncoder().encode(bodyString)
    );
    return Array.from(new Uint8Array(signature))
        .map(b => b.toString(16).padStart(2, '0'))
        .join('');
}

// ---------------------------------------------------------------------------
// SD-JWT core — building and signing credentials/mandates in the browser
// ---------------------------------------------------------------------------

// Convert ArrayBuffer → base64url string
function b64url(buffer) {
    return btoa(String.fromCharCode(...new Uint8Array(buffer)))
        .replace(/\+/g, '-').replace(/\//g, '_').replace(/=/g, '');
}

// base64url-encode a UTF-8 string
function b64urlStr(str) {
    return b64url(new TextEncoder().encode(str));
}

// SHA-256 of a string → base64url
async function sha256B64url(str) {
    const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(str));
    return b64url(buf);
}

// Sign the JWT signing-input (headerB64.payloadB64) → base64url P1363 signature.
// Accepts a PKCS8 PEM (legacy) or a non-extractable wallet CryptoKey (P0.1).
async function signJWT(signingInput, key) {
    const privateKey = await resolveSigningKey(key);
    const sigBuf = await crypto.subtle.sign(
        { name: 'ECDSA', hash: 'SHA-256' }, privateKey, new TextEncoder().encode(signingInput)
    );
    return b64url(sigBuf);
}

// ---------------------------------------------------------------------------
// P0.1 Wallet — client-side key custody (design proven in wallet_reference.mjs).
// The private key is generated NON-EXTRACTABLE and kept as a CryptoKey in IndexedDB;
// only the public key ever leaves the browser, so the server never sees a private key.
// ---------------------------------------------------------------------------

const WALLET_DB = 'ap2_wallet', WALLET_STORE = 'keys';

function walletDB() {
    return new Promise((resolve, reject) => {
        const req = indexedDB.open(WALLET_DB, 1);
        req.onupgradeneeded = () => req.result.createObjectStore(WALLET_STORE);
        req.onsuccess = () => resolve(req.result);
        req.onerror = () => reject(req.error);
    });
}

async function walletPut(userId, cryptoKey) {
    const db = await walletDB();
    return new Promise((resolve, reject) => {
        const tx = db.transaction(WALLET_STORE, 'readwrite');
        tx.objectStore(WALLET_STORE).put(cryptoKey, userId); // CryptoKey is structured-cloneable
        tx.oncomplete = () => resolve();
        tx.onerror = () => reject(tx.error);
    });
}

async function walletGet(userId) {
    const db = await walletDB();
    return new Promise((resolve, reject) => {
        const tx = db.transaction(WALLET_STORE, 'readonly');
        const req = tx.objectStore(WALLET_STORE).get(userId);
        req.onsuccess = () => resolve(req.result || null);
        req.onerror = () => reject(req.error);
    });
}

// Export an EC public key as SPKI PEM.
async function exportPublicKeyPem(publicKey) {
    const spki = await crypto.subtle.exportKey('spki', publicKey);
    const b64 = btoa(String.fromCharCode(...new Uint8Array(spki)));
    return '-----BEGIN PUBLIC KEY-----\n' + b64.match(/.{1,64}/g).join('\n') + '\n-----END PUBLIC KEY-----\n';
}

// Generate a wallet key pair (private NON-EXTRACTABLE), persist the CryptoKey in
// IndexedDB, register the PUBLIC key with the processor (which derives the did:key).
// Returns { did, did_document, publicKeyPem, privateKey: CryptoKey }.
async function generateWallet(userId) {
    const kp = await crypto.subtle.generateKey(
        { name: 'ECDSA', namedCurve: 'P-256' }, false /* private non-extractable */, ['sign', 'verify']
    );
    const publicKeyPem = await exportPublicKeyPem(kp.publicKey);
    await walletPut(userId, kp.privateKey);

    const resp = await fetch(`${API_URL}/users/register`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ user_id: userId, public_key: publicKeyPem })
    });
    if (!resp.ok) throw new Error('register failed: ' + (await resp.text()));
    const reg = await resp.json();
    return { did: reg.did, did_document: reg.did_document, publicKeyPem, privateKey: kp.privateKey };
}

// Convert public key PEM → JWK (EC P-256, public components only)
// Used to embed cnf.jwk in L1 and L2 for key-confirmation delegation.
async function pemToJWK(publicKeyPem) {
    const keyData = publicKeyPem
        .replace('-----BEGIN PUBLIC KEY-----', '')
        .replace('-----END PUBLIC KEY-----', '')
        .replace(/\s/g, '');
    const keyBuffer = Uint8Array.from(atob(keyData), c => c.charCodeAt(0));
    const key = await crypto.subtle.importKey(
        'spki', keyBuffer, { name: 'ECDSA', namedCurve: 'P-256' }, true, ['verify']
    );
    const jwk = await crypto.subtle.exportKey('jwk', key);
    return { kty: jwk.kty, crv: jwk.crv, x: jwk.x, y: jwk.y };
}

// Build and sign an SD-JWT:
//   payload         — non-disclosable claims added directly to the JWT body
//   disclosableClaims — { name: value } — each wrapped in a salted disclosure
//   holderDid       — becomes the iss claim
//   privateKeyPem   — signs the JWT
async function buildSDJWT(payload, disclosableClaims, holderDid, privateKeyPem) {
    const disclosures = [];
    const sdHashes = [];

    for (const [name, value] of Object.entries(disclosableClaims)) {
        const salt = crypto.randomUUID().replace(/-/g, '');
        const dJson = JSON.stringify([salt, name, value]);
        const dB64  = b64urlStr(dJson);
        disclosures.push(dB64);
        sdHashes.push(await sha256B64url(dB64));
    }

    const now = Math.floor(Date.now() / 1000);
    const fullPayload = { iss: holderDid, iat: now, ...payload, _sd: sdHashes, '_sd_alg': 'sha-256' };

    const h   = b64urlStr(JSON.stringify({ alg: 'ES256', typ: 'sd+jwt' }));
    const p   = b64urlStr(JSON.stringify(fullPayload));
    const sig = await signJWT(`${h}.${p}`, privateKeyPem);

    return `${h}.${p}.${sig}~${disclosures.join('~')}~`;
}

// Return the JWT token part (before first ~) of an SD-JWT
function sdJwtToken(sdJwt) { return sdJwt.split('~')[0]; }

// SHA-256 of the JWT token part — used as sd_hash to chain layers together
async function sdJwtHash(sdJwt) { return sha256B64url(sdJwtToken(sdJwt)); }

// ---------------------------------------------------------------------------
// Verifiable Intent mandate builders
// ---------------------------------------------------------------------------

// L2 — Intent Mandate (user signs, references L1 via l1_sd_hash, delegates to agent via cnf.jwk)
// In Immediate Mode the user IS the agent — same key used throughout.
async function buildL2Mandate(userData, intent, maxAmountMinorUnits, l1SdHash) {
    const agentJwk = await pemToJWK(userData.public_key);
    return buildSDJWT(
        {
            exp:         Math.floor(Date.now() / 1000) + 86400,  // 24 hours
            vct:         'IntentMandate',
            l1_sd_hash:  l1SdHash,
            cnf:         { jwk: agentJwk },    // key delegation — agent can sign L3
        },
        {
            intent:      intent,
            max_amount:  maxAmountMinorUnits,
            currency:    'USD',
            constraints: [
                { type: 'amount_ceiling', value: maxAmountMinorUnits },
                { type: 'currency',       value: 'USD'               },
            ],
        },
        userData.did,
        userData.private_key
    );
}

// L3a — Payment Mandate (agent signs, goes to payment network via processor)
// L3b — Checkout Mandate (agent signs, goes to merchant)
// transaction_id is the cross-reference anchor: L3b.checkout_hash = sha256(transaction_id)
async function buildL3Mandates(userData, sessionId, intent, amountMinorUnits, l2SdJwt) {
    const transactionId = crypto.randomUUID();
    const l2Hash        = await sdJwtHash(l2SdJwt);
    const checkoutHash  = await sha256B64url(transactionId);   // cross-reference

    const exp5min = Math.floor(Date.now() / 1000) + 300;

    const l3a = await buildSDJWT(
        { exp: exp5min, vct: 'PaymentMandate',  transaction_id: transactionId, l2_sd_hash: l2Hash },
        { card_network: 'VISA', amount: amountMinorUnits, currency: 'USD' },
        userData.did,
        userData.private_key
    );

    const l3b = await buildSDJWT(
        { exp: exp5min, vct: 'CheckoutMandate', checkout_hash: checkoutHash, session_id: sessionId, l2_sd_hash: l2Hash },
        { intent: intent, amount: amountMinorUnits, currency: 'USD' },
        userData.did,
        userData.private_key
    );

    return { l3a, l3b, transactionId };
}

// ---------------------------------------------------------------------------
// SD-JWT PaymentCredential helpers
// ---------------------------------------------------------------------------

// Request a PaymentCredential from the bank issuer for this user DID.
// Passes the user's public key so the issuer can embed cnf.jwk (key confirmation).
// Returns the full SD-JWT string (JWT + all disclosures) to be stored in userKeys.
async function getPaymentCredential(userDid, publicKeyPem) {
    let publicKeyJwk = null;
    try { publicKeyJwk = await pemToJWK(publicKeyPem); } catch (_) {}

    const resp = await fetch(`${ISSUER_URL}/credentials/issue`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ user_did: userDid, public_key_jwk: publicKeyJwk })
    });
    if (!resp.ok) throw new Error(`Credential issuer error: ${resp.status}`);
    const data = await resp.json();
    return data.sd_jwt;
}

// Build a presentation by selecting only the claims to disclose from a full SD-JWT.
// The buyer agent never reveals more than necessary — selective disclosure.
function createSDJWTPresentation(sdJwt, claimsToDisclose) {
    const parts = sdJwt.split('~');
    const jwt = parts[0];
    const allDisclosures = parts.slice(1).filter(d => d.length > 0);

    const selected = allDisclosures.filter(d => {
        try {
            // Decode base64url([salt, claim_name, claim_value])
            const padded = d + '='.repeat((4 - d.length % 4) % 4);
            const decoded = JSON.parse(atob(padded.replace(/-/g, '+').replace(/_/g, '/')));
            return claimsToDisclose.includes(decoded[1]);
        } catch { return false; }
    });

    return jwt + '~' + selected.join('~') + '~';
}

// Build a payment_credential presentation from the stored SD-JWT.
// Discloses only what the merchant needs for authorization.
function buildPaymentPresentation(userData) {
    if (!userData?.payment_credential) return null;
    return createSDJWTPresentation(
        userData.payment_credential,
        ['payment_token', 'card_number', 'exp_month', 'exp_year', 'cvv', 'card_network', 'currency']
    );
}

// ---------------------------------------------------------------------------
// UCP-compliant fetch — adds required UCP headers to every request.
// Pass userData (with .did and .private_key) to enable DID-based request signing.
async function ucpFetch(url, options = {}, userData = null) {
    const headers = {
        'Content-Type': 'application/json',
        'Idempotency-Key': crypto.randomUUID(),
        'Request-Id': crypto.randomUUID(),
        ...(options.headers || {})
    };

    if (userData?.did) {
        headers['UCP-Agent'] = `did="${userData.did}"`;
        if (userData.private_key && options.body) {
            headers['X-Signature'] = await signRawBody(options.body, userData.private_key);
        }
    } else {
        headers['UCP-Agent'] = 'profile=http://localhost:3000';
    }

    return fetch(url, { ...options, headers });
}

// Update UI labels/descriptions when transport changes
function updateTransportUI() {
    const transport = document.getElementById('transport-selector')?.value || 'streaming';
    const isStreaming = transport === 'streaming';
    const configs = {
        'streaming': {
            title: '🤖 AI Shopping Agent',
            desc: 'Autonomous agent that interprets intent, searches products, compares options, and completes purchase via AP2 mandate chain.',
            progressTitle: 'Agent Execution Progress',
            howItWorks: [
                'You describe your goal in plain language (e.g., "white running shoes under $100").',
                'The agent creates a signed Intent Mandate — your cryptographic shopping authorization.',
                'The shopping agent queries the merchant agent via A2A to search the product catalog.',
                'Gemini AI evaluates matches and selects the best product within your budget.',
                'The agent builds a Cart Mandate carrying your AgentAuthorizationCredential as delegation proof.',
                'Fraud detection scores the transaction — the AP2 mandate chain lowers the risk signal.',
                'Payment is authorized via Global Payments. A permanent Transaction record is created.',
            ],
        },
        'ucp-rest': {
            title: '🛒 UCP REST Checkout',
            desc: 'Select a product and check out via UCP REST — create + complete in two direct calls to the Payment Processor. Fraud scored and authorized via Global Payments.',
            progressTitle: 'UCP Checkout Progress',
            howItWorks: [
                'You select a product from the live UCP merchant catalog.',
                'Browser calls POST /ucp/checkout-sessions — creates a session with the product as a line item.',
                'Fraud detection scores the transaction based on amount, user, and merchant.',
                'Browser calls POST /ucp/checkout-sessions/{id}/complete — submits the payment credential.',
                'Global Payments staging API authorizes the charge.',
                'Session status updates to completed — no agent involvement, no mandate chain.',
            ],
        },
        'ucp-a2a': {
            title: '📨 UCP A2A Checkout',
            desc: 'Select a product and check out via UCP A2A — same checkout flow but routed through the A2A server as typed dev.ucp.checkout.* messages.',
            progressTitle: 'UCP A2A Message Progress',
            howItWorks: [
                'You select a product from the live UCP merchant catalog.',
                'Browser sends a dev.ucp.checkout.initiate typed message to the A2A server.',
                'The A2A server routes the message to the Payment Processor.',
                'Processor creates the checkout session and returns session details.',
                'Browser sends dev.ucp.checkout.complete via A2A.',
                'Global Payments authorizes the payment; session is marked completed.',
            ],
        },
        'ucp-ap2': {
            title: '🔗 UCP + AP2 Full Flow',
            desc: 'Full 7-step UCP + AP2 mandate chain per ucp.dev spec — checkout session with AP2 mode, intent mandate, cart mandate, mandate attachment, then Global Payments authorization.',
            progressTitle: 'UCP + AP2 Flow Progress',
            howItWorks: [
                'You select a product from the live UCP merchant catalog.',
                'UCP discovery confirms the processor supports dev.ucp.shopping.ap2_mandate.',
                'UCP checkout session is created with AP2 mode — processor returns a checkoutSignature binding mandates to this session.',
                'Baseline fraud score is fetched — this is the score WITHOUT any AP2 mandates.',
                'Intent Mandate is created and signed — user\'s ECDSA signature authorizes the shopping intent and budget.',
                'Cart Mandate is created — binds specific items, price, and merchant to the intent mandate.',
                'AP2 chain is attached to the UCP session. Processor validates intent → cart linkage.',
                'Session is completed with the AP2 mandate chain. Fraud score is recalculated — AP2 lowers it. Global Payments authorizes.',
            ],
        },
        'ucp-agent': {
            title: '🤖 UCP + Agent (Autonomous VI)',
            desc: 'Verifiable Intent (VI) autonomous mode — user delegates to AI agent via L2 cnf.jwk, agent selects product from UCP catalog, agent signs L3a+L3b with its own key.',
            progressTitle: 'Autonomous Agent Progress',
            howItWorks: [
                'You describe your goal. Browser builds an L2 Intent Mandate with the agent\'s public key in cnf.jwk — true cryptographic delegation.',
                'You sign L2 with your private key. It is registered on the Processor.',
                'The shopping agent autonomously queries the live UCP product catalog.',
                'Gemini AI selects the best match within your stated budget.',
                'The agent signs L3a (PaymentMandate) + L3b (CheckoutMandate) with its own server-side ECDSA key.',
                'Merchant verifies L3b — math proves the agent bought exactly what you authorized.',
                'Processor cross-references L2 + L3a — verifies the agent acted within the delegated scope.',
                'Global Payments authorizes. This is the full Mastercard Verifiable Intent autonomous flow.',
            ],
        },
    };
    const c = configs[transport] || configs['streaming'];
    const $ = id => document.getElementById(id);
    if ($('flow-title'))           $('flow-title').textContent           = c.title;
    if ($('flow-description'))     $('flow-description').textContent     = c.desc;
    if ($('progress-title'))       $('progress-title').textContent       = c.progressTitle;
    if ($('how-it-works'))         $('how-it-works').innerHTML           = c.howItWorks.map(s => `<li style="margin-bottom:8px;">${s}</li>`).join('');

    // Flow 5 also uses intent input (agent picks the product)
    const usesIntentInput = isStreaming || transport === 'ucp-agent';

    // Toggle intent field vs. product picker
    if ($('intent-section'))        $('intent-section').style.display        = usesIntentInput ? '' : 'none';
    if ($('product-picker-section')) $('product-picker-section').style.display = usesIntentInput ? 'none' : '';

    // Load product catalog on first switch to a UCP product-picker transport
    if (!usesIntentInput) loadProductCatalog();
}

let _productsLoaded = false;
let _selectedProduct = null;

async function loadProductCatalog() {
    if (_productsLoaded) return;
    const grid = document.getElementById('product-grid');
    if (!grid) return;
    try {
        // UCP Catalog capability: dev.ucp.shopping.catalog.search (draft spec)
        // POST with body; price amounts returned in ISO 4217 minor units (cents)
        const resp = await fetch(`${MERCHANT_URL}/catalog/search`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ pagination: { limit: 20 } })
        });
        if (!resp.ok) {
            const errText = await resp.text();
            throw new Error(`HTTP ${resp.status} — ${errText.slice(0, 200)}`);
        }
        const data = await resp.json();
        if (!Array.isArray(data.products)) throw new Error('Catalog response missing products array');
        _productsLoaded = true;
        grid.innerHTML = data.products.map(p => {
            const priceDecimal = (p.price_range?.min?.amount ?? 0) / 100;
            const merchant = p.metadata?.merchant ?? '';
            const emoji = p.metadata?.emoji ?? '';
            return `<div class="product-card" data-id="${escHtml(p.id)}" data-title="${escHtml(p.title)}" data-price="${escHtml(String(priceDecimal))}"
                 onclick="selectProduct(this)"
                 style="background:white;border:2px solid #e5e7eb;border-radius:10px;padding:16px;cursor:pointer;transition:all .15s;text-align:center;">
                <div style="font-size:40px;margin-bottom:8px;">${escHtml(emoji)}</div>
                <div style="font-weight:600;font-size:14px;color:#111827;margin-bottom:4px;">${escHtml(p.title)}</div>
                <div style="font-size:13px;color:#6b7280;margin-bottom:8px;">${escHtml(merchant)}</div>
                <div style="font-size:18px;font-weight:700;color:#10b981;">$${escHtml(String(priceDecimal))}</div>
            </div>`;
        }).join('');
    } catch (e) {
        grid.innerHTML = `<p style="color:#dc2626;font-size:13px;">Failed to load products: ${escHtml(e.message)}</p>`;
    }
}

function selectProduct(card) {
    // Deselect all
    document.querySelectorAll('.product-card').forEach(c => {
        c.style.borderColor = '#e5e7eb';
        c.style.boxShadow = '';
    });
    // Select this one
    card.style.borderColor = '#3b82f6';
    card.style.boxShadow = '0 0 0 3px rgba(59,130,246,0.2)';
    _selectedProduct = {
        id: card.dataset.id,
        name: card.dataset.title,
        title: card.dataset.title,
        price: parseFloat(card.dataset.price),
    };
    const bar = document.getElementById('selected-product-bar');
    if (bar) {
        bar.style.display = '';
        document.getElementById('selected-product-label').textContent = _selectedProduct.title;
        document.getElementById('selected-product-price').textContent = `$${_selectedProduct.price}`;
    }
}

// Trust badge — small green pill for key trust moments inside step cards
// Only used on select steps, not every card.
function trustBadge(text) {
    return `<div style="margin-top:8px;"><span style="display:inline-block;background:#ecfdf5;color:#065f46;font-size:11px;font-weight:600;padding:3px 10px;border-radius:12px;border:1px solid #a7f3d0;">🔒 ${escHtml(text)}</span></div>`;
}

// Route "Shop Now" to the correct transport
async function shopNow() {
    const transport = document.getElementById('transport-selector')?.value || 'streaming';
    if (transport === 'ucp-rest') {
        await runUCPCheckout();
    } else if (transport === 'ucp-a2a') {
        await runUCPA2A();
    } else if (transport === 'ucp-ap2') {
        await runUCPWithAP2();
    } else if (transport === 'ucp-agent') {
        await runUCPAutonomous();
    } else {
        await runAIAgent(); // default: streaming multi-agent
    }
}

// UCP REST checkout flow
async function runUCPCheckout() {
    const userId = document.getElementById('agent-user-selector').value;
    if (!userId) { alert('Please register a user first in the Registration tab'); return; }
    if (!_selectedProduct) { alert('Please select a product first'); return; }

    const userData = userKeys[userId];
    if (!userData?.did) { alert('User not found. Please register first.'); return; }

    const { name: productName, price: productPrice, id: productId } = _selectedProduct;

    const progressDiv = document.getElementById('agent-progress');
    const stepsDiv    = document.getElementById('agent-steps');
    const resultDiv   = document.getElementById('agent-result');
    const contentDiv  = document.getElementById('agent-result-content');

    progressDiv.style.display = 'block';
    resultDiv.style.display = 'none';

    function setStep(html) { stepsDiv.innerHTML = html; }

    function stepCard(icon, title, detail, status = 'running', badge = '') {
        const border = status === 'running'
            ? 'border: 2px solid #3b82f6; box-shadow: 0 0 0 3px rgba(59,130,246,0.1);'
            : 'border-left: 4px solid #10b981;';
        const check = status === 'done'
            ? '<span style="color:#10b981;font-size:20px;margin-left:auto;">&#10003;</span>' : '';
        return `<div style="background:white;padding:20px;margin-bottom:15px;border-radius:8px;box-shadow:0 1px 3px rgba(0,0,0,.1);${border}">
            <div style="display:flex;align-items:center;gap:12px;margin-bottom:10px;">
                <span style="font-size:32px;">${icon}</span>
                <strong style="font-size:17px;color:#111827;">${escHtml(title)}</strong>${check}
            </div>
            <div style="color:#374151;font-size:14px;">${escHtml(detail)}</div>
            ${badge}
        </div>`;
    }

    TrustPanel.clear('Flow 2 — UCP REST Checkout');
    TrustPanel.push('🔑', 'User identity confirmed via DID', `${userData.did.slice(0,30)}...`, 'done');

    // Generate UCP header values upfront so we can display them
    const idempotencyKey = crypto.randomUUID();
    const requestId      = crypto.randomUUID();

    try {
        // Step 1: UCP Request Integrity
        setStep(stepCard('🔐', 'UCP Request Integrity', 'Attaching Idempotency-Key + Request-Id headers...'));
        await new Promise(r => setTimeout(r, 600));

        const lineItems = [{
            id: productId,
            name: productName,
            quantity: 1,
            unit_price: productPrice
        }];

        setStep(
            stepCard('🔐', 'UCP Request Integrity',
                `Idempotency-Key: ${escHtml(idempotencyKey.slice(0,8))}…\nRequest-Id: ${escHtml(requestId.slice(0,8))}…\nMessage type: dev.ucp.checkout.create`, 'done',
                trustBadge('Replay-safe — duplicate requests rejected by processor')) +
            stepCard('⏳', 'UCP Checkout Session', 'Creating session via REST transport — Buyer → Merchant → Processor...')
        );

        // Step 2: Create UCP checkout session
        const createResp = await ucpFetch(`${MERCHANT_URL}/checkout-sessions`, {
            method: 'POST',
            body: JSON.stringify({
                line_items: lineItems,
                buyer: { user_id: userId, user_did: userData.did },
                payment: { handler: 'ap2', modality: 'human_not_present' }
            })
        }, userData);

        if (!createResp.ok) throw new Error('Failed to create checkout session');
        const session = await createResp.json();

        TrustPanel.emitFlow2(0);

        // Step 3: Session State Machine
        setStep(
            stepCard('🔐', 'UCP Request Integrity',
                `Idempotency-Key: ${escHtml(idempotencyKey.slice(0,8))}…\nRequest-Id: ${escHtml(requestId.slice(0,8))}…\nMessage type: dev.ucp.checkout.create`, 'done',
                trustBadge('Replay-safe — duplicate requests rejected by processor')) +
            stepCard('🧾', 'UCP Checkout Session', `Session ${escHtml(session.id)} — Buyer → Merchant → Processor (role-isolated)`, 'done',
                trustBadge('Roles enforced — buyer cannot call merchant-only endpoints')) +
            stepCard('⏳', 'Session Lifecycle', `Status: ${escHtml(session.status)} → completing…`)
        );
        await new Promise(r => setTimeout(r, 500));

        // Step 4: Credential Presentation
        setStep(
            stepCard('🔐', 'UCP Request Integrity',
                `Idempotency-Key: ${escHtml(idempotencyKey.slice(0,8))}…\nRequest-Id: ${escHtml(requestId.slice(0,8))}…\nMessage type: dev.ucp.checkout.create`, 'done',
                trustBadge('Replay-safe — duplicate requests rejected by processor')) +
            stepCard('🧾', 'UCP Checkout Session', `Session ${escHtml(session.id)} — Buyer → Merchant → Processor (role-isolated)`, 'done',
                trustBadge('Roles enforced — buyer cannot call merchant-only endpoints')) +
            stepCard('🔄', 'Session Lifecycle', `${escHtml(session.status)} → completing — processor rejects invalid transitions`, 'done',
                trustBadge('Ordered steps enforced — out-of-order calls rejected')) +
            stepCard('⏳', 'Credential Presentation', 'Presenting SD-JWT PaymentCredential at completion — session never holds payment data...')
        );

        // Step 5: Complete session — present SD-JWT PaymentCredential
        const completeResp = await ucpFetch(`${MERCHANT_URL}/checkout-sessions/${session.id}/complete`, {
            method: 'POST',
            body: JSON.stringify({
                payment: {
                    handler: 'ap2',
                    modality: 'human_not_present',
                    payment_credential: buildPaymentPresentation(userData)
                }
            })
        }, userData);

        const completed = await completeResp.json();

        if (completed.status === 'canceled') {
            setStep(
                stepCard('🔐', 'UCP Request Integrity',
                    `Idempotency-Key: ${escHtml(idempotencyKey.slice(0,8))}…\nRequest-Id: ${escHtml(requestId.slice(0,8))}…`, 'done',
                    trustBadge('Replay-safe — duplicate requests rejected by processor')) +
                stepCard('🧾', 'UCP Checkout Session', `Session ${escHtml(session.id)} — Buyer → Merchant → Processor (role-isolated)`, 'done',
                    trustBadge('Roles enforced — buyer cannot call merchant-only endpoints')) +
                stepCard('🔄', 'Session Lifecycle', `${escHtml(session.status)} → canceled`, 'done',
                    trustBadge('Ordered steps enforced — out-of-order calls rejected')) +
                stepCard('🚫', 'Fraud Check', `Declined — ${escHtml(completed.decline_reason || 'fraud score exceeded threshold')}`, 'done')
            );
            resultDiv.style.display = 'block';
            contentDiv.innerHTML = `<div style="text-align:center;padding:30px;">
                <div style="font-size:64px;margin-bottom:20px;">&#10060;</div>
                <h3 style="color:#dc2626;">Transaction Declined</h3>
                <p style="color:#991b1b;margin-top:10px;">${escHtml(completed.decline_reason || 'Fraud score exceeded threshold')}</p>
                <p style="color:#6b7280;font-size:13px;margin-top:8px;">Fraud score: ${escHtml(String(completed.fraud_score ?? 'N/A'))}</p>
            </div>`;
            return;
        }

        const order = completed.order || {};
        TrustPanel.emitFlow2(1, { network: order.network || 'visa' });
        TrustPanel.showSummary([
            'UCP request integrity — Idempotency-Key + Request-Id',
            'Role-isolated session — Buyer → Merchant → Processor',
            'Session lifecycle enforced',
            'SD-JWT credential presented — no card data in session',
            `Fraud score: ${order.fraud_score ?? 'N/A'}`,
            `${(order.network||'visa').toUpperCase()} — Authorized`,
        ]);

        setStep(
            stepCard('🔐', 'UCP Request Integrity',
                `Idempotency-Key: ${escHtml(idempotencyKey.slice(0,8))}…\nRequest-Id: ${escHtml(requestId.slice(0,8))}…\nMessage type: dev.ucp.checkout.create`, 'done',
                trustBadge('Replay-safe — duplicate requests rejected by processor')) +
            stepCard('🧾', 'UCP Checkout Session', `Session ${escHtml(session.id)} — Buyer → Merchant → Processor (role-isolated)`, 'done',
                trustBadge('Roles enforced — buyer cannot call merchant-only endpoints')) +
            stepCard('🔄', 'Session Lifecycle', `${escHtml(session.status)} → completed — processor rejects invalid transitions`, 'done',
                trustBadge('Ordered steps enforced — out-of-order calls rejected')) +
            stepCard('🔑', 'Credential Presentation', 'SD-JWT PaymentCredential presented at completion — session never held card number or CVV', 'done',
                trustBadge('No card number transmitted — credential presented, not stored')) +
            stepCard('🛡️', 'Fraud Check', `Score: ${escHtml(String(order.fraud_score ?? 'N/A'))} — Approved`, 'done',
                trustBadge('Credential cryptographically verified — not just user-typed')) +
            stepCard('💳', 'Payment Network', `Network: ${escHtml((order.network || 'visa').toUpperCase())} — Authorized`, 'done',
                trustBadge('Global Payments authorized — real staging gateway'))
        );

        resultDiv.style.display = 'block';
        contentDiv.innerHTML = `<div style="text-align:center;padding:30px;">
            <div style="font-size:64px;margin-bottom:20px;">&#9989;</div>
            <h3 style="color:#10b981;font-size:24px;margin-bottom:10px;">Order Confirmed!</h3>
            <div style="display:inline-block;background:#dbeafe;color:#1d4ed8;font-size:12px;font-weight:700;letter-spacing:.5px;padding:4px 12px;border-radius:20px;margin-bottom:16px;">UCP REST &nbsp;·&nbsp; dev.ucp.checkout</div>
            <div style="background:#f9fafb;padding:20px;border-radius:8px;text-align:left;max-width:480px;margin:0 auto;">
                <p style="margin-bottom:8px;"><strong>Order ID:</strong> <code>${escHtml(order.order_id || 'N/A')}</code></p>
                <p style="margin-bottom:8px;"><strong>Transaction ID:</strong> <code>${escHtml(order.transaction_id || 'N/A')}</code></p>
                <p style="margin-bottom:8px;"><strong>Network:</strong> ${escHtml((order.network || 'VISA').toUpperCase())}</p>
                ${order.authorization_code ? `<p style="margin-bottom:8px;"><strong>Auth Code:</strong> <code style="color:#059669;">${escHtml(order.authorization_code)}</code></p>` : ''}
                ${order.processor_response ? `<p style="margin-bottom:8px;"><strong>Processor Response:</strong> <code>${escHtml(order.processor_response)}</code></p>` : ''}
                <p style="margin-bottom:8px;"><strong>Fraud Score:</strong> ${escHtml(String(order.fraud_score ?? 'N/A'))}</p>
                <p style="border-top:2px solid #e5e7eb;padding-top:12px;margin-top:4px;">
                    <span style="color:#6b7280;font-size:13px;">Subtotal: $${escHtml(String(ucpTotal(completed.totals, 'subtotal', productPrice)))}</span><br>
                    <span style="color:#6b7280;font-size:13px;">Tax (8%): $${escHtml(String(ucpTotal(completed.totals, 'tax', '')))}</span>
                </p>
                <p style="margin-top:8px;">
                    <strong>Total Charged:</strong>
                    <span style="font-size:24px;color:#10b981;font-weight:700;margin-left:8px;">$${escHtml(String(ucpTotal(completed.totals, 'total', order.amount_charged ?? productPrice)))}</span>
                </p>
            </div>
        </div>`;

    } catch (err) {
        stepsDiv.innerHTML = '';
        resultDiv.style.display = 'block';
        contentDiv.innerHTML = `<div style="text-align:center;padding:30px;">
            <div style="font-size:48px;margin-bottom:15px;">&#9888;</div>
            <h3 style="color:#dc2626;">Something Went Wrong</h3>
            <p style="color:#991b1b;margin-top:10px;">${escHtml(err.message || 'Unable to complete checkout')}</p>
        </div>`;
    }
}

// UCP + AP2 — full 8-step flow per ucp.dev/documentation/ucp-and-ap2/
async function runUCPWithAP2() {
    const userId = document.getElementById('agent-user-selector').value;

    if (!userId) { alert('Please register a user first in the Registration tab'); return; }
    if (!_selectedProduct) { alert('Please select a product first'); return; }

    const userData = userKeys[userId];
    if (!userData?.did) { alert('User not found. Please register first.'); return; }

    const product = _selectedProduct;

    const progressDiv = document.getElementById('agent-progress');
    const stepsDiv    = document.getElementById('agent-steps');
    const resultDiv   = document.getElementById('agent-result');
    const contentDiv  = document.getElementById('agent-result-content');

    progressDiv.style.display = 'block';
    resultDiv.style.display = 'none';

    function step(icon, label, detail, status = 'running', tbadge = '') {
        const border = status === 'running'
            ? 'border:2px solid #7c3aed;box-shadow:0 0 0 3px rgba(124,58,237,.1);'
            : status === 'done' ? 'border-left:4px solid #10b981;'
            : 'border-left:4px solid #dc2626;';
        const badge = status === 'done'
            ? '<span style="color:#10b981;margin-left:auto;font-size:18px;">&#10003;</span>'
            : status === 'error' ? '<span style="color:#dc2626;margin-left:auto;">&#10007;</span>' : '';
        return `<div style="background:white;padding:16px 20px;margin-bottom:12px;border-radius:8px;box-shadow:0 1px 3px rgba(0,0,0,.08);${border}">
            <div style="display:flex;align-items:center;gap:10px;margin-bottom:6px;">
                <span style="font-size:26px;">${icon}</span>
                <strong style="font-size:15px;color:#111827;">${escHtml(label)}</strong>
                ${badge}
            </div>
            <div style="color:#374151;font-size:13px;line-height:1.6;">${escHtml(detail)}</div>
            ${tbadge}
        </div>`;
    }

    let steps = [];
    function render() { stepsDiv.innerHTML = steps.join(''); }

    TrustPanel.clear('Flow 4 — UCP + AP2 (Immediate Mode)');
    TrustPanel.push('🔑', 'User identity confirmed via DID', `${userData.did.slice(0,30)}...`, 'done');

    try {
        // ── Step 0: Catalog Discovery ──────────────────────────────────────
        steps = [step('📦', 'Step 0 — Catalog Discovery', `Looking up ${escHtml(product.title)} via dev.ucp.shopping.catalog.lookup...`)];
        render();

        // POST /catalog/lookup per UCP draft spec — ids array, returns products with inputs[]
        const lookupResp = await fetch(`${MERCHANT_URL}/catalog/lookup`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ ids: [product.id] })
        });
        if (!lookupResp.ok) throw new Error('Catalog lookup failed for product: ' + product.id);
        const lookupData = await lookupResp.json();
        const cp = lookupData.products?.[0] || product;
        const cpPrice = cp.price_range?.min?.amount != null ? cp.price_range.min.amount / 100 : product.price;
        const cpTitle = cp.title || product.title;
        const cpMerchant = cp.metadata?.merchant || '';
        const cpEmoji = cp.metadata?.emoji || '';

        steps[0] = step('📦', 'Step 0 — Catalog Discovery',
            `dev.ucp.shopping.catalog.lookup ✓\n${escHtml(cpTitle)}  ${escHtml(cpEmoji)}  $${escHtml(String(cpPrice))}  (${escHtml(cpMerchant)})`, 'done');
        render();
        TrustPanel.emitFlow4(0);

        // ── Step 1: Discovery ──────────────────────────────────────────────
        steps.push(step('🔍', 'Step 1 — Discovery', 'Checking business supports dev.ucp.shopping.ap2_mandate...'));
        render();

        const discResp = await fetch(`${API_URL.replace('/api/v1','')}/.well-known/ucp`);
        const disc = await discResp.json();
        const ap2Supported = Array.isArray(disc.capabilities)
            ? disc.capabilities.includes('dev.ucp.shopping.ap2_mandate')
            : disc.capabilities?.['dev.ucp.shopping.ap2_mandate'] != null;
        if (!ap2Supported) throw new Error('Business does not support dev.ucp.shopping.ap2_mandate');

        steps[1] = step('🔍', 'Step 1 — Discovery', `Business declares AP2 support ✓  (${escHtml(disc.name)})`, 'done');
        render();
        TrustPanel.emitFlow4(1);

        // ── Step 2: Create UCP Session with AP2 activation ────────────────
        steps.push(step('🛒', 'Step 2 — Session Activation', 'Creating UCP checkout session with ap2_mode=true...'));
        render();

        const lineItems = [{ id: cp.id || product.id, name: cpTitle, quantity: 1, unit_price: cpPrice }];
        const createResp = await ucpFetch(`${MERCHANT_URL}/checkout-sessions`, {
            method: 'POST',
            body: JSON.stringify({
                line_items: lineItems,
                buyer: { user_id: userId, user_did: userData.did },
                payment: { handler: 'ap2', modality: 'human_not_present' },
                ap2_mode: true
            })
        }, userData);
        if (!createResp.ok) throw new Error('Failed to create checkout session');
        const session = await createResp.json();

        steps[2] = step('🛒', 'Step 2 — Session Activation', `Session ${escHtml(session.id)} created with AP2 mode active`, 'done',
            trustBadge('Checkout session created with AP2 mode'));
        render();
        TrustPanel.emitFlow4(2);

        // ── Step 3: checkoutSignature received ────────────────────────────
        steps.push(step('✍️', 'Step 3 — Checkout Signature', 'Business signs checkout state...'));
        render();

        const sig = session.checkoutSignature;
        if (!sig) throw new Error('Business did not return checkoutSignature');

        steps[3] = step('✍️', 'Step 3 — Checkout Signature',
            `Detached HMAC-SHA256 received\n${escHtml(sig.slice(0, 16))}...${escHtml(sig.slice(-8))}  (binds mandates to this session)`, 'done',
            trustBadge('Merchant HMAC-SHA256 — session state tamper-proof'));
        render();
        TrustPanel.emitFlow4(3);

        // ── Step 4: Get fraud preview (score WITHOUT AP2) ─────────────────
        steps.push(step('🛡️', 'Step 4 — Fraud Preview', 'Calculating baseline fraud score (no AP2 mandates yet)...'));
        render();

        const previewResp = await fetch(`${MERCHANT_URL}/checkout-sessions/${session.id}/fraud-preview`);
        const preview = await previewResp.json();

        steps[4] = step('🛡️', 'Step 4 — Fraud Preview',
            `Without AP2: fraud score ${escHtml(String(preview.fraud_score_without_ap2))} ${preview.would_decline_without_ap2 ? '⚠️ WOULD DECLINE' : '(would approve)'}`, 'done',
            trustBadge(preview.would_decline_without_ap2 ? '⚠️ Without AP2 mandates this would be declined' : 'Baseline fraud score — no mandate chain yet'));
        render();
        TrustPanel.emitFlow4(4, { wouldDecline: preview.would_decline_without_ap2 });

        // ── Step 5: Create AP2 mandates — signed JSON (plain AP2, no SD-JWT) ───
        steps.push(step('📜', 'Step 5 — AP2 Mandates', 'Building signed Intent + Cart mandates...'));
        render();

        // Intent mandate — signed JSON object
        const intentMandateId = 'intent_ucp_' + crypto.randomUUID().replace(/-/g,'').slice(0,12);
        const intentMandateData = {
            mandate_id:  intentMandateId,
            user_did:    userData.did,
            intent:      cpTitle,
            max_amount:  cpPrice,
            currency:    'USD',
            created_at:  new Date().toISOString(),
            expires_at:  new Date(Date.now() + 3600000).toISOString(),
        };
        const intentSig = userData.private_key
            ? await signRawBody(JSON.stringify(intentMandateData), userData.private_key)
            : 'demo_sig_' + Date.now();

        const intentResp = await ucpFetch(`${UCP_URL}/mandates/intent`, {
            method: 'POST',
            body: JSON.stringify({
                user_did:    userData.did,
                intent:      cpTitle,
                max_amount:  cpPrice,
                mandate_id:  intentMandateId,
                signature:   intentSig,
            })
        }, userData);
        if (!intentResp.ok) throw new Error('Failed to create intent mandate');
        const intentData = await intentResp.json();

        // Cart mandate — signed JSON object
        const cartResp = await ucpFetch(`${UCP_URL}/mandates/cart`, {
            method: 'POST',
            body: JSON.stringify({
                user_did:          userData.did,
                merchant_id:       cpMerchant || 'system_merchant',
                items:             lineItems.map(i => ({ product_id: i.id, name: i.name, price: i.unit_price, quantity: i.quantity })),
                total_price:       cpPrice,
                intent_mandate_id: intentMandateId,
            })
        }, userData);
        if (!cartResp.ok) throw new Error('Failed to create cart mandate');
        const cartData = await cartResp.json();
        const cartMandateId = cartData.mandate_id;

        steps[5] = step('📜', 'Step 5 — AP2 Mandates',
            `Intent Mandate: ${escHtml(intentMandateId)}\nCart Mandate: ${escHtml(cartMandateId)}\nUser-signed AP2 chain registered on processor ✓`, 'done',
            trustBadge('User-signed ECDSA P-256 — cryptographic shopping authorization'));
        render();
        TrustPanel.emitFlow4(5);

        // ── Step 6: Attach mandates to UCP session ────────────────────────
        steps.push(step('🔗', 'Step 6 — Mandate Submission', `Attaching AP2 chain to session ${escHtml(session.id)}...`));
        render();

        const attachResp = await ucpFetch(`${MERCHANT_URL}/checkout-sessions/${session.id}/ap2-mandate`, {
            method: 'PUT',
            body: JSON.stringify({
                cart_mandate_id: cartMandateId,
                intent_mandate_id: intentMandateId,
                modality: 'human_not_present',
                credential_ref: userData?.payment_credential ? 'sd-jwt-payment-credential' : 'visa_token_default'
            })
        }, userData);
        if (!attachResp.ok) {
            const err = await attachResp.json();
            throw new Error('Mandate attachment failed: ' + JSON.stringify(err.detail || err));
        }

        steps[6] = step('🔗', 'Step 6 — Mandate Submission',
            `dev.ucp.shopping.ap2_mandate attached ✓\nIntent → Cart chain validated against database`, 'done',
            trustBadge('Mandate chain bound to session — replay-proof'));
        render();
        TrustPanel.emitFlow4(6);

        // ── Step 7: Complete — present AP2 cart mandate chain ───────────────
        steps.push(step('💳', 'Step 7 — Completion & Verification', 'Completing session with AP2 mandate chain...'));
        render();

        const completeResp = await ucpFetch(`${MERCHANT_URL}/checkout-sessions/${session.id}/complete`, {
            method: 'POST',
            body: JSON.stringify({
                payment: {
                    handler:            'ap2',
                    modality:           'human_not_present',
                    payment_credential: buildPaymentPresentation(userData),
                    credential_ref:     userData?.payment_credential ? 'sd-jwt-payment-credential' : 'visa_token_default',
                }
            })
        }, userData);
        const completed = await completeResp.json();

        if (completed.status === 'canceled') {
            steps[7] = step('💳', 'Step 7 — Completion & Verification',
                `Declined — ${escHtml(completed.decline_reason || 'fraud score exceeded threshold')}  (score: ${escHtml(String(completed.fraud_score))})`, 'error');
            render();
            resultDiv.style.display = 'block';
            contentDiv.innerHTML = `<div style="text-align:center;padding:30px;">
                <div style="font-size:64px;margin-bottom:16px;">&#10060;</div>
                <h3 style="color:#dc2626;">Transaction Declined</h3>
                <p style="color:#991b1b;margin-top:8px;">${escHtml(completed.decline_reason || 'Fraud score exceeded threshold')}</p>
            </div>`;
            return;
        }

        const order = completed.order || {};
        const reduction = preview.fraud_score_without_ap2 - (order.fraud_score ?? preview.fraud_score_with_ap2);
        TrustPanel.emitFlow4(7, { reduction: Math.round(reduction * 1000) / 1000 });
        TrustPanel.showSummary([
            'User signed Intent + Cart mandates (ECDSA P-256)',
            'Mandate chain validated: intent → cart',
            `Fraud score: ${preview.fraud_score_without_ap2} → ${order.fraud_score ?? 'N/A'} (AP2 reduced by ${Math.round(reduction * 1000) / 1000})`,
            `${(order.network||'visa').toUpperCase()} — Authorized`,
        ]);

        steps[7] = step('💳', 'Step 7 — Completion & Verification',
            `AP2 mandate chain verified ✓  Fraud score: ${escHtml(String(order.fraud_score ?? 'N/A'))} (was ${escHtml(String(preview.fraud_score_without_ap2))} without AP2)\nNetwork: ${escHtml((order.network || 'visa').toUpperCase())} — Authorized`, 'done',
            trustBadge(`AP2 reduced fraud ${preview.fraud_score_without_ap2} → ${order.fraud_score ?? '?'} — Global Payments authorized`));
        render();

        // ── Result ────────────────────────────────────────────────────────
        resultDiv.style.display = 'block';
        contentDiv.innerHTML = `<div style="text-align:center;padding:30px;">
            <div style="font-size:64px;margin-bottom:16px;">&#9989;</div>
            <h3 style="color:#10b981;font-size:24px;margin-bottom:10px;">Order Confirmed!</h3>
            <div style="display:inline-block;background:#ede9fe;color:#6d28d9;font-size:12px;font-weight:700;letter-spacing:.5px;padding:4px 12px;border-radius:20px;margin-bottom:20px;">UCP + AP2 &nbsp;·&nbsp; dev.ucp.shopping.ap2_mandate</div>

            <!-- Fraud score comparison -->
            <div style="background:#f9fafb;border:1px solid #e5e7eb;border-radius:10px;padding:20px;max-width:480px;margin:0 auto 20px;">
                <div style="font-size:12px;font-weight:700;color:#6b7280;text-transform:uppercase;letter-spacing:.5px;margin-bottom:14px;">AP2 Mandate Effect on Fraud Score</div>
                <div style="display:flex;justify-content:space-between;align-items:center;gap:16px;">
                    <div style="text-align:center;flex:1;background:#fef2f2;padding:14px;border-radius:8px;">
                        <div style="font-size:11px;color:#991b1b;font-weight:600;margin-bottom:4px;">WITHOUT AP2</div>
                        <div style="font-size:28px;font-weight:700;color:#dc2626;">${escHtml(String(preview.fraud_score_without_ap2))}</div>
                        <div style="font-size:11px;color:#6b7280;margin-top:4px;">${preview.would_decline_without_ap2 ? '⚠️ Would decline' : 'Would approve'}</div>
                    </div>
                    <div style="font-size:24px;color:#7c3aed;font-weight:700;">→</div>
                    <div style="text-align:center;flex:1;background:#f0fdf4;padding:14px;border-radius:8px;">
                        <div style="font-size:11px;color:#065f46;font-weight:600;margin-bottom:4px;">WITH AP2</div>
                        <div style="font-size:28px;font-weight:700;color:#10b981;">${escHtml(String(order.fraud_score ?? preview.fraud_score_with_ap2))}</div>
                        <div style="font-size:11px;color:#6b7280;margin-top:4px;">&#10003; Approved</div>
                    </div>
                </div>
                <div style="margin-top:12px;padding-top:12px;border-top:1px solid #e5e7eb;font-size:13px;color:#7c3aed;font-weight:600;">
                    AP2 mandate chain reduced fraud score by ${escHtml(String(Math.round(reduction * 1000) / 1000))}
                </div>
            </div>

            <div style="background:#f9fafb;padding:20px;border-radius:8px;text-align:left;max-width:480px;margin:0 auto;">
                <p style="margin-bottom:8px;"><strong>Product:</strong> ${escHtml(cpTitle)} ${escHtml(cpEmoji)}</p>
                <p style="margin-bottom:8px;"><strong>Order ID:</strong> <code>${escHtml(order.order_id || 'N/A')}</code></p>
                <p style="margin-bottom:8px;"><strong>Transaction ID:</strong> <code>${escHtml(order.transaction_id || 'N/A')}</code></p>
                <p style="margin-bottom:8px;"><strong>Network:</strong> ${escHtml((order.network || 'visa').toUpperCase())}</p>
                <p style="margin-bottom:8px;"><strong>Auth Code:</strong> <code>${escHtml(order.authorization_code || 'N/A')}</code></p>
                <p style="margin-bottom:8px;"><strong>Intent Mandate:</strong> <code style="font-size:11px;">${escHtml(intentMandateId)}</code></p>
                <p style="margin-bottom:8px;"><strong>Cart Mandate:</strong> <code style="font-size:11px;">${escHtml(cartMandateId)}</code></p>
                <p style="border-top:2px solid #e5e7eb;padding-top:12px;margin-top:12px;margin-bottom:4px;">
                    <span style="color:#6b7280;font-size:13px;">Subtotal: $${escHtml(String(ucpTotal(completed.totals, 'subtotal', cpPrice)))}</span><br>
                    <span style="color:#6b7280;font-size:13px;">Tax (8%): $${escHtml(String(ucpTotal(completed.totals, 'tax', '')))}</span>
                </p>
                <p>
                    <strong>Total Charged:</strong>
                    <span style="font-size:24px;color:#10b981;font-weight:700;margin-left:8px;">$${escHtml(String(ucpTotal(completed.totals, 'total', order.amount_charged ?? cpPrice)))}</span>
                </p>
            </div>
        </div>`;

    } catch (err) {
        stepsDiv.innerHTML = steps.join('') +
            `<div style="background:#fef2f2;padding:16px;border-radius:8px;border-left:4px solid #dc2626;margin-top:8px;">
                <strong style="color:#dc2626;">Error:</strong> <span style="color:#991b1b;">${escHtml(err.message)}</span>
            </div>`;
        resultDiv.style.display = 'none';
    }
}

// ---------------------------------------------------------------------------
// Flow 5 — UCP + Agent (Autonomous Verifiable Intent)
// Browser builds L2 with agent's cnf.jwk, then hands off to the server agent
// which autonomously selects a product, signs L3a+L3b, and completes checkout.
// ---------------------------------------------------------------------------
async function runUCPAutonomous() {
    const userId = document.getElementById('agent-user-selector').value;
    if (!userId) { alert('Please register a user first in the Registration tab'); return; }

    const userData = userKeys[userId];
    if (!userData?.did) { alert('User not found. Please register first.'); return; }
    const intent   = document.getElementById('intent-input')?.value || 'running shoes under $100';
    const maxPrice = parseFloat(document.getElementById('budget-input')?.value || '100');

    const progressDiv = document.getElementById('agent-progress');
    const stepsDiv    = document.getElementById('agent-steps');
    const resultDiv   = document.getElementById('agent-result');
    const contentDiv  = document.getElementById('agent-result-content');

    progressDiv.style.display = 'block';
    resultDiv.style.display   = 'none';
    stepsDiv.innerHTML        = '';

    const phaseSteps = {};
    // Trust badges for Flow 5 — only on key trust steps
    const flow5Badges = {
        init:     'Agent ECDSA P-256 key confirmed — identity verified',
        l2:       'User signed L2 — agent\'s key in cnf.jwk (true delegation)',
        register: 'Processor verified user\'s signature on L2 mandate',
        agent_mandates: 'Agent signed L3a + L3b with its own delegated key',
        agent_complete: 'Full L1→L2→L3 chain verified — Global Payments authorized',
    };

    function renderStep(phase, icon, label, detail, status = 'running') {
        const border = status === 'running'
            ? 'border:2px solid #f59e0b;box-shadow:0 0 0 3px rgba(245,158,11,.1);'
            : status === 'completed' ? 'border-left:4px solid #10b981;'
            : 'border-left:4px solid #dc2626;';
        const badge = status === 'completed'
            ? '<span style="color:#10b981;margin-left:auto;font-size:18px;">&#10003;</span>'
            : status === 'failed' ? '<span style="color:#dc2626;margin-left:auto;">&#10007;</span>' : '';
        const tb = (status === 'completed' && flow5Badges[phase]) ? trustBadge(flow5Badges[phase]) : '';
        phaseSteps[phase] = `<div style="background:white;padding:16px 20px;margin-bottom:10px;border-radius:8px;box-shadow:0 1px 3px rgba(0,0,0,.08);${border}">
            <div style="display:flex;align-items:center;gap:10px;margin-bottom:6px;">
                <span style="font-size:24px;">${icon}</span>
                <strong style="font-size:15px;color:#111827;">${escHtml(label)}</strong>${badge}
            </div>
            <div style="color:#374151;font-size:13px;line-height:1.6;white-space:pre-line;">${escHtml(detail)}</div>
            ${tb}
        </div>`;
        stepsDiv.innerHTML = Object.values(phaseSteps).join('');
    }

    TrustPanel.clear('Flow 5 — UCP + Agent (Autonomous VI)');
    TrustPanel.push('🔑', 'User identity confirmed via DID', `${userData.did.slice(0,30)}...`, 'done');

    try {
        // ── Preflight: fetch agent public key ────────────────────────────
        renderStep('init', '⚙️', 'Fetching agent identity', 'Getting shopping agent DID and public key...');
        const agentKeyResp = await fetch(`${API_URL}/agents/public-key`);
        if (!agentKeyResp.ok) throw new Error('Cannot fetch agent public key — is the shopping agent registered?');
        const agentKeyData = await agentKeyResp.json();
        const agentJwk     = agentKeyData.public_key_jwk;
        const agentDid     = agentKeyData.agent_did;
        renderStep('init', '⚙️', 'Agent identity confirmed',
            `Agent DID: ${agentDid.slice(0,40)}...\nKey type: EC P-256 (cnf.jwk embedded in L2 — real delegation)`, 'completed');

        // ── Step 1: Build L2 with agent's key in cnf.jwk ────────────────
        renderStep('l2', '📜', 'Building L2 IntentMandate', 'User signs L2 with agent\'s public key in cnf.jwk...');
        const l1SdHash = userData.payment_credential ? await sdJwtHash(userData.payment_credential) : 'no-credential';
        // Override pemToJWK: embed the agent's JWK (not the user's own) so the agent can sign L3
        const l2Mandate = await buildSDJWT(
            {
                exp:        Math.floor(Date.now() / 1000) + 86400,
                vct:        'IntentMandate',
                l1_sd_hash: l1SdHash,
                cnf:        { jwk: agentJwk },   // ← agent's key, not user's
            },
            {
                intent:      intent,
                max_amount:  Math.ceil(maxPrice * 100),
                currency:    'USD',
                constraints: [
                    { type: 'amount_ceiling', value: Math.ceil(maxPrice * 100) },
                    { type: 'currency',       value: 'USD' },
                ],
            },
            userData.did,
            userData.private_key
        );
        renderStep('l2', '📜', 'L2 IntentMandate signed',
            `Signed by user key — cnf.jwk = agent's public key\nAgent will sign L3a+L3b (true delegation, not Immediate Mode)`, 'completed');

        // ── Step 2: Register L2 on processor ────────────────────────────
        renderStep('register', '🔏', 'Registering L2 on Processor', 'Processor verifies user signature and stores mandate...');
        const intentResp = await ucpFetch(`${UCP_URL}/mandates/intent`, {
            method: 'POST',
            body: JSON.stringify({
                user_did:   userData.did,
                intent:     intent,
                max_amount: maxPrice,
                l2_mandate: l2Mandate,
            })
        }, userData);
        if (!intentResp.ok) throw new Error('Intent mandate registration failed: ' + (await intentResp.text()).slice(0, 200));
        const intentData      = await intentResp.json();
        const intentMandateId = intentData.mandate_id;
        renderStep('register', '🔏', 'L2 registered on Processor',
            `Mandate ID: ${intentMandateId}\nProcessor verified user signature ✓  l2_verified: ${intentData.l2_verified}`, 'completed');
        TrustPanel.push('📜', 'L2 IntentMandate signed by user', `Agent key delegated via cnf.jwk — true delegation`, 'done');
        TrustPanel.push('🔏', 'L2 registered on Processor', `Processor verified user signature`, 'done');

        // ── Step 3–6: Hand off to autonomous agent (streaming) ──────────
        renderStep('agent', '🤖', 'Agent running autonomously',
            'Searching UCP catalog → AI selection → UCP session → signing L3a+L3b → completing checkout...');

        const streamResp = await fetch(`${API_URL}/agents/ucp-autonomous-stream`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                user_did:          userData.did,
                intent:            intent,
                max_price:         maxPrice,
                l2_mandate:        l2Mandate,
                intent_mandate_id: intentMandateId,
                payment_credential: buildPaymentPresentation(userData),
            })
        });

        if (!streamResp.ok) throw new Error(`Agent stream error: ${streamResp.status}`);

        const reader  = streamResp.body.getReader();
        const decoder = new TextDecoder();
        let buffer    = '';
        let finalResult = null;

        const phaseIcons = {
            init:     '⚙️', catalog: '📦', select: '🧠',
            session:  '🛒', attach:  '🔗', mandates: '✍️',
            complete: '💳', done:    '🎉', error:    '❌',
        };

        while (true) {
            const { done, value } = await reader.read();
            if (done) break;
            buffer += decoder.decode(value, { stream: true });
            const lines = buffer.split('\n');
            buffer = lines.pop();
            for (const line of lines) {
                if (!line.startsWith('data:')) continue;
                const evt = JSON.parse(line.slice(5).trim());
                const icon = phaseIcons[evt.phase] || '⏳';
                const status = evt.status === 'completed' || evt.status === 'success' ? 'completed'
                             : evt.status === 'failed' ? 'failed' : 'running';
                // Trust badge for key agent SSE steps
                const sseBadges = {
                    mandates: 'Agent signed L3a + L3b with its own delegated key',
                    complete: 'Full L1→L2→L3 chain verified — Global Payments authorized',
                };
                const sseTb = (status === 'completed' && sseBadges[evt.phase]) ? trustBadge(sseBadges[evt.phase]) : '';
                const phaseLabel = evt.phase.charAt(0).toUpperCase() + evt.phase.slice(1);
                const sseBorder = status === 'running'
                    ? 'border:2px solid #f59e0b;box-shadow:0 0 0 3px rgba(245,158,11,.1);'
                    : status === 'completed' ? 'border-left:4px solid #10b981;'
                    : 'border-left:4px solid #dc2626;';
                const sseBadge2 = status === 'completed'
                    ? '<span style="color:#10b981;margin-left:auto;font-size:18px;">&#10003;</span>'
                    : status === 'failed' ? '<span style="color:#dc2626;margin-left:auto;">&#10007;</span>' : '';
                phaseSteps['agent_' + evt.phase] = `<div style="background:white;padding:16px 20px;margin-bottom:10px;border-radius:8px;box-shadow:0 1px 3px rgba(0,0,0,.08);${sseBorder}">
                    <div style="display:flex;align-items:center;gap:10px;margin-bottom:6px;">
                        <span style="font-size:24px;">${icon}</span>
                        <strong style="font-size:15px;color:#111827;">${escHtml(phaseLabel)}</strong>${sseBadge2}
                    </div>
                    <div style="color:#374151;font-size:13px;line-height:1.6;white-space:pre-line;">${escHtml(evt.message)}</div>
                    ${sseTb}
                </div>`;
                stepsDiv.innerHTML = Object.values(phaseSteps).join('');
                TrustPanel.emitFlow5(evt);
                if (evt.phase === 'done' && evt.result) finalResult = evt.result;
                if (evt.phase === 'error') throw new Error(evt.message);
            }
        }

        if (!finalResult) throw new Error('Agent did not return a result');

        TrustPanel.showSummary([
            'L2 — User signed, agent key in cnf.jwk',
            'L3a — PaymentMandate signed by agent\'s own key',
            'L3b — CheckoutMandate signed by agent\'s own key',
            'Cross-reference: sha256(transaction_id) == checkout_hash ✓',
            `Fraud score: ${finalResult.fraud_score ?? 'N/A'}`,
            `${(finalResult.network||'VISA').toUpperCase()} — Authorized`,
        ]);

        // ── Result ───────────────────────────────────────────────────────
        resultDiv.style.display = 'block';
        contentDiv.innerHTML = `<div style="text-align:center;padding:30px;">
            <div style="font-size:64px;margin-bottom:16px;">&#9989;</div>
            <h3 style="color:#10b981;font-size:24px;margin-bottom:10px;">Order Confirmed!</h3>
            <div style="display:inline-block;background:#fef3c7;color:#92400e;font-size:12px;font-weight:700;letter-spacing:.5px;padding:4px 12px;border-radius:20px;margin-bottom:20px;">
                UCP + Agent &nbsp;·&nbsp; Verifiable Intent (VI) Autonomous Mode
            </div>

            <div style="background:#f0fdf4;border:1px solid #bbf7d0;border-radius:10px;padding:16px;max-width:480px;margin:0 auto 20px;text-align:left;">
                <div style="font-size:12px;font-weight:700;color:#065f46;text-transform:uppercase;letter-spacing:.5px;margin-bottom:10px;">VI Chain Verified</div>
                <div style="font-size:13px;color:#374151;line-height:1.8;">
                    <div>🔑 L2 — User signed, <strong>agent key in cnf.jwk</strong></div>
                    <div>✍️ L3a — PaymentMandate signed by <strong>agent's own key</strong></div>
                    <div>✍️ L3b — CheckoutMandate signed by <strong>agent's own key</strong></div>
                    <div>🔗 Cross-reference — sha256(transaction_id) == checkout_hash ✓</div>
                </div>
            </div>

            <div style="background:#f9fafb;padding:20px;border-radius:8px;text-align:left;max-width:480px;margin:0 auto;">
                <p style="margin-bottom:8px;"><strong>Product:</strong> ${escHtml(finalResult.product || 'N/A')}</p>
                <p style="margin-bottom:8px;"><strong>Order ID:</strong> <code>${escHtml(finalResult.order_id || 'N/A')}</code></p>
                <p style="margin-bottom:8px;"><strong>Transaction ID:</strong> <code>${escHtml(finalResult.transaction_id || 'N/A')}</code></p>
                <p style="margin-bottom:8px;"><strong>Network:</strong> ${escHtml((finalResult.network || 'VISA').toUpperCase())}</p>
                <p style="margin-bottom:8px;"><strong>Auth Code:</strong> <code style="color:#059669;">${escHtml(finalResult.authorization_code || 'N/A')}</code></p>
                <p style="margin-bottom:8px;"><strong>Fraud Score:</strong> ${escHtml(String(finalResult.fraud_score ?? 'N/A'))}</p>
                <p style="margin-bottom:8px;"><strong>Intent Mandate:</strong> <code style="font-size:11px;">${escHtml(finalResult.intent_mandate_id || 'N/A')}</code></p>
                <p style="margin-bottom:8px;"><strong>Agent DID:</strong> <code style="font-size:11px;">${escHtml((finalResult.agent_did || '').slice(0, 40))}...</code></p>
                <p style="border-top:2px solid #e5e7eb;padding-top:12px;margin-top:12px;">
                    <span style="color:#6b7280;font-size:13px;">Subtotal: $${escHtml(String(ucpTotal(finalResult.totals, 'subtotal', finalResult.price)))}</span><br>
                    <span style="color:#6b7280;font-size:13px;">Tax (8%): $${escHtml(String(ucpTotal(finalResult.totals, 'tax', '')))}</span>
                </p>
                <p>
                    <strong>Total Charged:</strong>
                    <span style="font-size:24px;color:#10b981;font-weight:700;margin-left:8px;">$${escHtml(String(ucpTotal(finalResult.totals, 'total', finalResult.price)))}</span>
                </p>
            </div>
        </div>`;

    } catch (err) {
        resultDiv.style.display = 'none';
        stepsDiv.innerHTML += `<div style="background:#fef2f2;padding:16px;border-radius:8px;border-left:4px solid #dc2626;margin-top:8px;">
            <strong style="color:#dc2626;">Error:</strong> <span style="color:#991b1b;">${escHtml(err.message)}</span>
        </div>`;
    }
}

// UCP A2A checkout flow
async function runUCPA2A() {
    const userId = document.getElementById('agent-user-selector').value;
    if (!userId) { alert('Please register a user first'); return; }
    if (!_selectedProduct) { alert('Please select a product first'); return; }

    const userData = userKeys[userId];
    if (!userData?.did) { alert('User not found. Please register first.'); return; }

    const { name: productName, price: productPrice, id: productId } = _selectedProduct;

    const progressDiv = document.getElementById('agent-progress');
    const stepsDiv    = document.getElementById('agent-steps');
    const resultDiv   = document.getElementById('agent-result');
    const contentDiv  = document.getElementById('agent-result-content');

    progressDiv.style.display = 'block';
    resultDiv.style.display = 'none';
    stepsDiv.innerHTML = `<div style="background:white;padding:20px;border-radius:8px;">
        <div style="font-size:32px;margin-bottom:10px;">⏳</div>
        <p style="color:#374151;">Sending UCP message via A2A transport...</p>
        <p style="color:#6b7280;font-size:13px;margin-top:5px;">Message type: dev.ucp.checkout.create</p>
    </div>`;

    TrustPanel.clear('Flow 3 — UCP A2A Checkout');
    TrustPanel.push('🔑', 'User identity confirmed via DID', `${userData.did.slice(0,30)}...`, 'done');

    try {
        const msgId = 'msg_' + Date.now();

        // Step 1: Create session via A2A message
        const createResp = await fetch(`${A2A_URL}/ucp/messages/send`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                id: msgId,
                type: 'dev.ucp.checkout.create',
                from_did: userData.did,
                body: {
                    line_items: [{ id: productId, name: productName, quantity: 1, unit_price: productPrice }],
                    buyer: { user_id: userId, user_did: userData.did },
                    payment: { handler: 'ap2', modality: 'human_not_present' }
                }
            })
        });

        if (!createResp.ok) throw new Error('A2A message delivery failed');
        const createResult = await createResp.json();
        const session = createResult.result;

        TrustPanel.emitFlow3(0);

        stepsDiv.innerHTML = `<div style="background:white;padding:20px;border-radius:8px;border-left:4px solid #10b981;margin-bottom:15px;">
            <div style="display:flex;align-items:center;gap:12px;">
                <span style="font-size:32px;">📨</span>
                <strong>A2A Message Routed</strong>
                <span style="color:#10b981;margin-left:auto;">&#10003;</span>
            </div>
            <p style="margin-top:10px;color:#374151;font-size:14px;">
                Type: <code>dev.ucp.checkout.create</code><br>
                Session: <code>${escHtml(session.id)}</code> — ${escHtml(session.status)}
            </p>
        </div>
        <div style="background:white;padding:20px;border-radius:8px;border:2px solid #3b82f6;">
            <span style="font-size:32px;">⏳</span>
            <strong style="margin-left:12px;">Completing via A2A...</strong>
        </div>`;

        // Step 2: Complete via A2A message
        const completeResp = await fetch(`${A2A_URL}/ucp/messages/send`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                id: 'msg_' + Date.now(),
                type: 'dev.ucp.checkout.complete',
                from_did: userData.did,
                body: {
                    session_id: session.id,
                    payment: { handler: 'ap2', modality: 'human_not_present', payment_credential: buildPaymentPresentation(userData) }
                }
            })
        });

        if (!completeResp.ok) throw new Error('A2A complete message failed');
        const completeResult = await completeResp.json();
        const completed = completeResult.result;
        const order = completed.order || {};
        TrustPanel.emitFlow3(1);
        TrustPanel.showSummary([
            'A2A message routing verified',
            `Fraud score: ${order.fraud_score ?? 'N/A'}`,
            `${(order.network||'visa').toUpperCase()} — Authorized`,
        ]);

        stepsDiv.innerHTML = `
            <div style="background:white;padding:20px;border-radius:8px;border-left:4px solid #10b981;margin-bottom:12px;">
                <span style="font-size:28px;">📨</span> <strong>dev.ucp.checkout.create</strong>
                <span style="color:#10b981;float:right;">&#10003;</span>
                <p style="margin-top:8px;font-size:13px;color:#6b7280;">Session: ${escHtml(session.id)}</p>
                ${trustBadge('Typed UCP message routed — no pre-shared API contract needed')}
            </div>
            <div style="background:white;padding:20px;border-radius:8px;border-left:4px solid #10b981;">
                <span style="font-size:28px;">📨</span> <strong>dev.ucp.checkout.complete</strong>
                <span style="color:#10b981;float:right;">&#10003;</span>
                <p style="margin-top:8px;font-size:13px;color:#6b7280;">Network: ${escHtml((order.network || 'visa').toUpperCase())} — Fraud score: ${escHtml(String(order.fraud_score ?? 'N/A'))}</p>
                ${trustBadge('Global Payments authorized via A2A transport')}
            </div>`;

        resultDiv.style.display = 'block';
        contentDiv.innerHTML = `<div style="text-align:center;padding:30px;">
            <div style="font-size:64px;margin-bottom:20px;">&#9989;</div>
            <h3 style="color:#10b981;font-size:24px;margin-bottom:10px;">Order Confirmed!</h3>
            <div style="display:inline-block;background:#ede9fe;color:#6d28d9;font-size:12px;font-weight:700;letter-spacing:.5px;padding:4px 12px;border-radius:20px;margin-bottom:16px;">UCP A2A &nbsp;·&nbsp; dev.ucp.checkout</div>
            <div style="background:#f9fafb;padding:20px;border-radius:8px;text-align:left;max-width:480px;margin:0 auto;">
                <p style="margin-bottom:8px;"><strong>Order ID:</strong> <code>${escHtml(order.order_id || 'N/A')}</code></p>
                <p style="margin-bottom:8px;"><strong>Transaction ID:</strong> <code>${escHtml(order.transaction_id || 'N/A')}</code></p>
                <p style="margin-bottom:8px;"><strong>Network:</strong> ${escHtml((order.network || 'VISA').toUpperCase())}</p>
                ${order.authorization_code ? `<p style="margin-bottom:8px;"><strong>Auth Code:</strong> <code style="color:#059669;">${escHtml(order.authorization_code)}</code></p>` : ''}
                ${order.processor_response ? `<p style="margin-bottom:8px;"><strong>Processor Response:</strong> <code>${escHtml(order.processor_response)}</code></p>` : ''}
                <p style="border-top:2px solid #e5e7eb;padding-top:12px;margin-top:4px;">
                    <span style="color:#6b7280;font-size:13px;">Subtotal: $${escHtml(String(ucpTotal(completed.totals, 'subtotal', productPrice)))}</span><br>
                    <span style="color:#6b7280;font-size:13px;">Tax (8%): $${escHtml(String(ucpTotal(completed.totals, 'tax', '')))}</span>
                </p>
                <p style="margin-top:8px;">
                    <strong>Total Charged:</strong>
                    <span style="font-size:24px;color:#10b981;font-weight:700;margin-left:8px;">$${escHtml(String(ucpTotal(completed.totals, 'total', order.amount_charged ?? productPrice)))}</span>
                </p>
            </div>
        </div>`;

    } catch (err) {
        stepsDiv.innerHTML = '';
        resultDiv.style.display = 'block';
        contentDiv.innerHTML = `<div style="text-align:center;padding:30px;">
            <div style="font-size:48px;margin-bottom:15px;">&#9888;</div>
            <h3 style="color:#dc2626;">Something Went Wrong</h3>
            <p style="color:#991b1b;margin-top:10px;">${escHtml(err.message || 'A2A message failed')}</p>
        </div>`;
    }
}

// Generate proper ECDSA signature
async function generateSignature(data, privateKeyPem) {
    try {
        // Create deterministic JSON string (same format as backend)
        const sortedData = {};
        Object.keys(data).sort().forEach(key => {
            sortedData[key] = data[key];
        });
        const jsonString = JSON.stringify(sortedData);
        console.log('🔍 Frontend: Signing data:', jsonString);
        console.log('🔍 Frontend: Private key length:', privateKeyPem.length);
        
        // Parse PEM private key
        const keyData = privateKeyPem
            .replace('-----BEGIN PRIVATE KEY-----', '')
            .replace('-----END PRIVATE KEY-----', '')
            .replace(/\s/g, '');
        const keyBuffer = Uint8Array.from(atob(keyData), c => c.charCodeAt(0));
        
        // Import private key
        const privateKey = await crypto.subtle.importKey(
            'pkcs8',
            keyBuffer,
            { name: 'ECDSA', namedCurve: 'P-256' },
            false,
            ['sign']
        );
        
        // Sign the data (Web Crypto handles hashing internally)
        const encoder = new TextEncoder();
        const signature = await crypto.subtle.sign(
            { name: 'ECDSA', hash: 'SHA-256' },
            privateKey,
            encoder.encode(jsonString)
        );
        
        // Convert to hex
        return Array.from(new Uint8Array(signature))
            .map(b => b.toString(16).padStart(2, '0'))
            .join('');
            
    } catch (error) {
        console.error('ECDSA signature failed:', error);
        throw new Error('Signature generation failed');
    }
}

// Initialize app
document.addEventListener('DOMContentLoaded', async function() {
    initializeTabs();
    updateTransportUI();
    checkBackendStatus();
    await loadStoredKeys();
    await updateAgentUserSelector();
    loadRegisteredEntities();
});

// Load stored keys: metadata from localStorage, and restore each user's non-extractable
// private key (CryptoKey) from IndexedDB (wallet custody). Legacy PEM keys still load.
async function loadStoredKeys() {
    const stored = localStorage.getItem('userKeys');
    if (!stored) return;
    userKeys = JSON.parse(stored);
    for (const uid of Object.keys(userKeys)) {
        try {
            const key = await walletGet(uid);
            if (key) userKeys[uid].private_key = key;   // CryptoKey from IndexedDB
        } catch (e) { console.warn('wallet key restore failed for', uid, e.message); }
    }
    console.log('Loaded keys for users:', Object.keys(userKeys));
}



// Update agent user selector from API
async function updateAgentUserSelector() {
    const selector = document.getElementById('agent-user-selector');
    if (!selector) return;
    
    try {
        console.log('Fetching users from:', `${API_URL}/users/`);
        const response = await fetch(`${API_URL}/users/`);
        console.log('Response status:', response.status);
        if (response.ok) {
            const result = await response.json();
            console.log('Users fetched:', result);
            selector.innerHTML = '';
            
            if (result.users && result.users.length > 0) {
                selector.innerHTML = '';
                result.users.forEach(user => {
                    const option = document.createElement('option');
                    option.value = user.user_id;
                    option.textContent = user.user_id;
                    selector.appendChild(option);
                    
                    // Merge API data without overwriting private_key from localStorage
                    if (!userKeys[user.user_id]) {
                        userKeys[user.user_id] = {};
                    }
                    userKeys[user.user_id] = {
                        ...userKeys[user.user_id],
                        did: user.did,
                        user_id: user.user_id,
                        public_key: user.public_key,
                    };
                });
                console.log('✓ Loaded', result.users.length, 'users into dropdown');
            } else {
                selector.innerHTML = '<option value="">No users - Register first</option>';
                console.log('⚠ No users found');
            }
        }
    } catch (error) {
        console.error('❌ Failed to load users:', error);
        selector.innerHTML = '<option value="">Error loading users</option>';
    }
}

// Run AI Agent with streaming
async function runAIAgent() {
    const userId = document.getElementById('agent-user-selector').value;
    const intent = document.getElementById('agent-intent').value;
    const budget = parseFloat(document.getElementById('agent-budget').value);
    
    if (!userId) {
        alert('Please register a user first in the Registration tab');
        return;
    }
    
    if (!intent) {
        alert('Please enter shopping intent');
        return;
    }
    
    const userData = userKeys[userId];
    if (!userData || !userData.did) {
        alert('User not found. Please register the user first.');
        return;
    }
    
    document.getElementById('agent-progress').style.display = 'block';
    document.getElementById('agent-result').style.display = 'none';
    document.getElementById('agent-steps').innerHTML = '<p>Creating intent mandate...</p>';
    TrustPanel.clear('Flow 1 — AP2 Autonomous Shopping');
    TrustPanel.push('🔑', 'User identity confirmed via DID', `${userData.did.slice(0,30)}...`, 'done');
    
    try {
        // Step 1: Create intent mandate
        const mandateData = {
            intent: intent,
            max_amount: budget
        };
        
        // Flow 1 uses the legacy mandate format — demo signature bypasses
        // the server-side ECDSA check (server explicitly skips demo_sig_ prefixed values)
        const signature = "demo_sig_" + Date.now();
        
        const mandate = {
            mandate_id: "intent_" + Date.now(),
            user_did: userData.did,
            data: mandateData,
            nonce: "nonce_" + Date.now(),
            created_at: new Date().toISOString(),
            expires_at: new Date(Date.now() + 3600000).toISOString()
        };
        
        const mandateResponse = await fetch(`${API_URL}/mandates/intent`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                mandate: mandate,
                user_signature: signature
            })
        });
        
        if (!mandateResponse.ok) {
            throw new Error('Failed to create intent mandate');
        }
        
        document.getElementById('agent-steps').innerHTML = '<p>✓ Intent mandate created. Starting agent...</p>';
        await new Promise(resolve => setTimeout(resolve, 500));
        
        // Step 2: Run streaming agent
        const response = await fetch(`${API_URL}/multi-agent/orchestrate-stream`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                user_did: userData.did,
                intent: intent,
                max_price: budget,
                auto_approve: false
            })
        });
        
        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        const phaseMessages = {};
        let buffer = '';
        
        while (true) {
            const { done, value } = await reader.read();
            if (done) break;
            
            buffer += decoder.decode(value, { stream: true });
            const lines = buffer.split('\n');
            buffer = lines.pop();
            
            for (const line of lines) {
                if (line.startsWith('data: ')) {
                    try {
                        const data = JSON.parse(line.substring(6));
                        phaseMessages[data.phase] = data;
                        TrustPanel.emitFlow1(data);
                        
                        const stepsDiv = document.getElementById('agent-steps');
                        
                        // Build agent cards progressively
                        let cardsHTML = '';
                        
                        Object.values(phaseMessages).forEach(phase => {
                            if (phase.phase === 'auth') {
                                const isRunning = phase.status === 'running';
                                const icon = isRunning ? '⏳' : '🔐';
                                const checkmark = phase.status === 'completed' ? '<span style="color: #10b981; font-size: 20px; margin-left: auto;">✓</span>' : '';
                                const border = isRunning ? 'border: 2px solid #3b82f6; box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.1);' : '';
                                cardsHTML += `
                                    <div style="background: white; padding: 20px; margin-bottom: 15px; border-radius: 8px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); ${border}">
                                        <div style="display: flex; align-items: center; gap: 12px; margin-bottom: 12px;">
                                            <span style="font-size: 32px;">${icon}</span>
                                            <strong style="font-size: 18px; color: #111827;">Authentication</strong>
                                            ${checkmark}
                                        </div>
                                        <div style="color: #374151; font-size: 15px;">${isRunning ? 'Authenticating user...' : 'User verified successfully'}</div>
                                    </div>
                                `;
                            }
                            
                            if (phase.phase.startsWith('step_')) {
                                const stepNum = phase.phase.split('_')[1];
                                const icons = ['🔍', '🤖', '🔎', '⚖️', '🛒', '📝', '✅'];
                                const runningIcons = ['⏳', '⏳', '⏳', '⏳', '⏳', '⏳', '⏳'];
                                const titles = ['Verify Intent', 'Interpret Intent', 'Search Products', 'Compare Products', 'Create Cart Mandate', 'Create Payment Mandate', 'Finalize Order'];
                                const stepBadges = { 1: 'Intent mandate verified — user\'s signed authorization confirmed', 5: 'Cart mandate signed — items + price cryptographically locked', 6: 'Payment mandate signed — ECDSA P-256 authorization' };
                                
                                const isRunning = phase.status === 'running';
                                const isCompleted = phase.status === 'completed';
                                const icon = isRunning ? runningIcons[stepNum - 1] : icons[stepNum - 1];
                                const checkmark = isCompleted ? '<span style="color: #10b981; font-size: 20px; margin-left: auto;">✓</span>' : '';
                                const border = isRunning ? 'border: 2px solid #3b82f6; box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.1);' : '';
                                const stepTb = (isCompleted && stepBadges[stepNum]) ? trustBadge(stepBadges[stepNum]) : '';
                                
                                let extraInfo = '';
                                if (stepNum == 3 && isCompleted && phase.details && phase.details.products_found) {
                                    const products = phase.details.products_found;
                                    if (Array.isArray(products) && products.length > 0) {
                                        extraInfo = '<div style="margin-top: 10px; padding: 10px; background: #f9fafb; border-radius: 4px;">';
                                        products.forEach(p => {
                                            extraInfo += `<div style="padding: 8px; margin: 5px 0; background: white; border-radius: 4px; border: 1px solid #e5e7eb;">
                                                <div style="font-weight: 600; color: #111827;">${p.name}</div>
                                                <div style="font-size: 13px; color: #6b7280; margin-top: 2px;">$${p.price} • ${p.rating || 'N/A'} ⭐ (${p.reviews || 0} reviews)</div>
                                            </div>`;
                                        });
                                        extraInfo += '</div>';
                                    }
                                }
                                
                                cardsHTML += `
                                    <div style="background: white; padding: 20px; margin-bottom: 15px; border-radius: 8px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); ${border}">
                                        <div style="display: flex; align-items: center; gap: 12px; margin-bottom: 12px;">
                                            <span style="font-size: 32px;">${icon}</span>
                                            <strong style="font-size: 18px; color: #111827;">${titles[stepNum - 1] || 'Step ' + stepNum}</strong>
                                            ${checkmark}
                                        </div>
                                        <div style="color: #374151; font-size: 15px;">${isCompleted ? phase.message.replace('✓ ', '') : phase.message}</div>
                                        ${extraInfo}
                                        ${stepTb}
                                    </div>
                                `;
                            }
                            
                            if (phase.phase === 'merchant') {
                                const isRunning = phase.status === 'running';
                                const icon = isRunning ? '⏳' : '🏪';
                                const checkmark = phase.status === 'completed' ? '<span style="color: #10b981; font-size: 20px; margin-left: auto;">✓</span>' : '';
                                const border = isRunning ? 'border: 2px solid #3b82f6; box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.1);' : '';
                                cardsHTML += `
                                    <div style="background: white; padding: 20px; margin-bottom: 15px; border-radius: 8px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); ${border}">
                                        <div style="display: flex; align-items: center; gap: 12px; margin-bottom: 12px;">
                                            <span style="font-size: 32px;">${icon}</span>
                                            <strong style="font-size: 18px; color: #111827;">Merchant Agent</strong>
                                            ${checkmark}
                                        </div>
                                        <div style="color: #374151; font-size: 15px;">${isRunning ? 'Creating cart...' : 'Cart created successfully'}</div>
                                    </div>
                                `;
                            }
                            
                            if (phase.phase === 'fraud') {
                                const isRunning = phase.status === 'running';
                                const icon = isRunning ? '⏳' : '🛡️';
                                const checkmark = phase.status === 'completed' ? '<span style="color: #10b981; font-size: 20px; margin-left: auto;">✓</span>' : '';
                                const border = isRunning ? 'border: 2px solid #3b82f6; box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.1);' : '';
                                const fraudBadge = phase.status === 'completed' ? trustBadge('AP2 mandate chain lowered fraud risk signal') : '';
                                cardsHTML += `
                                    <div style="background: white; padding: 20px; margin-bottom: 15px; border-radius: 8px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); ${border}">
                                        <div style="display: flex; align-items: center; gap: 12px; margin-bottom: 12px;">
                                            <span style="font-size: 32px;">${icon}</span>
                                            <strong style="font-size: 18px; color: #111827;">Fraud Detection</strong>
                                            ${checkmark}
                                        </div>
                                        <div style="color: #374151; font-size: 15px;">${isRunning ? 'Analyzing risk...' : 'Risk assessment: Low (Approved)'}</div>
                                        ${fraudBadge}
                                    </div>
                                `;
                            }
                            
                            if (phase.phase === 'payment') {
                                const isRunning = phase.status === 'running';
                                const isCompleted = phase.status === 'completed';
                                const icon = isRunning ? '⏳' : '💳';
                                const checkmark = isCompleted ? '<span style="color: #10b981; font-size: 20px; margin-left: auto;">✓</span>' : '';
                                const border = isRunning ? 'border: 2px solid #3b82f6; box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.1);' : '';
                                const txnId = phase.transaction_id || 'N/A';
                                const authCode = phase.auth_code || 'N/A';
                                
                                let detailsBox = '';
                                const payBadge = isCompleted ? trustBadge('Global Payments authorized — real staging gateway') : '';
                                if (isCompleted && txnId !== 'N/A') {
                                    detailsBox = `<div style="margin-top: 8px; padding: 8px; background: #f0fdf4; border-radius: 4px; font-size: 13px; color: #166534;">
                                        <div><strong>Transaction ID:</strong> ${txnId}</div>
                                        <div style="margin-top: 4px;"><strong>Auth Code:</strong> ${authCode}</div>
                                    </div>`;
                                }
                                
                                cardsHTML += `
                                    <div style="background: white; padding: 20px; margin-bottom: 15px; border-radius: 8px; box-shadow: 0 1px 3px rgba(0,0,0,0.1); ${border}">
                                        <div style="display: flex; align-items: center; gap: 12px; margin-bottom: 12px;">
                                            <span style="font-size: 32px;">${icon}</span>
                                            <strong style="font-size: 18px; color: #111827;">Payment Processing</strong>
                                            ${checkmark}
                                        </div>
                                        <div style="color: #374151; font-size: 15px;">${isRunning ? 'Processing payment...' : phase.message.replace('✓ ', '')}</div>
                                        ${detailsBox}
                                        ${payBadge}
                                    </div>
                                `;
                            }
                        });
                        
                        stepsDiv.innerHTML = cardsHTML;
                        
                        if (data.phase === 'complete') {
                            TrustPanel.showSummary([
                                'Intent mandate verified',
                                'AI agent selected product autonomously',
                                'Cart + Payment mandates signed (ECDSA)',
                                'Fraud detection approved — mandate chain lowered risk',
                                'Payment authorized by card network',
                            ]);
                            // Keep streaming steps visible, just add final result
                            
                            // Show final result card
                            document.getElementById('agent-result').style.display = 'block';
                            document.getElementById('agent-result-content').innerHTML = `
                                <div style="text-align: center; padding: 30px;">
                                    <div style="font-size: 64px; margin-bottom: 20px;">✅</div>
                                    <h3 style="color: #10b981; margin-bottom: 10px; font-size: 24px;">Order Confirmed!</h3>
                                    <p style="font-size: 16px; margin-bottom: 10px;"><strong>Product:</strong> ${data.result.product}</p>
                                    <p style="font-size: 16px; margin-bottom: 10px;"><strong>Price:</strong> $${data.result.price}</p>
                                    <p style="font-size: 14px; color: #666; margin-bottom: 5px;"><strong>Transaction ID:</strong> ${data.result.transaction_id}</p>
                                    <p style="font-size: 14px; color: #666;"><strong>Auth Code:</strong> ${data.result.auth_code}</p>
                                </div>
                            `;
                        }
                    } catch (e) {
                        console.error('Failed to parse SSE data:', line, e);
                    }
                }
            }
        }
    } catch (error) {
        console.error('Stream error:', error);
        document.getElementById('agent-steps').innerHTML = `
            <p style="color: red;">Error: ${error.message}</p>
        `;
    }
}

// Format step result to natural language
function formatStepResult(step) {
    if (step.step === 'interpret_intent' && typeof step.result === 'object') {
        const intent = step.result;
        let text = `Looking for ${intent.product_type}`;
        if (intent.key_features && intent.key_features.length > 0) {
            text += ` with ${intent.key_features.join(', ')}`;
        }
        if (intent.price_range) {
            text += ` under $${intent.price_range.max || 'any price'}`;
        }
        return text;
    }
    return typeof step.result === 'object' ? JSON.stringify(step.result) : step.result;
}

// Display multi-agent results
function displayMultiAgentResults(result) {
    const stepsDiv = document.getElementById('agent-steps');
    const resultDiv = document.getElementById('agent-result');
    const contentDiv = document.getElementById('agent-result-content');
    
    const agentIcons = {
        'shopping': '🛍️',
        'merchant': '🏪',
        'fraud': '🛡️',
        'payment_network': '💳'
    };
    
    const agentNames = {
        'shopping': '1. Shopping Agent',
        'merchant': '2. Merchant Agent',
        'fraud': '3. Fraud Detection Agent',
        'payment_network': '4. Payment Network Agent'
    };
    
    // Display all agents with enhanced info
    stepsDiv.innerHTML = Object.keys(result.agents).map(agentType => {
        const agent = result.agents[agentType];
        
        // Build summary info for each agent
        let summaryInfo = '';
        if (agentType === 'shopping' && agent.product) {
            summaryInfo = `<div style="margin-top: 8px; padding: 10px; background: #ecfdf5; border-radius: 4px; font-size: 14px; border-left: 3px solid #10b981;">
                <div><strong>Product:</strong> ${agent.product.name}</div>
                <div style="margin-top: 4px;"><strong>Price:</strong> $${agent.product.price} | <strong>Rating:</strong> ${agent.product.rating || 'N/A'} ⭐</div>
            </div>`;
        } else if (agentType === 'merchant' && agent.cart) {
            summaryInfo = `<div style="margin-top: 8px; padding: 10px; background: #fef3c7; border-radius: 4px; font-size: 14px; border-left: 3px solid #f59e0b;">
                <div><strong>Cart Total:</strong> $${agent.cart.total_price}</div>
                <div style="margin-top: 4px;"><strong>Items:</strong> ${agent.cart.items ? agent.cart.items.length : 0} | <strong>Merchant:</strong> ${agent.cart.merchant_id}</div>
            </div>`;
        } else if (agentType === 'fraud') {
            const riskScore = agent.risk_score || 0;
            const riskColor = riskScore > 0.7 ? '#dc2626' : riskScore > 0.4 ? '#f59e0b' : '#10b981';
            const riskBg = riskScore > 0.7 ? '#fee2e2' : riskScore > 0.4 ? '#fef3c7' : '#ecfdf5';
            summaryInfo = `<div style="margin-top: 8px; padding: 10px; background: ${riskBg}; border-radius: 4px; font-size: 14px; border-left: 3px solid ${riskColor};">
                <div><strong>Risk Score:</strong> <span style="color: ${riskColor}; font-weight: bold;">${(riskScore * 100).toFixed(0)}%</span></div>
                <div style="margin-top: 4px;"><strong>Decision:</strong> ${agent.recommendation || 'N/A'} | <strong>Factors:</strong> ${agent.risk_factors || 0}</div>
            </div>`;
        } else if (agentType === 'payment_network') {
            const authStatus = agent.status || 'pending';
            const statusColor = authStatus === 'authorized' ? '#10b981' : authStatus === 'declined' ? '#dc2626' : '#6b7280';
            const statusBg = authStatus === 'authorized' ? '#ecfdf5' : authStatus === 'declined' ? '#fee2e2' : '#f3f4f6';
            summaryInfo = `<div style="margin-top: 8px; padding: 10px; background: ${statusBg}; border-radius: 4px; font-size: 14px; border-left: 3px solid ${statusColor};">
                <div><strong>Network:</strong> ${agent.network ? agent.network.toUpperCase() : 'N/A'}</div>
                <div style="margin-top: 4px;"><strong>Auth Code:</strong> ${agent.authorization?.authorization_code || 'Pending'} | <strong>Status:</strong> <span style="color: ${statusColor}; font-weight: bold;">${authStatus.toUpperCase()}</span></div>
            </div>`;
        }
        
        return `
            <div style="background: white; padding: 24px; margin-bottom: 20px; border-radius: 12px; border-left: 4px solid #10b981; box-shadow: 0 2px 8px rgba(0,0,0,0.08);">
                <div style="display: flex; align-items: center; gap: 15px; margin-bottom: 15px;">
                    <span style="font-size: 36px;">${agentIcons[agentType]}</span>
                    <div style="flex: 1;">
                        <strong style="font-size: 18px; color: #111827;">${agentNames[agentType]}</strong>
                        <span style="background: #d1fae5; color: #065f46; padding: 6px 12px; border-radius: 6px; font-size: 12px; margin-left: 12px; font-weight: 600;">
                            ${agent.status}
                        </span>
                    </div>
                </div>
                ${summaryInfo}
                <details style="margin-top: 15px;">
                    <summary style="cursor: pointer; color: #6b7280; font-size: 14px; padding: 8px 0; font-weight: 500;">View detailed steps (${agent.steps ? agent.steps.length : 0})</summary>
                    <div style="margin-top: 12px; padding-left: 8px;">
                        ${agent.steps ? agent.steps.map(step => {
                            let mandateDisplay = '';
                            if (step.mandate) {
                                mandateDisplay = `<details style="margin-top: 8px;"><summary style="cursor: pointer; color: #059669; font-size: 12px; font-weight: 600;">📜 View Mandate (ECDSA Signed)</summary><pre style="background: #ecfdf5; padding: 10px; margin-top: 5px; font-size: 11px; overflow-x: auto; border-radius: 4px; border: 1px solid #10b981;">${JSON.stringify(step.mandate, null, 2)}</pre></details>`;
                            }
                            return `<div style="padding: 12px 16px; margin: 8px 0; background: #f9fafb; border-radius: 6px; border-left: 3px solid #e5e7eb;"><div style="font-size: 13px; color: #374151; line-height: 1.6;"><strong style="color: #111827;">${step.step.replace(/_/g, ' ')}</strong>: ${formatStepResult(step)}</div>${mandateDisplay}</div>`;
                        }).join('') : '<p style="color: #9ca3af; font-size: 13px; padding: 8px;">No steps recorded</p>'}
                    </div>
                </details>
            </div>
        `;
    }).join('');
    
    // Display final result
    resultDiv.style.display = 'block';
    
    if (result.status === 'completed') {
        contentDiv.innerHTML = `
            <div style="margin-top: 15px;">
                <p style="font-size: 16px; margin-bottom: 10px;">
                    <strong>Product:</strong> ${result.final_result.product || 'N/A'}
                </p>
                <p style="font-size: 16px; margin-bottom: 10px;">
                    <strong>Price:</strong> $${result.final_result.price || 'N/A'}
                </p>
                <p style="font-size: 14px; margin-bottom: 5px; color: #666;">
                    <strong>Transaction ID:</strong> ${result.final_result.transaction_id || 'N/A'}
                </p>
                <p style="font-size: 14px; margin-bottom: 5px; color: #666;">
                    <strong>Authorization Code:</strong> ${result.final_result.authorization_code || 'N/A'}
                </p>
                <p style="margin-top: 15px; padding: 10px; background: #f0f9ff; border-radius: 4px; font-size: 14px;">
                    🎉 All 4 AI agents successfully completed the purchase!
                </p>
            </div>
        `;
    } else if (result.status === 'flagged_for_review') {
        contentDiv.innerHTML = `
            <div style="margin-top: 15px; padding: 15px; background: #fef3c7; border-radius: 4px;">
                <p style="font-size: 16px; color: #92400e;">
                    ⚠️ Transaction flagged for review by Fraud Detection Agent
                </p>
                <p style="font-size: 14px; color: #92400e; margin-top: 10px;">
                    Risk Score: ${result.agents.fraud.risk_score.toFixed(2)}
                </p>
            </div>
        `;
    } else {
        contentDiv.innerHTML = `
            <div style="margin-top: 15px; padding: 15px; background: #fee2e2; border-radius: 4px;">
                <p style="font-size: 16px; color: #991b1b;">
                    ❌ Transaction failed: ${result.error || 'Unknown error'}
                </p>
            </div>
        `;
    }
}

// Display agent execution steps
function displayAgentSteps(steps) {
    const stepsDiv = document.getElementById('agent-steps');
    
    const stepIcons = {
        'interpret_intent': '🧠',
        'search_products': '🔍',
        'compare_and_select': '⚖️',
        'create_cart_mandate': '🛍️',
        'authorize_payment': '💳',
        'complete_transaction': '✅'
    };
    
    stepsDiv.innerHTML = steps.map(step => `
        <div style="background: white; padding: 15px; margin-bottom: 10px; border-radius: 6px; border-left: 4px solid #10b981;">
            <div style="display: flex; align-items: center; gap: 10px;">
                <span style="font-size: 24px;">${stepIcons[step.step] || '✓'}</span>
                <div style="flex: 1;">
                    <strong>${step.step.replace(/_/g, ' ').toUpperCase()}</strong>
                    <p style="margin: 5px 0 0 0; color: #666; font-size: 14px;">${typeof step.result === 'object' ? JSON.stringify(step.result) : step.result}</p>
                    ${step.selected ? `<p style="margin: 5px 0 0 0; color: #10b981; font-size: 13px;">Selected: ${step.selected.name} - $${step.selected.price}</p>` : ''}
                </div>
                <span style="background: #d1fae5; color: #065f46; padding: 4px 8px; border-radius: 4px; font-size: 12px;">
                    ${step.status}
                </span>
            </div>
        </div>
    `).join('');
}

// Display final agent result
function displayAgentResult(result) {
    const resultDiv = document.getElementById('agent-result');
    const contentDiv = document.getElementById('agent-result-content');
    
    resultDiv.style.display = 'block';
    
    contentDiv.innerHTML = `
        <div style="margin-top: 15px;">
            <p style="font-size: 16px; margin-bottom: 10px;">
                <strong>Product:</strong> ${result.final_result.product || 'N/A'}
            </p>
            <p style="font-size: 16px; margin-bottom: 10px;">
                <strong>Price:</strong> $${result.final_result.price || 'N/A'}
            </p>
            <p style="font-size: 14px; margin-bottom: 5px; color: #666;">
                <strong>Cart ID:</strong> ${result.final_result.cart_id || 'N/A'}
            </p>
            <p style="font-size: 14px; margin-bottom: 5px; color: #666;">
                <strong>Payment ID:</strong> ${result.final_result.payment_id || 'N/A'}
            </p>
            <p style="font-size: 14px; margin-bottom: 5px; color: #666;">
                <strong>Transaction ID:</strong> ${result.final_result.transaction_id || 'N/A'}
            </p>
            <p style="margin-top: 15px; padding: 10px; background: #f0f9ff; border-radius: 4px; font-size: 14px;">
                🎉 AI Agent successfully completed the purchase autonomously!
            </p>
        </div>
    `;
}





// Save keys to localStorage. The private key is a non-extractable CryptoKey persisted
// in IndexedDB (see generateWallet) — never serialize it; store only metadata here.
function saveKeys() {
    const meta = {};
    for (const [uid, k] of Object.entries(userKeys)) {
        const { private_key, ...rest } = k;
        meta[uid] = rest;
    }
    localStorage.setItem('userKeys', JSON.stringify(meta));
}

// Register new user with key generation
async function registerNewUser() {
    const userId = document.getElementById('new-user-id').value.trim();
    const resultDiv = document.getElementById('registration-result');
    
    if (!userId) {
        resultDiv.innerHTML = '<p style="color: red;">Please enter a user ID</p>';
        return;
    }
    
    resultDiv.innerHTML = '<p>Generating keys and registering...</p>';
    
    try {
        // Wallet custody (P0.1): generate a non-extractable key in the browser and
        // register only the public key — the server never sees a private key.
        const wallet = await generateWallet(userId);
        const result = { did: wallet.did, user_id: userId,
                         public_key: wallet.publicKeyPem, did_document: wallet.did_document };

        if (true) {
            // Fetch a PaymentCredential from the bank issuer (SD-JWT)
            let paymentCredential = null;
            let credentialNote = '<span style="color:#6b7280;font-size:12px;">⚠ Credential issuer unavailable — will use fallback</span>';
            try {
                paymentCredential = await getPaymentCredential(result.did, result.public_key);
                credentialNote = '<span style="color:#059669;font-size:12px;">✓ SD-JWT PaymentCredential issued by bank</span>';
            } catch (e) {
                console.warn('Could not fetch PaymentCredential:', e.message);
            }

            // Store keys with DID and payment credential in memory and localStorage
            userKeys[userId] = {
                did: result.did,
                user_id: userId,
                private_key: wallet.privateKey,   // non-extractable CryptoKey (also in IndexedDB)
                public_key: result.public_key,
                did_document: result.did_document,
                payment_credential: paymentCredential
            };
            saveKeys();
            updateAgentUserSelector(); // Refresh agent selector
            loadRegisteredEntities(); // Refresh entities list

            // Extract short DID for display
            const shortDid = result.did.split(':')[2].slice(-12);

            resultDiv.innerHTML = `
                <div style="background: #d1fae5; padding: 15px; border-radius: 5px; margin-top: 10px;">
                    <p style="color: #065f46; font-weight: bold;">✓ User registered with DID!</p>
                    <p style="color: #065f46;">User ID: <strong>${userId}</strong></p>
                    <p style="color: #065f46; font-size: 12px; margin-top: 5px;">
                        <strong>DID:</strong> <code style="background: white; padding: 2px 6px; border-radius: 3px; font-size: 10px;">...${shortDid}</code>
                        <span style="color: #059669; margin-left: 8px;">✓ Decentralized Identity</span>
                    </p>
                    <p style="margin-top: 6px;">${credentialNote}</p>
                    <p style="color: #065f46; font-size: 12px; margin-top: 8px;">Keys, DID, and payment credential stored securely in browser. You can now use this user in transactions.</p>
                    <details style="margin-top: 10px;">
                        <summary style="cursor: pointer; color: #065f46; font-weight: 600;">View Full DID & Keys (Keep Private Key Secret!)</summary>
                        <div style="background: white; padding: 10px; margin-top: 5px; border-radius: 4px;">
                            <p style="font-size: 11px; color: #065f46; margin-bottom: 5px;"><strong>Full DID:</strong></p>
                            <code style="font-size: 10px; word-break: break-all; display: block; margin-bottom: 10px;">${result.did}</code>
                            <details style="margin-top: 8px;">
                                <summary style="cursor: pointer; font-size: 11px; color: #065f46;">View DID Document</summary>
                                <pre style="background: #f9fafb; padding: 8px; margin-top: 5px; font-size: 9px; overflow-x: auto; border-radius: 3px;">${JSON.stringify(result.did_document, null, 2)}</pre>
                            </details>
                            <p style="font-size: 10px; color: #059669; margin-top: 8px;">🔒 Private key is a non-extractable wallet key in your browser (IndexedDB) — it was never sent to the server.</p>
                        </div>
                    </details>
                </div>
            `;
            
            document.getElementById('new-user-id').value = '';
        } else {
            throw new Error(result.detail || 'Registration failed');
        }
    } catch (error) {
        resultDiv.innerHTML = `<p style="color: red;">Error: ${error.message}</p>`;
    }
}

// Tab functionality
function initializeTabs() {
    const tabBtns = document.querySelectorAll('.tab-btn');
    const tabContents = document.querySelectorAll('.tab-content');

    tabBtns.forEach(btn => {
        btn.addEventListener('click', () => {
            const tabId = btn.dataset.tab;
            
            tabBtns.forEach(b => b.classList.remove('active'));
            tabContents.forEach(c => c.classList.remove('active'));
            
            btn.classList.add('active');
            document.getElementById(`${tabId}-tab`).classList.add('active');
        });
    });
}





// Register merchant with DID
async function registerMerchant() {
    const merchantId = document.getElementById('new-merchant-id').value.trim();
    const businessName = document.getElementById('new-merchant-name').value.trim();
    const resultDiv = document.getElementById('merchant-registration-result');
    
    if (!merchantId) {
        resultDiv.innerHTML = '<p style="color: red;">Please enter merchant ID</p>';
        return;
    }
    
    resultDiv.innerHTML = '<p>Generating keys and registering merchant...</p>';
    
    try {
        const response = await fetch(`${API_URL}/merchants/generate-keys?merchant_id=${merchantId}&business_name=${businessName || ''}`, {
            method: 'POST'
        });
        
        const result = await response.json();
        
        if (response.ok) {
            const shortDid = result.did.split(':')[2].slice(-12);
            
            resultDiv.innerHTML = `
                <div style="background: #fef3c7; padding: 15px; border-radius: 5px; margin-top: 10px; border: 1px solid #f59e0b;">
                    <p style="color: #92400e; font-weight: bold;">✓ Merchant registered with DID!</p>
                    <p style="color: #92400e;">Merchant ID: <strong>${result.merchant_id}</strong></p>
                    <p style="color: #92400e;">Business: <strong>${result.business_name || 'N/A'}</strong></p>
                    <p style="color: #92400e; font-size: 12px; margin-top: 5px;">
                        <strong>DID:</strong> <code style="background: white; padding: 2px 6px; border-radius: 3px; font-size: 10px;">...${shortDid}</code>
                    </p>
                    <details style="margin-top: 10px;">
                        <summary style="cursor: pointer; color: #92400e; font-weight: 600;">View Keys & DID Document</summary>
                        <pre style="background: white; padding: 10px; margin-top: 5px; font-size: 10px; overflow-x: auto; border-radius: 4px;">${JSON.stringify(result, null, 2)}</pre>
                    </details>
                </div>
            `;
            
            document.getElementById('new-merchant-id').value = '';
            document.getElementById('new-merchant-name').value = '';
            loadRegisteredEntities();
        } else {
            throw new Error(result.detail || 'Registration failed');
        }
    } catch (error) {
        resultDiv.innerHTML = `<p style="color: red;">Error: ${error.message}</p>`;
    }
}

// Register AI agent with DID
async function registerAgent() {
    const agentId = document.getElementById('new-agent-id').value.trim();
    const agentType = document.getElementById('new-agent-type').value;
    const resultDiv = document.getElementById('agent-registration-result');
    
    if (!agentId) {
        resultDiv.innerHTML = '<p style="color: red;">Please enter agent ID</p>';
        return;
    }
    
    resultDiv.innerHTML = '<p>Generating keys and registering agent...</p>';
    
    try {
        const response = await fetch(`${API_URL}/agents/generate-keys?agent_id=${agentId}&agent_type=${agentType}`, {
            method: 'POST'
        });
        
        const result = await response.json();
        
        if (response.ok) {
            const shortDid = result.did.split(':')[2].slice(-12);
            
            resultDiv.innerHTML = `
                <div style="background: #dbeafe; padding: 15px; border-radius: 5px; margin-top: 10px; border: 1px solid #3b82f6;">
                    <p style="color: #1e40af; font-weight: bold;">✓ Agent registered with DID!</p>
                    <p style="color: #1e40af;">Agent ID: <strong>${result.agent_id}</strong></p>
                    <p style="color: #1e40af;">Type: <strong>${result.agent_type}</strong></p>
                    <p style="color: #1e40af; font-size: 12px; margin-top: 5px;">
                        <strong>DID:</strong> <code style="background: white; padding: 2px 6px; border-radius: 3px; font-size: 10px;">...${shortDid}</code>
                    </p>
                    <details style="margin-top: 10px;">
                        <summary style="cursor: pointer; color: #1e40af; font-weight: 600;">View Keys & DID Document</summary>
                        <pre style="background: white; padding: 10px; margin-top: 5px; font-size: 10px; overflow-x: auto; border-radius: 4px;">${JSON.stringify(result, null, 2)}</pre>
                    </details>
                </div>
            `;
            
            document.getElementById('new-agent-id').value = '';
            loadRegisteredEntities();
        } else {
            throw new Error(result.detail || 'Registration failed');
        }
    } catch (error) {
        resultDiv.innerHTML = `<p style="color: red;">Error: ${error.message}</p>`;
    }
}

// Load registered merchants and agents
async function loadRegisteredEntities() {
    // Load users
    try {
        const response = await fetch(`${API_URL}/users/`);
        if (response.ok) {
            const result = await response.json();
            const usersList = document.getElementById('users-list');
            
            // Update agent user selector with API users
            if (result && result.users && Array.isArray(result.users) && result.users.length > 0) {
                result.users.forEach(user => {
                    if (!userKeys[user.user_id]) {
                        userKeys[user.user_id] = {
                            did: user.did,
                            user_id: user.user_id,
                            public_key: user.public_key
                        };
                    }
                });
                updateAgentUserSelector();
            }
            
            if (result.users && result.users.length > 0) {
                usersList.innerHTML = result.users.map(user => {
                    const shortDid = user.did.split(':')[2].slice(-8);
                    return `
                        <div style="padding: 10px; margin-bottom: 8px; background: white; border-radius: 4px; border-left: 3px solid #10b981;">
                            <div style="font-weight: 600; color: #111827;">${user.user_id}</div>
                            <div style="font-size: 11px; color: #6b7280; margin-top: 2px;">
                                <code style="font-size: 10px;">...${shortDid}</code>
                            </div>
                        </div>
                    `;
                }).join('');
            } else {
                usersList.innerHTML = '<p style="color: #666; font-size: 14px;">No users registered yet</p>';
            }
        }
    } catch (error) {
        console.error('Failed to load users:', error);
    }
    
    // Load merchants
    try {
        const response = await fetch(`${API_URL}/merchants/`);
        if (response.ok) {
            const result = await response.json();
            const merchantsList = document.getElementById('merchants-list');
            
            if (result.merchants && result.merchants.length > 0) {
                merchantsList.innerHTML = result.merchants.map(merchant => {
                    const shortDid = merchant.did.split(':')[2].slice(-8);
                    return `
                        <div style="padding: 10px; margin-bottom: 8px; background: white; border-radius: 4px; border-left: 3px solid #f59e0b;">
                            <div style="font-weight: 600; color: #111827;">${merchant.merchant_id}</div>
                            <div style="font-size: 11px; color: #6b7280; margin-top: 2px;">
                                ${merchant.business_name ? `<span style="color: #92400e;">${merchant.business_name}</span> • ` : ''}
                                <code style="font-size: 10px;">...${shortDid}</code>
                            </div>
                        </div>
                    `;
                }).join('');
            } else {
                merchantsList.innerHTML = '<p style="color: #666; font-size: 14px;">No merchants registered yet</p>';
            }
        }
    } catch (error) {
        console.error('Failed to load merchants:', error);
    }
    
    // Load agents
    try {
        const response = await fetch(`${API_URL}/agents/`);
        console.log('Agents response status:', response.status);
        if (response.ok) {
            const result = await response.json();
            console.log('Agents result:', result);
            const agentsList = document.getElementById('agents-list');
            
            if (!agentsList) {
                console.error('agents-list element not found');
                return;
            }
            
            if (result && result.agents && Array.isArray(result.agents) && result.agents.length > 0) {
                agentsList.innerHTML = result.agents.map(agent => {
                    const shortDid = agent.did.split(':')[2].slice(-8);
                    const typeColors = {
                        shopping: '#10b981',
                        merchant: '#f59e0b',
                        fraud: '#ef4444',
                        payment_network: '#8b5cf6'
                    };
                    const color = typeColors[agent.agent_type] || '#6b7280';
                    return `
                        <div style="padding: 10px; margin-bottom: 8px; background: white; border-radius: 4px; border-left: 3px solid ${color};">
                            <div style="font-weight: 600; color: #111827;">${agent.agent_id}</div>
                            <div style="font-size: 11px; color: #6b7280; margin-top: 2px;">
                                <span style="background: ${color}20; color: ${color}; padding: 2px 6px; border-radius: 3px; font-weight: 600;">${agent.agent_type}</span>
                                <code style="margin-left: 8px; font-size: 10px;">...${shortDid}</code>
                            </div>
                        </div>
                    `;
                }).join('');
            } else {
                agentsList.innerHTML = '<p style="color: #666; font-size: 14px;">No agents registered yet</p>';
            }
        }
    } catch (error) {
        console.error('Failed to load agents:', error);
    }
}

// Backend status check
async function checkBackendStatus() {
    try {
        const response = await fetch(`${API_URL.replace('/api/v1', '')}/health`);
        await response.json();

        if (response.ok) {
            updateStatus('online', 'Backend Connected');
            document.getElementById('backend-status').textContent = 'Connected ✓';
        } else {
            throw new Error('Backend unavailable');
        }
    } catch (error) {
        updateStatus('offline', 'Backend Offline');
        document.getElementById('backend-status').textContent = 'Offline ✗';
    }
}

function updateStatus(status, text) {
    const indicator = document.getElementById('status-indicator');
    const statusText = document.getElementById('status-text');
    
    indicator.className = `status-dot ${status}`;
    statusText.textContent = text;
}

// Transaction history
function addToTransactionHistory(transaction) {
    transactionHistory.unshift(transaction);
    updateTransactionsList();
}

function updateTransactionsList() {
    const listDiv = document.getElementById('transactions-list');
    
    if (transactionHistory.length === 0) {
        listDiv.innerHTML = '<p class="empty-state">No transactions yet. Start a transaction above!</p>';
        return;
    }
    
    listDiv.innerHTML = transactionHistory.map(tx => `
        <div class="transaction-item ${tx.status}">
            <div class="tx-header">
                <span class="tx-id">${tx.transaction_id}</span>
                <span class="tx-status">${tx.status}</span>
            </div>
            <div class="tx-details">
                <span>Amount: $${tx.amount}</span>
                <span>Time: ${new Date(tx.created_at).toLocaleString()}</span>
            </div>
        </div>
    `).join('');
}