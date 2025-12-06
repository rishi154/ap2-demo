// Configuration
const API_URL = 'http://localhost:8000/api/v1';

// Global state
let currentMandateId = null;
let transactionHistory = [];
let userKeys = {}; // Store user keys in memory
let selectedUserId = 'user_demo'; // Currently selected user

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
    checkBackendStatus();
    loadStoredKeys();
    updateRegisteredUsersList();
    await updateAgentUserSelector();
    loadRegisteredEntities();
});

// Load stored keys from localStorage
function loadStoredKeys() {
    const stored = localStorage.getItem('userKeys');
    if (stored) {
        userKeys = JSON.parse(stored);
        console.log('Loaded keys for users:', Object.keys(userKeys));
        updateUserSelector();
    }
}

// Update user selector dropdown with all registered users
function updateUserSelector() {
    const selector = document.getElementById('user-selector');
    if (!selector) return;
    
    selector.innerHTML = '';
    
    const userIds = Object.keys(userKeys);
    if (userIds.length === 0) {
        selector.innerHTML = '<option value="">No users registered - Register in Registration tab</option>';
        return;
    }
    
    userIds.forEach(userId => {
        const option = document.createElement('option');
        option.value = userId;
        option.textContent = userId;
        selector.appendChild(option);
    });
    
    if (userIds.length > 0) {
        selectedUserId = userIds[0];
        selector.value = selectedUserId;
    }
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
                    
                    // Store user data
                    userKeys[user.user_id] = {
                        did: user.did,
                        user_id: user.user_id,
                        public_key: user.public_key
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

// Run AI Agent
async function runAIAgent() {
    const userId = document.getElementById('agent-user-selector').value;
    const intent = document.getElementById('agent-intent').value;
    const budget = parseFloat(document.getElementById('agent-budget').value);
    const autoApprove = false;
    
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
    document.getElementById('agent-steps').innerHTML = '<p>Starting AI agent...</p>';
    
    try {
        const response = await fetch(`${API_URL}/multi-agent/orchestrate`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                user_did: userData.did,
                intent: intent,
                max_price: budget,
                auto_approve: autoApprove
            })
        });
        
        const result = await response.json();
        
        if (response.ok) {
            displayMultiAgentResults(result);
        } else {
            throw new Error(result.detail || 'Agent execution failed');
        }
    } catch (error) {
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

// Update registered users list display
function updateRegisteredUsersList() {
    const listDiv = document.getElementById('registered-users-list');
    if (!listDiv) return;
    
    const allUsers = ['user_demo', ...Object.keys(userKeys)];
    const uniqueUsers = [...new Set(allUsers)].filter(u => u !== 'merchant_demo_001');
    
    if (uniqueUsers.length === 0) {
        listDiv.innerHTML = '<p style="color: #666;">No users registered yet.</p>';
        return;
    }
    
    listDiv.innerHTML = `
        <table style="width: 100%; border-collapse: collapse;">
            <thead>
                <tr style="background: #f5f5f5; border-bottom: 2px solid #ddd;">
                    <th style="padding: 10px; text-align: left;">User ID</th>
                    <th style="padding: 10px; text-align: left;">Identity</th>
                    <th style="padding: 10px; text-align: left;">Status</th>
                </tr>
            </thead>
            <tbody>
                ${uniqueUsers.map(userId => {
                    const userData = userKeys[userId];
                    const hasDid = userData && userData.did;
                    const shortDid = hasDid ? userData.did.split(':')[2].slice(-8) : '';
                    return `
                    <tr style="border-bottom: 1px solid #eee;">
                        <td style="padding: 10px; font-family: monospace;">${userId}</td>
                        <td style="padding: 10px; font-size: 11px;">
                            ${hasDid ? `<span style="background: #ecfdf5; color: #059669; padding: 2px 6px; border-radius: 3px; font-family: monospace;">DID:...${shortDid}</span>` : '<span style="color: #9ca3af;">Legacy</span>'}
                        </td>
                        <td style="padding: 10px;">
                            <span style="background: #d1fae5; color: #065f46; padding: 3px 8px; border-radius: 3px; font-size: 12px;">
                                Registered
                            </span>
                        </td>
                    </tr>
                `}).join('')}
            </tbody>
        </table>
    `;
}

// Update selected user when dropdown changes
function updateUserSelection() {
    const selector = document.getElementById('user-selector');
    selectedUserId = selector.value;
    console.log('Selected user:', selectedUserId);
}

// Save keys to localStorage
function saveKeys() {
    localStorage.setItem('userKeys', JSON.stringify(userKeys));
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
        const response = await fetch(`${API_URL}/users/generate-keys?user_id=${userId}`, {
            method: 'POST'
        });
        
        const result = await response.json();
        
        if (response.ok) {
            // Store keys with DID in memory and localStorage
            userKeys[userId] = {
                did: result.did,
                user_id: result.user_id,
                private_key: result.private_key,
                public_key: result.public_key,
                did_document: result.did_document
            };
            saveKeys();
            updateUserSelector(); // Refresh dropdown
            updateAgentUserSelector(); // Refresh agent selector
            updateRegisteredUsersList(); // Refresh users list
            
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
                    <p style="color: #065f46; font-size: 12px; margin-top: 8px;">Keys and DID stored securely in browser. You can now use this user in transactions.</p>
                    <details style="margin-top: 10px;">
                        <summary style="cursor: pointer; color: #065f46; font-weight: 600;">View Full DID & Keys (Keep Private Key Secret!)</summary>
                        <div style="background: white; padding: 10px; margin-top: 5px; border-radius: 4px;">
                            <p style="font-size: 11px; color: #065f46; margin-bottom: 5px;"><strong>Full DID:</strong></p>
                            <code style="font-size: 10px; word-break: break-all; display: block; margin-bottom: 10px;">${result.did}</code>
                            <details style="margin-top: 8px;">
                                <summary style="cursor: pointer; font-size: 11px; color: #065f46;">View DID Document</summary>
                                <pre style="background: #f9fafb; padding: 8px; margin-top: 5px; font-size: 9px; overflow-x: auto; border-radius: 3px;">${JSON.stringify(result.did_document, null, 2)}</pre>
                            </details>
                            <details style="margin-top: 8px;">
                                <summary style="cursor: pointer; font-size: 11px; color: #dc2626;">View Private Key (KEEP SECRET!)</summary>
                                <pre style="background: #fee2e2; padding: 8px; margin-top: 5px; font-size: 9px; overflow-x: auto; border-radius: 3px;">${result.private_key}</pre>
                            </details>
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

// Transaction flow functions
async function startTransaction() {



    const intentText = document.getElementById('intent-input').value;
    const maxPrice = document.getElementById('max-price').value;

    if (!intentText) {
        alert('Please enter your shopping intent');
        return;
    }

    showLoading(true);

    try {
        // Get selected user's private key (from stored keys or default test key)
        let userPrivateKey;
        if (userKeys[selectedUserId]) {
            userPrivateKey = userKeys[selectedUserId].private_key;
        } else {
            // Fallback to default test key for user_demo
            userPrivateKey = `-----BEGIN PRIVATE KEY-----
MIGHAgEAMBMGByqGSM49AgEGCCqGSM49AwEHBG0wawIBAQQgzXG7Rj1neYzNG9/a
DnM/HoW5xnB3RxhDA0HwjVUSwB+hRANCAARsRZlhIOoULh1wr8Rm+HlqHmNYsFTD
rafXIdGuaWoqIXvnZGIrmzgtv+KssUmWZZUL59+pQjV2dcQCq4HCY5pR
-----END PRIVATE KEY-----`;
        }

        const intentData = {
            user_id: selectedUserId,  // Use selected user
            intent_text: intentText,
            conditions: { max_price: parseFloat(maxPrice) }
        };

        // Generate ECDSA signature with secure private key
        console.log('🔍 Frontend: Generating ECDSA signature for:', intentData);
        const signature = await generateSignature(intentData, userPrivateKey);
        console.log('🔍 Frontend: Generated ECDSA signature:', signature);

        const requestData = {
            ...intentData,
            expires_at: new Date(Date.now() + 30 * 24 * 60 * 60 * 1000).toISOString(),
            signature: signature
        };

        const response = await fetch(`${API_URL}/mandates/intent`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(requestData)
        });

        const result = await response.json();

        if (response.ok) {
            currentMandateId = result.mandate_id;
            document.getElementById('intent-mandate').textContent = JSON.stringify(result, null, 2);
            document.getElementById('intent-step').style.display = 'block';
        } else {
            throw new Error(result.detail || 'Failed to create intent mandate');
        }
    } catch (error) {
        alert('Error: ' + error.message);
    } finally {
        showLoading(false);
    }
}

async function proceedToCart() {
    showLoading(true);
    
    try {
        // Get selected user's key from stored keys or default test keys
        let userPrivateKey, merchantPrivateKey;
        
        if (userKeys[selectedUserId]) {
            userPrivateKey = userKeys[selectedUserId].private_key;
        } else {
            userPrivateKey = `-----BEGIN PRIVATE KEY-----
MIGHAgEAMBMGByqGSM49AgEGCCqGSM49AwEHBG0wawIBAQQgzXG7Rj1neYzNG9/a
DnM/HoW5xnB3RxhDA0HwjVUSwB+hRANCAARsRZlhIOoULh1wr8Rm+HlqHmNYsFTD
rafXIdGuaWoqIXvnZGIrmzgtv+KssUmWZZUL59+pQjV2dcQCq4HCY5pR
-----END PRIVATE KEY-----`;
        }
        
        if (userKeys['merchant_demo_001']) {
            merchantPrivateKey = userKeys['merchant_demo_001'].private_key;
        } else {
            merchantPrivateKey = `-----BEGIN PRIVATE KEY-----
MIGHAgEAMBMGByqGSM49AgEGCCqGSM49AwEHBG0wawIBAQQg3q1rHeHoZVkRJV24
Pc80CZKEFqSjphL1zbSry/IcRbShRANCAAQEX2zb1fKVKAPzk2m47L91CFXDsDZo
Zlg1LpjkTEtFJj+1vtRl/126KcUu7lqQ62o/CXPNVO8eN3bvVVbuK+yN
-----END PRIVATE KEY-----`;
        }
        
        const cartData = {
            merchant_id: 'merchant_demo_001',
            user_id: selectedUserId,  // Use selected user
            items: [{ name: 'Nike Air Zoom', price: 89.99, quantity: 1 }],
            total_price: 89.99
        };

        // Generate both ECDSA signatures
        const merchantSignature = await generateSignature(cartData, merchantPrivateKey);
        const userSignature = await generateSignature(cartData, userPrivateKey);
        
        const requestData = {
            ...cartData,
            merchant_signature: merchantSignature,
            user_signature: userSignature
        };

        const response = await fetch(`${API_URL}/mandates/cart`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(requestData)
        });

        const result = await response.json();
        
        if (response.ok) {
            currentMandateId = result.mandate_id;
            document.getElementById('cart-mandate').textContent = JSON.stringify(result, null, 2);
            document.getElementById('cart-step').style.display = 'block';
        } else {
            throw new Error(result.detail || 'Failed to create cart mandate');
        }
    } catch (error) {
        alert('Error: ' + error.message);
    } finally {
        showLoading(false);
    }
}

async function proceedToPayment() {
    const modality = document.querySelector('input[name="modality"]:checked').value;
    
    const paymentData = {
        cart_mandate_id: currentMandateId,
        modality: modality,
        amount: 89.99,
        credential_ref: 'visa_4111'
    };

    document.getElementById('payment-mandate').textContent = JSON.stringify(paymentData, null, 2);
    document.getElementById('payment-step').style.display = 'block';
}

async function processPayment() {
    showLoading(true);
    
    try {
        const transactionData = {
            payment_mandate_id: currentMandateId,
            merchant_id: 'merchant_demo_001',
            user_id: selectedUserId,  // Use selected user
            amount: 89.99,
            currency: 'USD'
        };

        const response = await fetch(`${API_URL}/transactions/authorize`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(transactionData)
        });

        const result = await response.json();
        
        if (response.ok) {
            displayTransactionResult(result);
            addToTransactionHistory(result);
        } else {
            throw new Error(result.detail || 'Transaction failed');
        }
    } catch (error) {
        displayTransactionResult({ status: 'error', message: error.message });
    } finally {
        showLoading(false);
    }
}

