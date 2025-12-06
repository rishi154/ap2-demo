// A2A-enabled frontend functions

// Run AI Agent with A2A
async function runAIAgentA2A() {
    const userIdInput = document.getElementById('agent-user-selector');
    const userId = userIdInput.value || userIdInput.textContent;
    const intent = document.getElementById('agent-intent').value;
    const budget = parseFloat(document.getElementById('agent-budget').value);
    
    if (!userId || userId === 'Loading users...' || userId === 'No users - Register first') {
        alert('Please register a user first in the Registration tab');
        return;
    }
    
    if (!intent) {
        alert('Please enter shopping intent');
        return;
    }
    
    // Try to get user data from userKeys or fetch from API
    let userData = userKeys[userId];
    if (!userData || !userData.did) {
        try {
            const response = await fetch(`${API_URL}/users/`);
            if (response.ok) {
                const result = await response.json();
                const user = result.users.find(u => u.user_id === userId);
                if (user) {
                    userData = { did: user.did, user_id: user.user_id };
                    userKeys[userId] = userData;
                } else {
                    alert(`User '${userId}' not found. Please register in Registration tab.`);
                    return;
                }
            }
        } catch (error) {
            alert('Failed to fetch user data. Please check backend connection.');
            return;
        }
    }
    
    document.getElementById('agent-progress').style.display = 'block';
    document.getElementById('agent-result').style.display = 'none';
    document.getElementById('agent-steps').innerHTML = `
        <div style="text-align: center; padding: 40px;">
            <div style="font-size: 48px; margin-bottom: 20px;">⏳</div>
            <p style="font-size: 18px; color: #6b7280;">Processing your request...</p>
            <p style="font-size: 14px; color: #9ca3af; margin-top: 10px;">Our AI agents are working on your purchase</p>
        </div>
    `;
    
    try {
        const response = await fetch(`${API_URL}/multi-agent/a2a/process`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json'},
            body: JSON.stringify({
                user_did: userData.did,
                intent: intent,
                max_price: budget,
                auto_approve: false
            })
        });
        
        const result = await response.json();
        
        if (response.ok) {
            displayA2AResults(result);
        } else {
            throw new Error(result.detail || 'A2A agent execution failed');
        }
    } catch (error) {
        document.getElementById('agent-result').style.display = 'block';
        document.getElementById('agent-result-content').innerHTML = `
            <div style="text-align: center; padding: 30px;">
                <div style="font-size: 64px; margin-bottom: 20px;">⚠️</div>
                <h3 style="color: #dc2626; margin-bottom: 15px; font-size: 24px;">Something Went Wrong</h3>
                <p style="font-size: 16px; color: #991b1b;">
                    ${error.message || 'Unable to process your request. Please try again.'}
                </p>
            </div>
        `;
        document.getElementById('agent-steps').innerHTML = '';
    }
}

