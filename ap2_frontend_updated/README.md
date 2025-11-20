# AP2 Payment Processor Frontend - Backend Integrated

Modern, responsive frontend that fully integrates with the AP2 Payment Processor backend.

## Features

✨ **Interactive Transaction Flow**
- Step-by-step mandate creation (Intent → Cart → Payment)
- Real-time backend integration
- Live fraud scoring display
- Transaction modality selection (human-present/not-present)

🧪 **API Testing Console**
- Test all backend endpoints directly
- View live API responses
- Validate mandate structure

📊 **Transaction History**
- View all processed transactions
- Track fraud scores
- Local persistence with localStorage

📚 **Complete Documentation**
- Inline API documentation
- Mandate type explanations
- Fraud scoring breakdown
- Backend status monitoring

## Quick Start

### Prerequisites
- Backend running at `http://localhost:8000`
- Any modern web browser

### Installation

1. **Extract the frontend files:**
   ```bash
   unzip ap2_frontend_updated.zip
   cd ap2_frontend_updated
   ```

2. **Start a local web server:**
   ```bash
   # Python 3
   python -m http.server 3000

   # Or use any other server
   # Node.js
   npx http-server -p 3000
   # Live Server (VS Code)
   # PHP
   php -S localhost:3000
   ```

3. **Open in browser:**
   ```
   http://localhost:3000
   ```

## Usage

### Interactive Demo

1. **Enter Shopping Intent**
   - Type what you're looking for (e.g., "Find white running shoes under $100")
   - Set max price
   - Click "Start Transaction"

2. **Create Intent Mandate**
   - Backend validates and creates mandate
   - View mandate details
   - Click "Approve & Continue"

3. **Create Cart Mandate**
   - Review cart items and pricing
   - Dual signatures created (merchant + user)
   - Click "Approve Cart"

4. **Create Payment Mandate**
   - Choose transaction modality:
     - **Human-Present**: Lower fraud risk
     - **Human-Not-Present**: Higher fraud risk
   - Click "Process Payment"

5. **View Authorization Result**
   - Fraud score displayed
   - Transaction status (authorized/declined)
   - Full transaction details
   - Network assignment

### API Testing

Click the "API Testing" tab to:
- Test Intent Mandate creation
- Test Cart Mandate creation
- Test Payment Mandate creation
- Test Transaction Authorization

Each test shows the live API response.

### Transaction History

View all processed transactions:
- Transaction ID
- Amount
- Status
- Timestamp
- Fraud Score

History persists in browser localStorage.

## Backend Integration

The frontend connects to the backend at:
```
http://localhost:8000/api/v1
```

### Required Backend Endpoints

- `POST /api/v1/mandates/intent` - Create intent mandate
- `POST /api/v1/mandates/cart` - Create cart mandate
- `POST /api/v1/mandates/payment` - Create payment mandate
- `POST /api/v1/transactions/authorize` - Authorize transaction
- `GET /health` - Health check

### Starting the Backend

```bash
cd ap2_payment_processor_complete
pip install -r requirements.txt
python main.py
```

Backend will run on `http://localhost:8000`

## Troubleshooting

### Backend Not Connecting

**Problem:** Status shows "Backend Offline"

**Solution:**
1. Verify backend is running: `python main.py`
2. Check backend is on `http://localhost:8000`
3. Click "Check Status" button to retry connection

### CORS Errors

**Problem:** "Access to XMLHttpRequest blocked by CORS"

**Solution:**
- Backend already has CORS enabled
- Ensure you're accessing frontend on a local server (not file://)
- Restart both frontend and backend

### Mandates Not Creating

**Problem:** "Failed to create mandate"

**Solution:**
1. Check backend is running and healthy
2. Verify API responses in API Testing tab
3. Check browser console for detailed errors (F12)
4. Restart backend and retry

## File Structure

```
ap2_frontend_updated/
├── index.html          # Main HTML file
├── styles.css          # Styling (modern, responsive)
├── app.js              # JavaScript with backend integration
└── README.md           # This file
```

## Technical Details

### Frontend Stack
- Pure HTML5
- CSS3 (responsive, no framework)
- Vanilla JavaScript (no jQuery/frameworks)
- Fetch API for backend communication

### Backend Communication

All API calls use the Fetch API:

```javascript
const response = await fetch(`${API_URL}/mandates/intent`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(mandateData)
});

const data = await response.json();
```

### State Management

- **In-Memory:** Current transaction state
- **Browser Storage:** Transaction history (localStorage)
- **No Framework:** Direct DOM manipulation

## Browser Compatibility

- Chrome/Edge (latest)
- Firefox (latest)
- Safari (latest)
- Mobile browsers (responsive design)

## Performance

- **Load Time:** < 500ms
- **API Response:** 100-1000ms (depends on backend)
- **Smooth animations:** 60fps

## Customization

### Change Backend URL

Edit `app.js`:
```javascript
const API_URL = 'http://localhost:8000/api/v1';  // Change this line
```

### Modify Styling

Edit `styles.css`:
- `:root` contains all color variables
- Easy to theme by changing CSS variables

### Add More Features

The JavaScript is modular and easy to extend:
- Add new transaction types
- Add authentication
- Add real-time updates
- Add more API endpoints

## Deployment

### Local Development
```bash
python -m http.server 3000
```

### Production Deployment

1. **Simple Server:**
   - Upload files to any web server
   - Serve as static files

2. **Docker:**
   ```dockerfile
   FROM nginx:alpine
   COPY . /usr/share/nginx/html
   ```

3. **Environment Variable:**
   - Create `.env` file or modify API_URL before deployment

## Integration with Backend Demo

This frontend is designed to work seamlessly with the AP2 Payment Processor Backend:

1. **Backend Running:** `python main.py`
2. **Frontend Running:** `python -m http.server 3000`
3. **Access:** `http://localhost:3000`
4. **Interact:** Use the interactive demo to test the full flow

## Support & Documentation

- **Backend Guide:** See ap2-backend-guide.pdf
- **API Reference:** See API_REFERENCE.md
- **Live Docs:** Backend Swagger UI at `http://localhost:8000/docs`

## License

Global Payments AP2 Payment Processor Frontend
