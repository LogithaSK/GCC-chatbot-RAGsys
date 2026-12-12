#!/bin/bash

# Navigate to the project root directory
cd "$(dirname "$0")"

echo "Starting GCC Backend..."

# Start backend in a new terminal
(
    cd backend
    export PYTHONPATH="$(pwd)/chroma_patch_test:$PYTHONPATH"
    python -m uvicorn main:app --reload --port 8000
) &

BACKEND_PID=$!

# Wait for backend initialization
sleep 5

echo "Starting GCC Frontend..."

# Start frontend
(
    cd frontend
    npm run dev
) &

FRONTEND_PID=$!

echo ""
echo "GCC Chatbot started!"
echo "Backend:  http://127.0.0.1:8000"
echo "Frontend: http://localhost:5173"
echo ""
echo "Press Ctrl+C to stop the services."

wait