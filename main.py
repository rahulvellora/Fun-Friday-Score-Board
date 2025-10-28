from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request, Depends, HTTPException, status
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from typing import List
import json
import logging

# Import database and models
from database import get_db, create_tables, Team, Event, Score
from models import (
    TeamCreate, TeamUpdate, Team as TeamModel,
    EventCreate, EventUpdate, Event as EventModel,
    ScoreCreate, ScoreUpdate, Score as ScoreModel,
    ScoreboardData, LeaderboardEntry, TeamWithScores
)
from crud import TeamService, EventService, ScoreService

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Office Event Scoreboard", version="1.0.0")

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

# Templates
templates = Jinja2Templates(directory="templates")

# WebSocket Connection Manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(f"Client connected. Total connections: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        logger.info(f"Client disconnected. Total connections: {len(self.active_connections)}")

    async def send_personal_message(self, message: str, websocket: WebSocket):
        try:
            await websocket.send_text(message)
        except Exception as e:
            logger.error(f"Error sending personal message: {e}")

    async def broadcast(self, message: str):
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_text(message)
            except Exception as e:
                logger.error(f"Error broadcasting to connection: {e}")
                disconnected.append(connection)
        
        # Remove disconnected clients
        for connection in disconnected:
            self.disconnect(connection)

manager = ConnectionManager()

# Create tables on startup
@app.on_event("startup")
async def startup_event():
    create_tables()
    logger.info("Database tables created successfully")

# Helper function to get scoreboard data
def get_scoreboard_data(db: Session) -> dict:
    teams = TeamService.get_teams(db)
    events = EventService.get_events(db)
    leaderboard = ScoreService.get_leaderboard(db)
    
    # Get teams with total scores
    teams_with_scores = []
    for team in teams:
        total_score = ScoreService.get_team_total_score(db, team.id)
        teams_with_scores.append({
            "id": team.id,
            "name": team.name,
            "color": team.color,
            "created_at": team.created_at.isoformat(),
            "total_score": total_score
        })
    
    return {
        "teams": teams_with_scores,
        "events": [{"id": e.id, "name": e.name, "description": e.description or "", "created_at": e.created_at.isoformat()} for e in events],
        "leaderboard": leaderboard
    }

# Broadcast updated data to all clients
async def broadcast_update(db: Session, update_type: str = "data_update"):
    data = get_scoreboard_data(db)
    message = json.dumps({"type": update_type, "data": data})
    await manager.broadcast(message)

# Routes
@app.get("/", response_class=HTMLResponse)
async def viewer_page(request: Request):
    return templates.TemplateResponse("viewer.html", {"request": request})

@app.get("/admin", response_class=HTMLResponse)
async def admin_page(request: Request):
    return templates.TemplateResponse("admin.html", {"request": request})

# WebSocket endpoint
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket, db: Session = Depends(get_db)):
    await manager.connect(websocket)
    try:
        # Send initial data
        data = get_scoreboard_data(db)
        await manager.send_personal_message(
            json.dumps({"type": "initial_data", "data": data}), 
            websocket
        )
        
        while True:
            # Keep connection alive and handle any incoming messages
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)