function displayTransactionResult(result) {
    const resultDiv = document.getElementById('transaction-result');
    const statusClass = result.status === 'authorized' ? 'success' : 'error';
    
    resultDiv.innerHTML = `
        <div class="result ${statusClass}">
            <h5>Transaction ${result.status}</h5>
            <pre>${JSON.stringify(result, null, 2)}</pre>
        </div>
    `;
    
    document.getElementById('result-step').style.display = 'block';
}

function resetFlow() {
    document.querySelectorAll('.flow-step').forEach(step => {
        if (step.id !== 'loading') {
            step.style.display = step.querySelector('h4').textContent.includes('Step 1') ? 'block' : 'none';
        }
    });
    
    document.getElementById('intent-input').value = 'Find white running shoes under 100';
    document.getElementById('max-price').value = '100';
    currentMandateId = null;
}

function showLoading(show) {
    document.getElementById('loading').style.display = show ? 'block' : 'none';
}

// API Testing functions
async function testIntentAPI() {
    const response = await fetch(`${API_URL}/mandates/intent`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            user_id: 'test_user',
            intent_text: 'Test intent',
            conditions: { max_price: 50 },
            expires_at: new Date(Date.now() + 30 * 24 * 60 * 60 * 1000).toISOString(),
            signature: 'test_signature'
        })
    });
    
    const result = await response.json();
    document.getElementById('intent-api-response').textContent = JSON.stringify(result, null, 2);
}

