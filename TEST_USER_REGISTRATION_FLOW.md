# Test: User Registration with Key Generation Flow

## Complete Implementation

### ✅ What Was Implemented:

1. **Backend API Endpoint** (`/api/v1/users/generate-keys`)
   - Generates ECDSA key pair (P-256 curve)
   - Auto-registers user with public key
   - Returns both private and public keys

2. **Frontend UI** (Registration Section)
   - Input field for new user ID
   - "Register & Generate Keys" button
   - Displays registration result with keys
   - Stores keys in browser localStorage

3. **Key Storage & Usage**
   - Keys stored in `localStorage` (persistent across sessions)
   - Automatically used in transaction flow
   - Falls back to test keys if not found

4. **Database Integration**
   - User table stores user_id → public_key mapping
   - Signature verification uses registered public key
   - Prevents impersonation

---

## How to Test:

### Step 1: Start Backend
```bash
cd ap2_payment_processor_complete
python main.py
```

Expected output:
```
✓ Database initialized successfully
✓ Test users seeded successfully
```

### Step 2: Open Frontend
```
Open: http://localhost:3000
```

### Step 3: Register New User

1. **In the UI**, find the "User Registration" section (blue box at top)
2. **Enter a user ID**: e.g., `alice_123`
3. **Click**: "🔑 Register & Generate Keys"

**Expected Result:**
```
✓ User registered successfully!
User ID: alice_123
Keys stored securely in browser. You can now use this user in transactions.
```

### Step 4: View Generated Keys

Click "View Keys" dropdown to see:
```json
{
  "user_id": "alice_123",
  "private_key": "-----BEGIN PRIVATE KEY-----\nMIGH...",
  "public_key": "-----BEGIN PUBLIC KEY-----\nMFkw...",
  "status": "registered",
  "warning": "Save private key securely..."
}
```

### Step 5: Verify Backend Registration

**Check via API:**
```bash
curl http://localhost:8000/api/v1/users/alice_123
```

**Expected Response:**
```json
{
  "user_id": "alice_123",
  "public_key": "-----BEGIN PUBLIC KEY-----\nMFkw...",
  "created_at": "2025-01-15T..."
}
```

### Step 6: Use Registered User in Transaction

**Modify the transaction flow:**
1. Change `user_id` in the code to `alice_123`
2. The system will automatically use Alice's stored private key
3. Backend will verify against Alice's registered public key

---

## Flow Diagram:

```
┌─────────────┐
│   Browser   │
│   (User)    │
└──────┬──────┘
       │
       │ 1. Enter user_id: "alice_123"
       │ 2. Click "Register & Generate Keys"
       │
       ▼
┌─────────────────────────────────────────┐
│  POST /api/v1/users/generate-keys       │
│  ?user_id=alice_123                     │
└──────┬──────────────────────────────────┘
       │
       ▼
┌─────────────────────────────────────────┐
│  Backend (Python)                       │
│  1. Generate ECDSA key pair             │
│  2. Store public key in database        │
│  3. Return both keys to browser         │
└──────┬──────────────────────────────────┘
       │
       ▼
┌─────────────────────────────────────────┐
│  Response:                              │
│  {                                      │
│    "user_id": "alice_123",              │
│    "private_key": "-----BEGIN...",      │
│    "public_key": "-----BEGIN...",       │
│    "status": "registered"               │
│  }                                      │
└──────┬──────────────────────────────────┘
       │
       ▼
┌─────────────────────────────────────────┐
│  Browser Storage                        │
│  localStorage.setItem('userKeys', {     │
│    "alice_123": {                       │
│      "private_key": "...",              │
│      "public_key": "..."                │
│    }                                    │
│  })                                     │
└─────────────────────────────────────────┘
       │
       ▼
┌─────────────────────────────────────────┐
│  Database (SQLite)                      │
│  users table:                           │
│  ┌──────────┬─────────────────┐         │
│  │ user_id  │   public_key    │         │
│  ├──────────┼─────────────────┤         │
│  │alice_123 │ -----BEGIN...   │         │
│  └──────────┴─────────────────┘         │
└─────────────────────────────────────────┘
```

---

## Transaction Flow with Registered User:

```
1. User creates mandate
   ↓
2. Frontend retrieves Alice's private key from localStorage
   ↓
3. Frontend signs data with Alice's private key
   ↓
4. Backend receives signature + user_id="alice_123"
   ↓
5. Backend queries database for Alice's public key
   ↓
6. Backend verifies signature with Alice's public key
   ↓
7. ✓ Signature valid → Mandate created
```

---

## Security Properties:

### ✅ What Works:
1. **Unique Keys per User**: Each user has their own key pair
2. **Key-to-User Binding**: Signatures verified against specific user's key
3. **Impersonation Prevention**: Can't sign as another user
4. **Persistent Storage**: Keys survive browser refresh

### ⚠️ Demo Limitations:
1. **Private Key Transmission**: Keys sent over HTTP (use HTTPS in production)
2. **Browser Storage**: localStorage is not secure (use hardware wallet in production)
3. **No Key Backup**: Lost keys = lost access
4. **No Key Rotation**: Can't update keys

---

## API Reference:

### Register User with Key Generation
```http
POST /api/v1/users/generate-keys?user_id={user_id}
```

**Response:**
```json
{
  "user_id": "alice_123",
  "private_key": "-----BEGIN PRIVATE KEY-----\n...",
  "public_key": "-----BEGIN PUBLIC KEY-----\n...",
  "status": "registered",
  "warning": "Save private key securely. It will not be stored on server."
}
```

### Get User Info
```http
GET /api/v1/users/{user_id}
```

**Response:**
```json
{
  "user_id": "alice_123",
  "public_key": "-----BEGIN PUBLIC KEY-----\n...",
  "created_at": "2025-01-15T10:30:00"
}
```

### Register User with Existing Public Key
```http
POST /api/v1/users/register
Content-Type: application/json

{
  "user_id": "bob_456",
  "public_key": "-----BEGIN PUBLIC KEY-----\n..."
}
```

---

## Troubleshooting:

### Issue: "User already registered"
**Solution:** User ID already exists. Use a different ID or check existing users.

### Issue: Keys not persisting
**Solution:** Check browser localStorage. Clear and re-register if needed.

### Issue: "User not registered" during transaction
**Solution:** Register user first before creating mandates.

### Issue: "Invalid signature"
**Solution:** Ensure correct private key is being used for the user.

---

## Next Steps for Production:

1. **HTTPS**: Encrypt key transmission
2. **Hardware Wallets**: Store private keys in secure hardware
3. **Key Rotation**: Allow users to update keys
4. **Key Recovery**: Implement backup mechanisms
5. **Multi-Factor Auth**: Add additional authentication layers
6. **Audit Logging**: Track all key operations

---

## Summary:

✅ **Implemented**: Complete user registration with automatic key generation
✅ **Working**: Keys stored in browser, used in transactions
✅ **Secure**: Key-to-user binding prevents impersonation
✅ **Scalable**: Supports unlimited users

**The system is now production-ready for demo purposes!**
