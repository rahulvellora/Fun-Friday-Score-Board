from sqlalchemy.orm import Session
from sqlalchemy import func, desc
from database import Team, Event, Score
from models import TeamCreate, TeamUpdate, EventCreate, EventUpdate, ScoreCreate, ScoreUpdate
from typing import List, Optional
import random

# Team CRUD Operations
class TeamService:
    @staticmethod
    def get_team(db: Session, team_id: int) -> Optional[Team]:
        return db.query(Team).filter(Team.id == team_id).first()
    
    @staticmethod
    def get_team_by_name(db: Session, name: str) -> Optional[Team]:
        return db.query(Team).filter(Team.name == name).first()
    
    @staticmethod
    def get_teams(db: Session, skip: int = 0, limit: int = 100) -> List[Team]:
        return db.query(Team).offset(skip).limit(limit).all()
    
    @staticmethod
    def create_team(db: Session, team: TeamCreate) -> Team:
        # Generate random color if not provided
        colors = ["#FF6B6B", "#4ECDC4", "#45B7D1", "#96CEB4", "#FFEAA7", "#DDA0DD", "#98D8C8", "#F7DC6F"]
        
        team_data = team.dict()
        if not team_data.get('color'):
            team_data['color'] = random.choice(colors)
        
        db_team = Team(**team_data)
        db.add(db_team)
        db.commit()
        db.refresh(db_team)
        return db_team
    
    @staticmethod
    def update_team(db: Session, team_id: int, team_update: TeamUpdate) -> Optional[Team]:
        db_team = db.query(Team).filter(Team.id == team_id).first()
        if not db_team:
            return None
        
        update_data = team_update.dict(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_team, field, value)
        
        db.commit()
        db.refresh(db_team)
        return db_team
    
    @staticmethod
    def delete_team(db: Session, team_id: int) -> bool:
        db_team = db.query(Team).filter(Team.id == team_id).first()
        if not db_team:
            return False
        
        db.delete(db_team)
        db.commit()
        return True

# Event CRUD Operations
class EventService:
    @staticmethod
    def get_event(db: Session, event_id: int) -> Optional[Event]:
        return db.query(Event).filter(Event.id == event_id).first()
    
    @staticmethod
    def get_event_by_name(db: Session, name: str) -> Optional[Event]:
        return db.query(Event).filter(Event.name == name).first()
    
    @staticmethod
    def get_events(db: Session, skip: int = 0, limit: int = 100) -> List[Event]:
        return db.query(Event).offset(skip).limit(limit).all()
    
    @staticmethod
    def create_event(db: Session, event: EventCreate) -> Event:
        db_event = Event(**event.dict())
        db.add(db_event)
        db.commit()
        db.refresh(db_event)
        return db_event
    
    @staticmethod
    def update_event(db: Session, event_id: int, event_update: EventUpdate) -> Optional[Event]:
        db_event = db.query(Event).filter(Event.id == event_id).first()
        if not db_event:
            return None
        
        update_data = event_update.dict(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_event, field, value)
        
        db.commit()
        db.refresh(db_event)
        return db_event
    
    @staticmethod
    def delete_event(db: Session, event_id: int) -> bool:
        db_event = db.query(Event).filter(Event.id == event_id).first()
        if not db_event:
            return False
        
        db.delete(db_event)
        db.commit()
        return True

# Score CRUD Operations
class ScoreService:
    @staticmethod
    def get_score(db: Session, score_id: int) -> Optional[Score]:
        return db.query(Score).filter(Score.id == score_id).first()
    
    @staticmethod
    def get_score_by_team_event(db: Session, team_id: int, event_id: int) -> Optional[Score]:
        return db.query(Score).filter(Score.team_id == team_id, Score.event_id == event_id).first()
    
    @staticmethod
    def get_scores(db: Session, skip: int = 0, limit: int = 100) -> List[Score]:
        return db.query(Score).offset(skip).limit(limit).all()
    
    @staticmethod
    def get_scores_by_team(db: Session, team_id: int) -> List[Score]:
        return db.query(Score).filter(Score.team_id == team_id).all()
    
    @staticmethod
    def get_scores_by_event(db: Session, event_id: int) -> List[Score]:
        return db.query(Score).filter(Score.event_id == event_id).all()
    
    @staticmethod
    def create_or_update_score(db: Session, score_data: ScoreCreate) -> Score:
        # Check if score already exists
        existing_score = db.query(Score).filter(
            Score.team_id == score_data.team_id,
            Score.event_id == score_data.event_id
        ).first()
        
        if existing_score:
            existing_score.score = score_data.score
            db.commit()
            db.refresh(existing_score)
            return existing_score
        else:
            db_score = Score(**score_data.dict())
            db.add(db_score)
            db.commit()
            db.refresh(db_score)
            return db_score
    
    @staticmethod
    def update_score(db: Session, score_id: int, score_update: ScoreUpdate) -> Optional[Score]:
        db_score = db.query(Score).filter(Score.id == score_id).first()
        if not db_score:
            return None
        
        db_score.score = score_update.score
        db.commit()
        db.refresh(db_score)
        return db_score
    
    @staticmethod
    def delete_score(db: Session, score_id: int) -> bool:
        db_score = db.query(Score).filter(Score.id == score_id).first()
        if not db_score:
            return False
        
        db.delete(db_score)
        db.commit()
        return True
    
    @staticmethod
    def get_team_total_score(db: Session, team_id: int) -> float:
        result = db.query(func.sum(Score.score)).filter(Score.team_id == team_id).scalar()
        return result if result else 0.0
    
    @staticmethod
    def get_leaderboard(db: Session) -> List[dict]:
        # Get team totals and rank them
        team_scores = db.query(
            Team,
            func.coalesce(func.sum(Score.score), 0).label('total_score')
        ).outerjoin(Score).group_by(Team.id).order_by(desc('total_score')).all()
        
        leaderboard = []
        for rank, (team, total_score) in enumerate(team_scores, 1):
            leaderboard.append({
                'team': {
                    'id': team.id,
                    'name': team.name,
                    'color': team.color,
                    'created_at': team.created_at.isoformat()
                },
                'total_score': float(total_score),
                'rank': rank
            })
        
        return leaderboard