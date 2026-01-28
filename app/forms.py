from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, BooleanField, SubmitField, SelectField, IntegerField, DateField
from wtforms.validators import DataRequired, ValidationError, EqualTo, Length, Regexp
from app.models import User
import re

class LoginForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired()])
    password = PasswordField('Password', validators=[DataRequired()])
    remember_me = BooleanField('Remember Me')
    submit = SubmitField('Sign In')

class RegistrationForm(FlaskForm):
    username = StringField('Username', validators=[
        DataRequired(),
        Length(min=3, max=20, message='Username must be between 3 and 20 characters long'),
        Regexp(r'^[a-zA-Z0-9_-]+$', message='Username can only contain letters, numbers, underscores, and hyphens')
    ])
    password = PasswordField('Password', validators=[DataRequired()])
    password2 = PasswordField(
        'Repeat Password', validators=[DataRequired(), EqualTo('password')])
    submit = SubmitField('Register')

    def validate_username(self, username):
        # Check for reserved usernames
        reserved_usernames = [
            'admin', 'administrator', 'root', 'system', 'guest', 'anonymous',
            'test', 'demo', 'example', 'user', 'player', 'team', 'match',
            'score', 'analytics', 'activity', 'login', 'logout', 'register',
            'profile', 'settings', 'help', 'support', 'contact', 'about'
        ]
        
        if username.data.lower() in reserved_usernames:
            raise ValidationError('This username is reserved and cannot be used.')
        
        # Check for case-insensitive uniqueness
        existing_user = User.query.filter(User.username.ilike(username.data)).first()
        if existing_user:
            raise ValidationError('This username is already taken. Please choose a different one.')
        
        # Additional format checks
        if username.data.startswith('-') or username.data.endswith('-'):
            raise ValidationError('Username cannot start or end with a hyphen.')
        
        if username.data.startswith('_') or username.data.endswith('_'):
            raise ValidationError('Username cannot start or end with an underscore.')
        
        # Check for consecutive special characters
        if re.search(r'[_-]{2,}', username.data):
            raise ValidationError('Username cannot contain consecutive hyphens or underscores.')

class ChangePasswordForm(FlaskForm):
    current_password = PasswordField('Current Password', validators=[DataRequired()])
    new_password = PasswordField('New Password', validators=[
        DataRequired(),
        Length(min=6, message='Password must be at least 6 characters long')
    ])
    confirm_password = PasswordField('Confirm New Password', validators=[
        DataRequired(), 
        EqualTo('new_password', message='Passwords must match')
    ])
    submit = SubmitField('Change Password')

class AdminPasswordResetForm(FlaskForm):
    new_password = PasswordField('New Password', validators=[
        DataRequired(),
        Length(min=6, message='Password must be at least 6 characters long')
    ])
    confirm_password = PasswordField('Confirm New Password', validators=[
        DataRequired(), 
        EqualTo('new_password', message='Passwords must match')
    ])
    submit = SubmitField('Reset Password')

class PlayerRegistrationForm(FlaskForm):
    name = StringField('Player Name', validators=[DataRequired(), Length(min=1, max=32)])
    motto = StringField('Motto', validators=[Length(max=256)])
    profile_picture = StringField('Profile Picture URL', validators=[Length(max=128)])
    submit = SubmitField('Register Player')

class TeamRegistrationForm(FlaskForm):
    name = StringField('Team Name', validators=[DataRequired(), Length(min=1, max=32)])
    player1 = SelectField('Player 1', coerce=int, validators=[DataRequired()])
    player2 = SelectField('Player 2', coerce=int, validators=[DataRequired()])
    submit = SubmitField('Register Team')

    def validate_player2(self, player2):
        if self.player1.data == player2.data:
            raise ValidationError('Players must be different.')

def validate_badminton_score(form, field):
    """Validate badminton scoring rules"""
    if field.data is None:
        return
    
    score = field.data
    if score < 0 or score > 30:  # Allow up to 30 for extended games
        raise ValidationError('Score must be between 0 and 30')
    
    # Check if this is a valid winning score
    if score == 21:
        return  # Valid winning score
    
    # Check if this is a valid extended game score (22-30)
    if 22 <= score <= 30:
        return  # Valid extended game score
    
    # For scores 0-20, they are always valid
    if 0 <= score <= 20:
        return
    
    raise ValidationError('Invalid badminton score')