// Display A2A results
function displayA2AResults(result) {
    const stepsDiv = document.getElementById('agent-steps');
    const resultDiv = document.getElementById('agent-result');
    const contentDiv = document.getElementById('agent-result-content');
    
    stepsDiv.innerHTML = '';
    
    // Display agent results
    if (result.agents) {
        Object.keys(result.agents).forEach(agentType => {
            const agent = result.agents[agentType];
            const agentIcons = {
                'shopping': '🛍️',
                'merchant': '🏪',
                'fraud': '🛡️',
                'payment_network': '💳'
            };
            
            let agentDetails = '';
            
            if (agentType === 'shopping' && agent.product) {
                agentDetails = `
                    <div style="color: #374151; font-size: 15px; line-height: 1.8;">
                        <div><strong>Product:</strong> ${agent.product.name || 'N/A'}</div>
                        <div><strong>Price:</strong> $${agent.product.price || 'N/A'}</div>
                        ${agent.product.merchant ? `<div><strong>Seller:</strong> ${agent.product.merchant}</div>` : ''}
                        ${agent.product.rating ? `<div><strong>Rating:</strong> ${agent.product.rating} ⭐</div>` : ''}
                    </div>
                `;
            } else if (agentType === 'merchant' && agent.cart_data) {
                agentDetails = `
                    <div style="color: #374151; font-size: 15px; line-height: 1.8;">
                        <div><strong>Items:</strong> ${agent.cart_data.items?.length || 0}</div>
                        <div><strong>Subtotal:</strong> $${agent.cart_data.total_price || 'N/A'}</div>
                        ${agent.cart_data.merchant_id ? `<div><strong>Merchant:</strong> ${agent.cart_data.merchant_id}</div>` : ''}
                    </div>
                `;
            } else if (agentType === 'fraud') {
                const riskLevel = agent.risk_score < 0.3 ? 'Low' : agent.risk_score < 0.7 ? 'Medium' : 'High';
                const riskColor = agent.risk_score < 0.3 ? '#10b981' : agent.risk_score < 0.7 ? '#f59e0b' : '#dc2626';
                agentDetails = `
                    <div style="color: #374151; font-size: 15px; line-height: 1.8;">
                        <div><strong>Status:</strong> <span style="color: #10b981; font-weight: 600;">✓ Verified</span></div>
                        ${agent.risk_score !== undefined ? `<div><strong>Risk Assessment:</strong> <span style="color: ${riskColor}; font-weight: 600;">${riskLevel}</span></div>` : ''}
                    </div>
                `;
            } else if (agentType === 'payment_network') {
                agentDetails = `
                    <div style="color: #374151; font-size: 15px; line-height: 1.8;">
                        <div><strong>Status:</strong> <span style="color: #10b981; font-weight: 600;">✓ Payment Authorized</span></div>
                        ${agent.authorization?.transactionID ? `<div><strong>Order Number:</strong> <code style="background: #f3f4f6; padding: 2px 6px; border-radius: 3px; font-size: 13px;">${agent.authorization.transactionID}</code></div>` : ''}
                        ${agent.authorization?.authCode ? `<div><strong>Auth Code:</strong> ${agent.authorization.authCode}</div>` : ''}
                        ${agent.authorization?.amount ? `<div><strong>Amount Charged:</strong> $${agent.authorization.amount}</div>` : ''}
                    </div>
                `;
            }
            
            const agentTitles = {
                'shopping': 'Product Search',
                'merchant': 'Cart & Checkout',
                'fraud': 'Security Verification',
                'payment_network': 'Payment Processing'
            };
            
            stepsDiv.innerHTML += `
                <div style="background: white; padding: 20px; margin-bottom: 15px; border-radius: 8px; box-shadow: 0 1px 3px rgba(0,0,0,0.1);">
                    <div style="display: flex; align-items: center; gap: 12px; margin-bottom: 12px;">
                        <span style="font-size: 32px;">${agentIcons[agentType]}</span>
                        <strong style="font-size: 18px; color: #111827;">${agentTitles[agentType]}</strong>
                        <span style="color: #10b981; font-size: 20px; margin-left: auto;">✓</span>
                    </div>
                    ${agentDetails}
                </div>
            `;
        });
    }
    
    // Display final result
    resultDiv.style.display = 'block';
    
    if (result.status === 'completed') {
        const orderNum = result.agents?.payment_network?.authorization?.transactionID || 'N/A';
        const merchant = result.agents?.merchant?.cart_data?.merchant_id || 'Merchant';
        
        contentDiv.innerHTML = `
            <div style="text-align: center; padding: 30px;">
                <div style="font-size: 64px; margin-bottom: 20px;">✅</div>
                <h3 style="color: #10b981; margin-bottom: 10px; font-size: 24px;">Order Confirmed!</h3>
                <p style="color: #6b7280; font-size: 14px; margin-bottom: 25px;">Your purchase has been completed successfully</p>
                
                <div style="background: #f9fafb; padding: 25px; border-radius: 8px; margin-top: 20px; text-align: left; max-width: 500px; margin-left: auto; margin-right: auto;">
                    <div style="border-bottom: 1px solid #e5e7eb; padding-bottom: 15px; margin-bottom: 15px;">
                        <p style="font-size: 12px; color: #6b7280; margin-bottom: 5px;">ORDER NUMBER</p>
                        <p style="font-size: 16px; color: #111827; font-weight: 600; font-family: monospace;">${orderNum}</p>
                    </div>
                    
                    <div style="margin-bottom: 15px;">
                        <p style="font-size: 12px; color: #6b7280; margin-bottom: 5px;">PRODUCT</p>
                        <p style="font-size: 16px; color: #111827; font-weight: 600;">${result.final_result.product || 'Product'}</p>
                    </div>
                    
                    <div style="margin-bottom: 15px;">
                        <p style="font-size: 12px; color: #6b7280; margin-bottom: 5px;">SELLER</p>
                        <p style="font-size: 14px; color: #374151;">${merchant}</p>
                    </div>
                    
                    <div style="border-top: 2px solid #e5e7eb; padding-top: 15px; margin-top: 15px;">
                        <p style="font-size: 12px; color: #6b7280; margin-bottom: 5px;">TOTAL PAID</p>
                        <p style="font-size: 28px; color: #10b981; font-weight: 700;">$${result.final_result.price || 'N/A'}</p>
                    </div>
                </div>
                
                <p style="color: #6b7280; font-size: 13px; margin-top: 20px;">
                    📧 Confirmation email sent to your registered address
                </p>
            </div>
        `;
    } else {
        contentDiv.innerHTML = `
            <div style="text-align: center; padding: 30px;">
                <div style="font-size: 64px; margin-bottom: 20px;">❌</div>
                <h3 style="color: #dc2626; margin-bottom: 15px; font-size: 24px;">Transaction Failed</h3>
                <p style="font-size: 16px; color: #991b1b;">
                    ${result.error || 'Unable to complete purchase. Please try again.'}
                </p>
            </div>
        `;
    }
}

// A2A is now the only flow - no need to add extra buttons
