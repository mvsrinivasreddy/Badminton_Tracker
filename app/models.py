from app import db, login
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from datetime import datetime

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), index=True, unique=True, nullable=False)
    password_hash = db.Column(db.String(128))
    active = db.Column(db.Boolean, default=True)  # For soft deletion
    admin = db.Column(db.Boolean, default=False)  # For admin privileges

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def __repr__(self):
        return f'<User {self.username}>'

@login.user_loader
def load_user(id):
    return User.query.get(int(id))

class Team(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(32), index=True, unique=True)
    user1_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    user2_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    user1 = db.relationship('User', foreign_keys=[user1_id])
    user2 = db.relationship('User', foreign_keys=[user2_id])

    def __repr__(self):
        return f'<Team {self.name}>'

class Match(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    match_type = db.Column(db.String(10)) # 'singles' or 'doubles'
    timestamp = db.Column(db.DateTime, index=True, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'))

    # For singles
    singles_player1_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    singles_player2_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    player1_score = db.Column(db.Integer)
    player2_score = db.Column(db.Integer)

    # For doubles
    team1_id = db.Column(db.Integer, db.ForeignKey('team.id'))
    team2_id = db.Column(db.Integer, db.ForeignKey('team.id'))
    team1_score = db.Column(db.Integer)
    team2_score = db.Column(db.Integer)

    user = db.relationship('User', foreign_keys=[user_id])
    singles_player1 = db.relationship('User', foreign_keys=[singles_player1_id])
    singles_player2 = db.relationship('User', foreign_keys=[singles_player2_id])
    team1 = db.relationship('Team', foreign_keys=[team1_id])
    team2 = db.relationship('Team', foreign_keys=[team2_id])

    def __repr__(self):
        return f'<Match {self.id}>'

class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    present = db.Column(db.Boolean, default=True)
    logged_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', foreign_keys=[user_id])
    logger = db.relationship('User', foreign_keys=[logged_by])

    def __repr__(self):
        return f'<Attendance {self.user.username} on {self.date}>' 