async function testCartAPI() {
    const response = await fetch(`${API_URL}/mandates/cart`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            merchant_id: 'test_merchant',
            user_id: 'test_user',
            items: [{ name: 'Test Item', price: 25.00 }],
            total_price: 25.00,
            merchant_signature: 'test_merchant_sig',
            user_signature: 'test_user_sig'
        })
    });
    
    const result = await response.json();
    document.getElementById('cart-api-response').textContent = JSON.stringify(result, null, 2);
}

async function testPaymentAPI() {
    const response = await fetch(`${API_URL}/mandates/payment`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            cart_mandate_id: 'test_cart_id',
            modality: 'human_present',
            amount: 25.00,
            credential_ref: 'visa_test'
        })
    });
    
    const result = await response.json();
    document.getElementById('payment-api-response').textContent = JSON.stringify(result, null, 2);
}

async function testAuthorizationAPI() {
    const response = await fetch(`${API_URL}/transactions/authorize`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
            payment_mandate_id: 'test_payment_id',
            merchant_id: 'test_merchant',
            user_id: 'test_user',
            amount: 25.00,
            currency: 'USD'
        })
    });
    
    const result = await response.json();
    document.getElementById('auth-api-response').textContent = JSON.stringify(result, null, 2);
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
            if (result.users && result.users.length > 0) {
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
        if (response.ok) {
            const result = await response.json();
            const agentsList = document.getElementById('agents-list');
            
            if (result.agents && result.agents.length > 0) {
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
        const result = await response.json();
        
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