def validate_match_result(form, field):
    """Validate that match result follows badminton rules"""
    if not hasattr(form, 'player1_score') or not hasattr(form, 'player2_score'):
        return
    
    score1 = form.player1_score.data
    score2 = form.player2_score.data
    
    if score1 is None or score2 is None:
        return
    
    # Check for valid winning conditions
    if score1 == 21 and score2 < 20:
        return  # Valid win
    if score2 == 21 and score1 < 20:
        return  # Valid win
    
    # Check for extended game (deuce)
    if score1 >= 22 and score2 >= 22:
        if abs(score1 - score2) == 2:
            return  # Valid extended game win
        elif score1 == 30 or score2 == 30:
            return  # Valid extended game win at 30
    
    # Check for invalid result
    if score1 == 21 and score2 == 21:
        raise ValidationError('Both players cannot score 21 points')
    elif score1 > 21 and score2 > 21:
        if abs(score1 - score2) != 2:
            raise ValidationError('In extended games, winner must lead by 2 points')
    
    # Check for impossible scores
    if score1 > 30 or score2 > 30:
        raise ValidationError('Scores cannot exceed 30 points')

class SinglesScoreForm(FlaskForm):
    player1 = SelectField('Player 1', coerce=int, validators=[DataRequired()])
    player2 = SelectField('Player 2', coerce=int, validators=[DataRequired()])
    player1_score = IntegerField('Player 1 Score', validators=[DataRequired(), validate_badminton_score])
    player2_score = IntegerField('Player 2 Score', validators=[DataRequired(), validate_badminton_score])
    submit = SubmitField('Log Score')

    def validate_player2(self, player2):
        if self.player1.data == player2.data:
            raise ValidationError('Players must be different.')
    
    def validate_player1_score(self, field):
        validate_match_result(self, field)

class DoublesScoreForm(FlaskForm):
    team1 = SelectField('Team 1', coerce=int, validators=[DataRequired()])
    team2 = SelectField('Team 2', coerce=int, validators=[DataRequired()])
    team1_score = IntegerField('Team 1 Score', validators=[DataRequired(), validate_badminton_score])
    team2_score = IntegerField('Team 2 Score', validators=[DataRequired(), validate_badminton_score])
    submit = SubmitField('Log Score')

    def validate_team2(self, team2):
        if self.team1.data == team2.data:
            raise ValidationError('Teams must be different.')
    
    def validate_team1_score(self, field):
        validate_match_result(self, field)

class DoublesPlayerForm(FlaskForm):
    # Team 1 players
    team1_player1 = SelectField('Team 1 - Player 1', coerce=int, validators=[DataRequired()])
    team1_player2 = SelectField('Team 1 - Player 2', coerce=int, validators=[DataRequired()])
    
    # Team 2 players
    team2_player1 = SelectField('Team 2 - Player 1', coerce=int, validators=[DataRequired()])
    team2_player2 = SelectField('Team 2 - Player 2', coerce=int, validators=[DataRequired()])
    
    # Scores
    team1_score = IntegerField('Team 1 Score', validators=[DataRequired(), validate_badminton_score])
    team2_score = IntegerField('Team 2 Score', validators=[DataRequired(), validate_badminton_score])
    
    submit = SubmitField('Log Score')

    def validate_team1_player2(self, field):
        if self.team1_player1.data == field.data:
            raise ValidationError('Team 1 players must be different.')
    
    def validate_team2_player2(self, field):
        if self.team2_player1.data == field.data:
            raise ValidationError('Team 2 players must be different.')
    
    def validate_team2_player1(self, field):
        # Check for overlapping players between teams
        team1_players = {self.team1_player1.data, self.team1_player2.data}
        team2_players = {field.data, self.team2_player2.data}
        
        if team1_players & team2_players:
            raise ValidationError('Players cannot be on both teams.')
    
    def validate_team1_score(self, field):
        validate_match_result(self, field)

class AttendanceLogForm(FlaskForm):
    date = DateField('Date', validators=[DataRequired()], format='%Y-%m-%d')
    submit = SubmitField('Log Attendance')

class AttendanceReportForm(FlaskForm):
    month = SelectField('Month', coerce=int, validators=[DataRequired()], 
                       choices=[(1, 'January'), (2, 'February'), (3, 'March'), (4, 'April'),
                               (5, 'May'), (6, 'June'), (7, 'July'), (8, 'August'),
                               (9, 'September'), (10, 'October'), (11, 'November'), (12, 'December')])
    year = SelectField('Year', coerce=int, validators=[DataRequired()], 
                      choices=[(2023, '2023'), (2024, '2024'), (2025, '2025'), (2026, '2026')])
    submit = SubmitField('Generate Report') 