# TEAM CRUD ENDPOINTS
@app.get("/api/teams", response_model=List[TeamModel])
async def get_teams(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Get all teams"""
    teams = TeamService.get_teams(db, skip=skip, limit=limit)
    return teams

@app.get("/api/teams/{team_id}", response_model=TeamModel)
async def get_team(team_id: int, db: Session = Depends(get_db)):
    """Get a specific team by ID"""
    team = TeamService.get_team(db, team_id)
    if not team:
        raise HTTPException(status_code=404, detail="Team not found")
    return team

@app.post("/api/teams", response_model=TeamModel, status_code=status.HTTP_201_CREATED)
async def create_team(team: TeamCreate, db: Session = Depends(get_db)):
    """Create a new team"""
    # Check if team name already exists
    existing_team = TeamService.get_team_by_name(db, team.name)
    if existing_team:
        raise HTTPException(status_code=400, detail="Team name already exists")
    
    new_team = TeamService.create_team(db, team)
    await broadcast_update(db, "team_added")
    return new_team

@app.put("/api/teams/{team_id}", response_model=TeamModel)
async def update_team(team_id: int, team_update: TeamUpdate, db: Session = Depends(get_db)):
    """Update a team"""
    # Check if new name conflicts with existing teams
    if team_update.name:
        existing_team = TeamService.get_team_by_name(db, team_update.name)
        if existing_team and existing_team.id != team_id:
            raise HTTPException(status_code=400, detail="Team name already exists")
    
    updated_team = TeamService.update_team(db, team_id, team_update)
    if not updated_team:
        raise HTTPException(status_code=404, detail="Team not found")
    
    await broadcast_update(db, "team_updated")
    return updated_team

@app.delete("/api/teams/{team_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_team(team_id: int, db: Session = Depends(get_db)):
    """Delete a team"""
    success = TeamService.delete_team(db, team_id)
    if not success:
        raise HTTPException(status_code=404, detail="Team not found")
    
    await broadcast_update(db, "team_deleted")

# EVENT CRUD ENDPOINTS
@app.get("/api/events", response_model=List[EventModel])
async def get_events(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Get all events"""
    events = EventService.get_events(db, skip=skip, limit=limit)
    return events

@app.get("/api/events/{event_id}", response_model=EventModel)
async def get_event(event_id: int, db: Session = Depends(get_db)):
    """Get a specific event by ID"""
    event = EventService.get_event(db, event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    return event

@app.post("/api/events", response_model=EventModel, status_code=status.HTTP_201_CREATED)
async def create_event(event: EventCreate, db: Session = Depends(get_db)):
    """Create a new event"""
    # Check if event name already exists
    existing_event = EventService.get_event_by_name(db, event.name)
    if existing_event:
        raise HTTPException(status_code=400, detail="Event name already exists")
    
    new_event = EventService.create_event(db, event)
    await broadcast_update(db, "event_added")
    return new_event

@app.put("/api/events/{event_id}", response_model=EventModel)
async def update_event(event_id: int, event_update: EventUpdate, db: Session = Depends(get_db)):
    """Update an event"""
    # Check if new name conflicts with existing events
    if event_update.name:
        existing_event = EventService.get_event_by_name(db, event_update.name)
        if existing_event and existing_event.id != event_id:
            raise HTTPException(status_code=400, detail="Event name already exists")
    
    updated_event = EventService.update_event(db, event_id, event_update)
    if not updated_event:
        raise HTTPException(status_code=404, detail="Event not found")
    
    await broadcast_update(db, "event_updated")
    return updated_event

@app.delete("/api/events/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_event(event_id: int, db: Session = Depends(get_db)):
    """Delete an event"""
    success = EventService.delete_event(db, event_id)
    if not success:
        raise HTTPException(status_code=404, detail="Event not found")
    
    await broadcast_update(db, "event_deleted")

# SCORE CRUD ENDPOINTS
@app.get("/api/scores", response_model=List[ScoreModel])
async def get_scores(skip: int = 0, limit: int = 100, db: Session = Depends(get_db)):
    """Get all scores"""
    scores = ScoreService.get_scores(db, skip=skip, limit=limit)
    return scores

@app.get("/api/scores/team/{team_id}", response_model=List[ScoreModel])
async def get_team_scores(team_id: int, db: Session = Depends(get_db)):
    """Get all scores for a specific team"""
    scores = ScoreService.get_scores_by_team(db, team_id)
    return scores

@app.get("/api/scores/event/{event_id}", response_model=List[ScoreModel])
async def get_event_scores(event_id: int, db: Session = Depends(get_db)):
    """Get all scores for a specific event"""
    scores = ScoreService.get_scores_by_event(db, event_id)
    return scores

@app.post("/api/scores", response_model=ScoreModel, status_code=status.HTTP_201_CREATED)
async def create_or_update_score(score: ScoreCreate, db: Session = Depends(get_db)):
    """Create or update a score"""
    # Verify team and event exist
    team = TeamService.get_team(db, score.team_id)
    if not team:
        raise HTTPException(status_code=404, detail="Team not found")
    
    event = EventService.get_event(db, score.event_id)
    if not event:
        raise HTTPException(status_code=404, detail="Event not found")
    
    updated_score = ScoreService.create_or_update_score(db, score)
    await broadcast_update(db, "score_updated")
    return updated_score

@app.put("/api/scores/{score_id}", response_model=ScoreModel)
async def update_score(score_id: int, score_update: ScoreUpdate, db: Session = Depends(get_db)):
    """Update a specific score"""
    updated_score = ScoreService.update_score(db, score_id, score_update)
    if not updated_score:
        raise HTTPException(status_code=404, detail="Score not found")
    
    await broadcast_update(db, "score_updated")
    return updated_score

@app.delete("/api/scores/{score_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_score(score_id: int, db: Session = Depends(get_db)):
    """Delete a score"""
    success = ScoreService.delete_score(db, score_id)
    if not success:
        raise HTTPException(status_code=404, detail="Score not found")
    
    await broadcast_update(db, "score_deleted")

# SCOREBOARD DATA ENDPOINTS
@app.get("/api/scoreboard")
async def get_scoreboard(db: Session = Depends(get_db)):
    """Get complete scoreboard data"""
    return get_scoreboard_data(db)

@app.get("/api/leaderboard")
async def get_leaderboard(db: Session = Depends(get_db)):
    """Get current leaderboard"""
    return ScoreService.get_leaderboard(db)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)