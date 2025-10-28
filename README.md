# Office Event Scoreboard

A real-time scoreboard application for office competitions with admin dashboard and public viewer display.

## Features

- Real-time score updates via WebSockets
- Admin dashboard for managing teams, events, and scores
- Public viewer interface optimized for large displays
- Animated, colorful UI with modern design
- Support for multiple simultaneous viewers and admins

## Setup

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Run the application:
```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

3. Access the application:
- Admin Dashboard: http://localhost:8000/admin
- Viewer Display: http://localhost:8000/

## Architecture

- Backend: FastAPI with WebSocket support
- Frontend: HTML/CSS/JavaScript with TailwindCSS
- Real-time: WebSocket communication
- Storage: In-memory data structure