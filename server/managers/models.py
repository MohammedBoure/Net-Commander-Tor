# managers/models.py
from sqlalchemy import create_engine, Column, Integer, String, Float, Text, ForeignKey, DateTime
from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.sql import func
import datetime

Base = declarative_base()

class Client(Base):
    __tablename__ = 'clients'
    
    id = Column(Integer, primary_key=True)
    uid = Column(String, unique=True, nullable=False)  # Device Name or Unique ID
    ip = Column(String)
    platform = Column(String)
    status = Column(String, default="offline")
    first_seen = Column(DateTime(timezone=True), server_default=func.now())
    last_seen = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationship to logs
    logs = relationship("ActivityLog", back_populates="client", cascade="all, delete")

    def to_dict(self):
        return {
            "name": self.uid,
            "ip": self.ip,
            "platform": self.platform,
            "status": self.status,
            "last_seen": str(self.last_seen)
        }

class ActivityLog(Base):
    __tablename__ = 'activity_logs'
    
    id = Column(Integer, primary_key=True)
    client_id = Column(Integer, ForeignKey('clients.id'))
    type = Column(String)  # e.g., 'command', 'connect', 'error', 'info'
    content = Column(Text) # The command output or log message
    timestamp = Column(DateTime(timezone=True), server_default=func.now())
    
    client = relationship("Client", back_populates="logs")

    def to_dict(self):
        return {
            "type": self.type,
            "content": self.content,
            "timestamp": str(self.timestamp)
        }