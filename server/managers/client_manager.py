# server/managers/client_manager.py
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, scoped_session
from .models import Base, Client, ActivityLog
import datetime

class ClientManager:
    """
    Handles Database interactions using SQLAlchemy.
    """
    def __init__(self, db_path):
        # Setup Database Engine
        self.engine = create_engine(f'sqlite:///{db_path}', connect_args={'check_same_thread': False})
        Base.metadata.create_all(self.engine) 
        
        self.Session = scoped_session(sessionmaker(bind=self.engine))
        self.sid_map = {} 

    def _get_session(self):
        return self.Session()

    def register_client(self, sid, data, ip):
        name = data.get('name')
        if not name: return False

        self.sid_map[sid] = name
        session = self._get_session()
        
        try:
            client = session.query(Client).filter_by(uid=name).first()
            if not client:
                client = Client(uid=name, ip=ip, platform=data.get('platform', 'Unknown'))
                session.add(client)
                self.log_activity(name, "system", "New device registered", session=session)
            else:
                client.ip = ip
                client.status = "online"
                client.last_seen = datetime.datetime.now()
            
            session.commit()
            return True
        except Exception as e:
            session.rollback()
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
        session = self._get_session()
        try:
            clients = session.query(Client).all()
            results = {}
            for c in clients:
                c_dict = c.to_dict()
                if c.uid in self.sid_map.values():
                    c_dict['status'] = 'online'
                results[c.uid] = c_dict
            return results
        finally:
            session.close()

    def get_sid(self, name):
        for sid, cname in self.sid_map.items():
            if cname == name:
                return sid
        return None

    # --- THIS WAS MISSING ---
    def get_global_logs(self, limit=200):
        """Fetch the most recent logs from ALL clients."""
        session = self._get_session()
        try:
            # Join with Client table to get the device name
            logs = session.query(ActivityLog).join(Client)\
                .order_by(ActivityLog.timestamp.desc())\
                .limit(limit).all()
            
            results = []
            for log in logs:
                d = log.to_dict()
                d['client_name'] = log.client.uid 
                results.append(d)
            return results
        finally:
            session.close()
    
    def get_client_history(self, client_name):
        session = self._get_session()
        try:
            client = session.query(Client).filter_by(uid=client_name).first()
            if not client: return []
            return [log.to_dict() for log in client.logs]
        finally:
            session.close()
            

    def get_global_logs(self, limit=200, start_date=None, end_date=None):
        """Fetch logs with Date Range Filtering."""
        session = self._get_session()
        try:
            query = session.query(ActivityLog).join(Client)

            if start_date:
                s_dt = datetime.datetime.strptime(start_date, "%Y-%m-%d")
                query = query.filter(ActivityLog.timestamp >= s_dt)

            if end_date:
                e_dt = datetime.datetime.strptime(end_date, "%Y-%m-%d")
                e_dt = e_dt.replace(hour=23, minute=59, second=59)
                query = query.filter(ActivityLog.timestamp <= e_dt)

            logs = query.order_by(ActivityLog.timestamp.desc()).limit(limit).all()
            
            results = []
            for log in logs:
                d = log.to_dict()
                d['client_name'] = log.client.uid 
                d['client_platform'] = log.client.platform
                results.append(d)
            return results
        except ValueError:
            return []
        finally:
            session.close()