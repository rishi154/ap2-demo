// Configuration
const API_URL = 'http://localhost:8000/api/v1';

// Transaction flow functions
async function startTransaction() {
    console.log('🔍 Frontend: Starting transaction');
    
    const intentText = document.getElementById('intent-input').value;
    const maxPrice = document.getElementById('max-price').value;

    if (!intentText) {
        alert('Please enter your shopping intent');
        return;
    }

    try {
        const requestData = {
            user_id: 'user_demo',
            intent_text: intentText,
            conditions: { max_price: parseFloat(maxPrice) },
            expires_at: new Date(Date.now() + 30 * 24 * 60 * 60 * 1000).toISOString(),
            signature: 'test_signature_' + Date.now()
        };

        console.log('🔍 Frontend: Sending request:', requestData);

        const response = await fetch(`${API_URL}/mandates/intent`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(requestData)
        });

        console.log('🔍 Frontend: Response status:', response.status);
        const result = await response.json();
        console.log('🔍 Frontend: Response data:', result);

        if (response.ok) {
            document.getElementById('intent-mandate').textContent = JSON.stringify(result, null, 2);
            document.getElementById('intent-step').style.display = 'block';
        } else {
            throw new Error(result.detail || 'Failed to create intent mandate');
        }
    } catch (error) {
        console.error('🔍 Frontend: Error:', error);
        alert('Error: ' + error.message);
    }
}

// Initialize app
document.addEventListener('DOMContentLoaded', function() {
    console.log('🔍 Frontend: App initialized');
});