import time
import redis
from flask import Flask, request, jsonify

app = Flask(__name__)

# Connect to Redis (Service name 'redis' from docker-compose)
r = redis.Redis(host='redis', port=6379, decode_responses=True)

# --- CONFIGURATION ---
BUCKET_CAPACITY = 10  # Max burst allowed
REFILL_RATE = 1       # Tokens per second

def allow_request(user_ip):
    """
    Implements Token Bucket Algorithm using Redis.
    Returns True if allowed, False if limited.
    """
    # Redis Keys
    tokens_key = f"tokens:{user_ip}"
    timestamp_key = f"time:{user_ip}"
    
    current_time = time.time()
    
    # Get current state from Redis
    # pipeline() ensures we fetch both values together (Optimization)
    pipe = r.pipeline()
    pipe.get(tokens_key)
    pipe.get(timestamp_key)
    result = pipe.execute()
    
    tokens = float(result[0]) if result[0] else BUCKET_CAPACITY
    last_update = float(result[1]) if result[1] else current_time

    # 1. Refill the bucket based on time passed
    time_passed = current_time - last_update
    new_tokens = tokens + (time_passed * REFILL_RATE)
    
    # Cap tokens at bucket capacity
    if new_tokens > BUCKET_CAPACITY:
        new_tokens = BUCKET_CAPACITY
    
    # 2. Check if we can proceed
    if new_tokens >= 1:
        new_tokens -= 1
        
        # Update Redis with new values
        pipe = r.pipeline()
        pipe.set(tokens_key, new_tokens)
        pipe.set(timestamp_key, current_time)
        pipe.execute()
        return True, new_tokens
    else:
        return False, new_tokens

@app.route('/')
def home():
    return "Welcome to the API! Try /api/resource"

@app.route('/api/resource')
def sensitive_resource():
    # Identify user by IP address
    user_ip = request.remote_addr
    
    allowed, tokens_left = allow_request(user_ip)
    
    if allowed:
        return jsonify({
            "status": "success", 
            "message": "Data fetched successfully", 
            "tokens_remaining": round(tokens_left, 2)
        }), 200
    else:
        return jsonify({
            "error": "Too Many Requests", 
            "message": "Please wait before trying again."
        }), 429

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)