from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from typing import List, Dict, Any
import json
import asyncio
from dataclasses import dataclass, asdict
from datetime import datetime

app = FastAPI(title="Office Event Scoreboard")

# Mount static files and templates
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")

# Data Models
@dataclass
class Team:
    id: str
    name: str
    color: str = "#3B82F6"  # Default blue color

@dataclass
class Event:
    id: str
    name: str

@dataclass
class ScoreUpdate:
    event_id: str
    team_id: str
    score: int
    timestamp: str

# In-memory storage
class DataStore:
    def __init__(self):
        self.teams: Dict[str, Team] = {}
        self.events: Dict[str, Event] = {}
        self.scores: Dict[str, Dict[str, int]] = {}  # {event_id: {team_id: score}}
        
    def add_team(self, team: Team) -> None:
        self.teams[team.id] = team
        # Initialize scores for existing events
        for event_id in self.events:
            if event_id not in self.scores:
                self.scores[event_id] = {}
            self.scores[event_id][team.id] = 0
    
    def add_event(self, event: Event) -> None:
        self.events[event.id] = event
        # Initialize scores for existing teams
        self.scores[event.id] = {}
        for team_id in self.teams:
            self.scores[event.id][team_id] = 0
    
    def update_score(self, event_id: str, team_id: str, score: int) -> None:
        if event_id not in self.scores:
            self.scores[event_id] = {}
        self.scores[event_id][team_id] = score
    
    def get_totals(self) -> Dict[str, int]:
        totals = {}
        for team_id in self.teams:
            total = 0
            for event_scores in self.scores.values():
                total += event_scores.get(team_id, 0)
            totals[team_id] = total
        return totals
    
    def get_leaderboard(self) -> List[Dict[str, Any]]:
        totals = self.get_totals()
        leaderboard = []
        for team_id, team in self.teams.items():
            leaderboard.append({
                "team": asdict(team),
                "total_score": totals.get(team_id, 0)
            })
        # Sort by total score descending
        leaderboard.sort(key=lambda x: x["total_score"], reverse=True)
        return leaderboard
    
    def get_full_state(self) -> Dict[str, Any]:
        return {
            "teams": {k: asdict(v) for k, v in self.teams.items()},
            "events": {k: asdict(v) for k, v in self.events.items()},
            "scores": self.scores,
            "totals": self.get_totals(),
            "leaderboard": self.get_leaderboard()
        }

# Global data store
data_store = DataStore()

# WebSocket Connection Manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []
    
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        # Send current state to new connection
        await websocket.send_text(json.dumps({
            "type": "full_state",
            "data": data_store.get_full_state()
        }))
    
    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
    
    async def broadcast(self, message: str):
        for connection in self.active_connections.copy():
            try:
                await connection.send_text(message)
            except WebSocketDisconnect:
                self.disconnect(connection)

manager = ConnectionManager()

# WebSocket endpoint
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_text()
            # Echo back for keep-alive
            await websocket.send_text(json.dumps({"type": "pong"}))
    except WebSocketDisconnect:
        manager.disconnect(websocket)

# API Routes
@app.post("/api/teams")
async def add_team(request: Request):
    form = await request.form()
    team_name = form.get("name", "").strip()
    
    if not team_name:
        return {"error": "Team name is required"}
    
    # Generate team ID and color
    team_id = team_name.lower().replace(" ", "_")
    colors = ["#EF4444", "#3B82F6", "#10B981", "#F59E0B", "#8B5CF6", "#EC4899", "#06B6D4"]
    color = colors[len(data_store.teams) % len(colors)]
    
    team = Team(id=team_id, name=team_name, color=color)
    data_store.add_team(team)
    
    # Broadcast update
    await manager.broadcast(json.dumps({
        "type": "team_added",
        "data": data_store.get_full_state()
    }))
    
    return {"success": True, "team": asdict(team)}

@app.post("/api/events")
async def add_event(request: Request):
    form = await request.form()
    event_name = form.get("name", "").strip()
    
    if not event_name:
        return {"error": "Event name is required"}
    
    event_id = event_name.lower().replace(" ", "_")
    event = Event(id=event_id, name=event_name)
    data_store.add_event(event)
    
    # Broadcast update
    await manager.broadcast(json.dumps({
        "type": "event_added",
        "data": data_store.get_full_state()
    }))
    
    return {"success": True, "event": asdict(event)}

@app.post("/api/scores")
async def update_score(request: Request):
    form = await request.form()
    event_id = form.get("event_id", "")
    team_id = form.get("team_id", "")
    score = int(form.get("score", 0))
    
    data_store.update_score(event_id, team_id, score)
    
    # Broadcast update
    await manager.broadcast(json.dumps({
        "type": "score_updated",
        "data": data_store.get_full_state()
    }))
    
    return {"success": True}

@app.get("/api/state")
async def get_state():
    return data_store.get_full_state()

# Route handlers for serving HTML
@app.get("/", response_class=HTMLResponse)
async def viewer(request: Request):
    return templates.TemplateResponse("viewer.html", {"request": request})

@app.get("/admin", response_class=HTMLResponse)
async def admin(request: Request):
    return templates.TemplateResponse("admin.html", {"request": request})

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)