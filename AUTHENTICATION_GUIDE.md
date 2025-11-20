# Authentication Implementation Guide

## Overview

The authentication system has been implemented with the following features:

### Security Features
- ✅ Bcrypt password hashing
- ✅ JWT access and refresh tokens
- ✅ Token blacklisting on logout (using Redis)
- ✅ Protection against user enumeration
- ✅ Timezone-aware timestamps
- ✅ Proper error handling and logging

---

## Endpoints

### 1. **POST /auth/register**
Register a new user with hashed password.

**Request:**
```json
{
  "email": "user@example.com",
  "password": "securepassword123",
  "username": "johndoe"
}
```

**Response:**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "user": {
    "id": 1,
    "email": "user@example.com",
    "username": "johndoe"
  }
}
```

---

### 2. **POST /auth/login**
Login with email and password.

**Request:**
```json
{
  "email": "user@example.com",
  "password": "securepassword123"
}
```

**Response:**
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "refresh_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "user": {
    "id": 1,
    "email": "user@example.com",
    "username": "johndoe"
  }
}
```

---

### 3. **POST /auth/logout**
Logout and blacklist the current token.

**Headers:**
```
Authorization: Bearer <access_token>
```

**Response:**
```json
{
  "message": "Logout successful",
  "detail": "Token has been invalidated"
}
```

---

## Protecting Routes

Use the `get_current_user` dependency to protect routes:

### Required Authentication

```python
from fastapi import APIRouter, Depends
from utils.AuthDependency import get_current_user

router = APIRouter()

@router.get("/profile")
async def get_profile(current_user = Depends(get_current_user)):
    """Protected route - requires valid JWT token"""
    user_email = current_user["sub"]
    user_id = current_user["user_id"]
    username = current_user["username"]

    return {
        "email": user_email,
        "id": user_id,
        "username": username
    }

@router.post("/content/create")
async def create_content(
    title: str,
    body: str,
    current_user = Depends(get_current_user)
):
    """Only authenticated users can create content"""
    user_id = current_user["user_id"]

    # Create content for this user
    return {"message": "Content created", "author_id": user_id}
```

### Optional Authentication

```python
from utils.AuthDependency import get_current_user_optional

@router.get("/public-content")
async def get_content(current_user = Depends(get_current_user_optional)):
    """Route accessible to both authenticated and anonymous users"""

    if current_user:
        # Show personalized content
        return {"message": f"Hello {current_user['username']}!"}
    else:
        # Show public content
        return {"message": "Hello guest!"}
```

---

## Client Usage Examples

### JavaScript/Fetch

```javascript
// Register
const register = async () => {
  const response = await fetch('http://localhost:8000/auth/register', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      email: 'user@example.com',
      password: 'securepassword123',
      username: 'johndoe'
    })
  });
  const data = await response.json();
  localStorage.setItem('access_token', data.access_token);
  localStorage.setItem('refresh_token', data.refresh_token);
};

// Login
const login = async () => {
  const response = await fetch('http://localhost:8000/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      email: 'user@example.com',
      password: 'securepassword123'
    })
  });
  const data = await response.json();
  localStorage.setItem('access_token', data.access_token);
  localStorage.setItem('refresh_token', data.refresh_token);
};

// Access protected route
const getProfile = async () => {
  const token = localStorage.getItem('access_token');
  const response = await fetch('http://localhost:8000/profile', {
    headers: {
      'Authorization': `Bearer ${token}`
    }
  });
  return await response.json();
};

// Logout
const logout = async () => {
  const token = localStorage.getItem('access_token');
  await fetch('http://localhost:8000/auth/logout', {
    method: 'POST',
    headers: {
      'Authorization': `Bearer ${token}`
    }
  });
  localStorage.removeItem('access_token');
  localStorage.removeItem('refresh_token');
};
```

### Python/Requests

```python
import requests

# Register
response = requests.post('http://localhost:8000/auth/register', json={
    'email': 'user@example.com',
    'password': 'securepassword123',
    'username': 'johndoe'
})
tokens = response.json()
access_token = tokens['access_token']

# Access protected route
headers = {'Authorization': f'Bearer {access_token}'}
response = requests.get('http://localhost:8000/profile', headers=headers)
print(response.json())

# Logout
requests.post('http://localhost:8000/auth/logout', headers=headers)
```

---

## Environment Variables

Add to your `.env` file:

```env
# JWT Configuration
JWT_SECRET_KEY=your-super-secret-key-change-this-in-production-min-32-chars
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7

# Database
DB_HOST=localhost
DB_PORT=5432
DB_NAME=your_database
DB_USER=your_user
DB_PASSWORD=your_password

# Redis (for token blacklisting)
REDIS_HOST=localhost
REDIS_PORT=6379
```

**IMPORTANT:** Generate a strong JWT secret key:
```bash
# Python
python -c "import secrets; print(secrets.token_urlsafe(32))"

# Or OpenSSL
openssl rand -hex 32
```

---

## Database Schema

Ensure your `users` table has the following structure:

```sql
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) UNIQUE NOT NULL,
    username VARCHAR(100) UNIQUE NOT NULL,
    password VARCHAR(255) NOT NULL,  -- Bcrypt hashed
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_users_username ON users(username);
```

---

## Security Best Practices

1. **Never log passwords** - Passwords are hashed before storage
2. **Use HTTPS in production** - JWT tokens should only be transmitted over HTTPS
3. **Keep SECRET_KEY secure** - Never commit it to version control
4. **Short access token expiry** - 30 minutes is recommended
5. **Redis for blacklist** - Ensure Redis is running for logout to work
6. **Rate limiting** - Consider adding rate limiting to prevent brute force attacks
7. **Password requirements** - Add validation for password strength on frontend/backend

---

## Testing

```bash
# Install dependencies
uv sync

# Run the server
uvicorn main:app --reload

# Test registration
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com","password":"test123","username":"testuser"}'

# Test login
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"test@example.com","password":"test123"}'

# Test protected route (replace TOKEN with actual token)
curl http://localhost:8000/profile \
  -H "Authorization: Bearer TOKEN"

# Test logout
curl -X POST http://localhost:8000/auth/logout \
  -H "Authorization: Bearer TOKEN"
```

---

## Files Created/Modified

### Created:
- `utils/AuthUtils.py` - Password hashing and JWT utilities
- `utils/AuthDependency.py` - Authentication middleware for routes

### Modified:
- `routers/auth.py` - Secure login, register, and logout endpoints
- `pyproject.toml` - Added bcrypt and python-jose dependencies

---

## Next Steps

1. ✅ Install dependencies: `uv sync`
2. ✅ Set environment variables in `.env`
3. ✅ Ensure PostgreSQL is running
4. ✅ Ensure Redis is running
5. ✅ Create users table in database
6. ⬜ Implement refresh token endpoint
7. ⬜ Add rate limiting middleware
8. ⬜ Add password reset functionality
