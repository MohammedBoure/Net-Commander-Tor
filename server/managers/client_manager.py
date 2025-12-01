# managers/client_manager.py
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, scoped_session
from .models import Base, Client, ActivityLog
import datetime

class ClientManager:
    """
    Handles Database interactions using SQLAlchemy.
    Replaces the old JSON file system with a robust SQLite DB.
    """
    def __init__(self, db_path):
        # Setup Database Engine
        self.engine = create_engine(f'sqlite:///{db_path}', connect_args={'check_same_thread': False})
        Base.metadata.create_all(self.engine) # Create tables if not exist
        
        # Scoped session is safer for threaded apps (SocketIO)
        self.Session = scoped_session(sessionmaker(bind=self.engine))
        
        self.sid_map = {} # Runtime cache: SID -> Client Name

    def _get_session(self):
        return self.Session()

    def register_client(self, sid, data, ip):
        """Register or Update client in DB and log the connection."""
        name = data.get('name')
        if not name: return False

        self.sid_map[sid] = name
        session = self._get_session()
        
        try:
            # Check if client exists
            client = session.query(Client).filter_by(uid=name).first()
            
            if not client:
                # New Client
                client = Client(uid=name, ip=ip, platform=data.get('platform', 'Unknown'))
                session.add(client)
                self.log_activity(name, "system", "New device registered", session=session)
            else:
                # Update existing
                client.ip = ip
                client.status = "online"
                client.last_seen = datetime.datetime.now()
            
            session.commit()
            return True
        except Exception as e:
            session.rollback()
            print(f"[!] DB Error: {e}")
            return False
        finally:
            session.close()

    def disconnect_client(self, sid):
        name = self.sid_map.pop(sid, None)
        if name:
            session = self._get_session()
            try:
                client = session.query(Client).filter_by(uid=name).first()
                if client:
                    client.status = "offline"
                    client.last_seen = datetime.datetime.now()
                    session.commit()
            finally:
                session.close()
            return name
        return None

    def log_activity(self, client_name, log_type, content, session=None):
        """
        Universal Logger: Stores commands, errors, and info to DB.
        """
        local_session = False
        if session is None:
            session = self._get_session()
            local_session = True
            
        try:
            client = session.query(Client).filter_by(uid=client_name).first()
            if client:
                log = ActivityLog(client_id=client.id, type=log_type, content=content)
                session.add(log)
                if local_session: session.commit()
        except:
            if local_session: session.rollback()
        finally:
            if local_session: session.close()

    def get_all_clients(self):
        """Return list of clients for API"""
        session = self._get_session()
        try:
            clients = session.query(Client).all()
            # Update online status based on memory map
            results = {}
            for c in clients:
                c_dict = c.to_dict()
                # If name is in sid_map, force status to online (Real-time check)
                if c.uid in self.sid_map.values():
                    c_dict['status'] = 'online'
                results[c.uid] = c_dict
            return results
        finally:
            session.close()

    def get_sid(self, name):
        # Reverse lookup from map
        for sid, cname in self.sid_map.items():
            if cname == name:
                return sid
        return None