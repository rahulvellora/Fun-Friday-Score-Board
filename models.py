from pydantic import BaseModel, Field
from typing import List, Optional
from datetime import datetime

# Team Models
class TeamBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    color: Optional[str] = Field(None, pattern=r'^#[0-9A-Fa-f]{6}$')

class TeamCreate(TeamBase):
    pass

class TeamUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    color: Optional[str] = Field(None, pattern=r'^#[0-9A-Fa-f]{6}$')

class Team(BaseModel):
    id: int
    name: str
    color: str
    created_at: datetime
    
    class Config:
        from_attributes = True

class TeamWithScores(Team):
    total_score: float = 0.0

# Event Models
class EventBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=500)

class EventCreate(EventBase):
    pass

class EventUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=500)

class Event(EventBase):
    id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

# Score Models
class ScoreBase(BaseModel):
    team_id: int
    event_id: int
    score: float = Field(..., ge=0)

class ScoreCreate(ScoreBase):
    pass

class ScoreUpdate(BaseModel):
    score: float = Field(..., ge=0)

class Score(ScoreBase):
    id: int
    updated_at: datetime
    
    class Config:
        from_attributes = True

class ScoreWithDetails(Score):
    team_name: str
    event_name: str

# Response Models
class TeamScores(BaseModel):
    team: Team
    scores: List[Score]
    total_score: float

class EventScores(BaseModel):
    event: Event
    scores: List[ScoreWithDetails]

class LeaderboardEntry(BaseModel):
    team: Team
    total_score: float
    rank: int

class ScoreboardData(BaseModel):
    teams: List[TeamWithScores]
    events: List[Event]
    leaderboard: List[LeaderboardEntry]

# WebSocket Messages
class WebSocketMessage(BaseModel):
    type: str
    data: dict