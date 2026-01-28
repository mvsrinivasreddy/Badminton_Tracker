from flask import render_template, flash, redirect, url_for, request, jsonify, send_file
from app import app, db
from app.forms import LoginForm, RegistrationForm, SinglesScoreForm, DoublesScoreForm, ChangePasswordForm, AdminPasswordResetForm, AttendanceLogForm, AttendanceReportForm, DoublesPlayerForm
from flask_login import current_user, login_user, logout_user, login_required
from app.models import User, Team, Match, Attendance
from urllib.parse import urlparse
from sqlalchemy import func, and_, or_, case
import sqlalchemy
from sqlalchemy.exc import IntegrityError
from itertools import combinations
from datetime import datetime, timedelta, date
from functools import wraps
import re
import logging
import calendar
import os

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not current_user.is_authenticated or not current_user.admin:
            flash('Access denied. Admin privileges required.', 'error')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated_function

def get_safe_team_name(team):
    """Safely generate team name, handling null user references and inactive players"""
    try:
        user1 = User.query.get(team.user1_id)
        user2 = User.query.get(team.user2_id)
        
        # Handle inactive players
        user1_name = user1.username if user1 and user1.active else 'Inactive'
        user2_name = user2.username if user2 and user2.active else 'Inactive'
        
        return f"{user1_name}-{user2_name}"
    except Exception:
        return "Unknown-Unknown"

def get_safe_team_display_name(team):
    """Get team display name, preferring team.name if available, otherwise safe user names"""
    if team.name:
        return team.name
    return get_safe_team_name(team)

def is_team_active(team):
    """Check if both team members are active"""
    try:
        user1 = User.query.get(team.user1_id)
        user2 = User.query.get(team.user2_id)
        return (user1 and user1.active) and (user2 and user2.active)
    except Exception:
        return False

@app.route('/')
@app.route('/index')
@login_required
def index():
    # Home page: show all players' analytics with cards/graphs
    users = User.query.filter_by(active=True).filter(User.username != 'Dummy').order_by(User.username).all()
    player_analytics = []
    for user in users:
        total_singles_games = Match.query.filter(Match.match_type == 'singles', or_(Match.singles_player1_id == user.id, Match.singles_player2_id == user.id)).count()
        
        # Fix the doubles games count query to avoid cartesian product
        user_teams = Team.query.filter(or_(Team.user1_id == user.id, Team.user2_id == user.id)).all()
        team_ids = [t.id for t in user_teams]
        total_doubles_games = Match.query.filter(
            Match.match_type == 'doubles',
            or_(Match.team1_id.in_(team_ids), Match.team2_id.in_(team_ids))
        ).count()
        
        total_games = total_singles_games + total_doubles_games
        
        # Singles wins only
        singles_wins = Match.query.filter(Match.match_type == 'singles').filter(((Match.singles_player1_id == user.id) & (Match.player1_score > Match.player2_score)) | ((Match.singles_player2_id == user.id) & (Match.player2_score > Match.player1_score))).count()
        
        # Doubles wins only
        doubles_wins = 0
        teams = Team.query.filter(or_(Team.user1_id == user.id, Team.user2_id == user.id)).all()
        for team in teams:
            doubles_wins += Match.query.filter(Match.match_type == 'doubles').filter(((Match.team1_id == team.id) & (Match.team1_score > Match.team2_score)) | ((Match.team2_id == team.id) & (Match.team2_score > Match.team1_score))).count()
        
        total_wins = singles_wins + doubles_wins
        player_analytics.append({
            'name': user.username, 
            'total_games': total_games, 
            'total_wins': total_wins,
            'singles_games': total_singles_games,
            'doubles_games': total_doubles_games,
            'singles_wins': singles_wins,
            'doubles_wins': doubles_wins
        })
    
    # Top 3 singles players (based on singles wins only)
    top_singles_players = sorted(player_analytics, key=lambda x: x['singles_wins'], reverse=True)[:3]
    
    # Top 3 doubles teams
    teams = Team.query.all()
    team_wins = []
    for team in teams:
        # Only include teams where both players are active
        if is_team_active(team):
        wins = Match.query.filter(Match.match_type == 'doubles').filter(((Match.team1_id == team.id) & (Match.team1_score > Match.team2_score)) | ((Match.team2_id == team.id) & (Match.team2_score > Match.team1_score))).count()
            team_wins.append({
                'id': team.id, 
                'name': get_safe_team_display_name(team), 
                'user1': team.user1, 
                'user2': team.user2, 
                'wins': wins
            })
    top_teams = sorted(team_wins, key=lambda x: x['wins'], reverse=True)[:3]
    
    return render_template('index.html', title='Kanishk Shuttlers', player_analytics=player_analytics, users=users, top_players=top_singles_players, top_teams=top_teams)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        logging.info(f"User already authenticated: {current_user.username} (ID: {current_user.id})")
        return redirect(url_for('index'))
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter(User.username.ilike(form.username.data)).first()
        if user is None or not user.check_password(form.password.data):
            logging.warning(f"Failed login attempt for username: {form.username.data}")
            flash('Invalid username or password')
            return redirect(url_for('login'))
        if not user.active:
            logging.warning(f"Inactive user login attempt: {user.username} (ID: {user.id})")
            flash('Your account has been deactivated. Please contact an administrator.')
            return redirect(url_for('login'))
        login_user(user, remember=form.remember_me.data)
        logging.info(f"User logged in: {user.username} (ID: {user.id})")
        next_page = request.args.get('next')
        if not next_page or urlparse(next_page).netloc != '':
            next_page = url_for('index')
        return redirect(next_page)
    return render_template('login.html', title='Sign In', form=form)

@app.route('/logout')
def logout():
    if current_user.is_authenticated:
        logging.info(f"User logged out: {current_user.username} (ID: {current_user.id})")
    logout_user()
    return redirect(url_for('index'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        logging.info(f"Authenticated user tried to access register: {current_user.username} (ID: {current_user.id})")
        return redirect(url_for('index'))
    form = RegistrationForm()
    if form.validate_on_submit():
        try:
            user = User(username=form.username.data)
            user.set_password(form.password.data)
            # Make the first registered user an admin
            if User.query.count() == 0:
                user.admin = True
            db.session.add(user)
            db.session.commit()
            ensure_dummy_players()  # Ensure dummy player exists
            ensure_all_teams()
            logging.info(f"New user registered: {user.username} (ID: {user.id})")
            flash('Congratulations, you are now a registered user!')
            return redirect(url_for('login'))
        except IntegrityError:
            db.session.rollback()
            logging.warning(f"Registration failed: Username already exists: {form.username.data}")
            flash('Username already exists. Please choose a different username.')
        except Exception as e:
            db.session.rollback()
            logging.exception(f"Registration error for username: {form.username.data}")
            flash('An error occurred during registration. Please try again.')
    return render_template('register.html', title='Register', form=form)

@app.route('/score_log', methods=['GET', 'POST'])
@login_required
def score_log():
    return render_template('score_log_choice.html', title='Log Score')

@app.route('/score_log/singles', methods=['GET', 'POST'])
@login_required
def score_log_singles():
    form = SinglesScoreForm()
    # Exclude dummy from singles dropdowns
    users = User.query.filter_by(active=True).filter(User.username != 'Dummy').order_by(User.username).all()
    form.player1.choices = [(u.id, u.username) for u in users]
    form.player2.choices = [(u.id, u.username) for u in users]
    if form.validate_on_submit():
        if form.player1.data == form.player2.data:
            logging.warning(f"User {current_user.username} (ID: {current_user.id}) tried to log singles match with same player on both sides.")
            flash('Cannot log a match with the same player on both sides!', 'error')
            return render_template('score_log_singles.html', title='Log Singles Score', form=form)
        
        # Form validation already handles score validation
        match = Match(match_type='singles', user_id=current_user.id,
                      singles_player1_id=form.player1.data, singles_player2_id=form.player2.data,
                      player1_score=form.player1_score.data, player2_score=form.player2_score.data)
        db.session.add(match)
        db.session.commit()
        logging.info(f"Singles match logged by {current_user.username} (ID: {current_user.id}): Player {form.player1.data} vs Player {form.player2.data}, {form.player1_score.data}-{form.player2_score.data}")
        flash('Singles match score logged successfully!', 'success')
        return redirect(url_for('index'))
    return render_template('score_log_singles.html', title='Log Singles Score', form=form)

def ensure_dummy_players():
    """Create dummy players if they don't exist"""
    dummy_players = ['Dummy']
    for dummy_name in dummy_players:
        existing_dummy = User.query.filter_by(username=dummy_name).first()
        if not existing_dummy:
            dummy_user = User(username=dummy_name)
            dummy_user.set_password('dummy123')  # Set a dummy password
            dummy_user.active = True
            db.session.add(dummy_user)
            logging.info(f"Created dummy player: {dummy_name}")
    db.session.commit()

def ensure_all_teams():
    """Create all possible teams for active players if missing, with default names."""
    # Get active players excluding dummy players
    active_players = User.query.filter_by(active=True).filter(User.username != 'Dummy').order_by(User.username).all()
    logging.info(f"Ensuring teams for {len(active_players)} active players")
    
    player_pairs = list(combinations(active_players, 2))
    for user1, user2 in player_pairs:
        # Check both (user1, user2) and (user2, user1) for existing team
        existing_team = Team.query.filter(
            ((Team.user1_id == user1.id) & (Team.user2_id == user2.id)) |
            ((Team.user1_id == user2.id) & (Team.user2_id == user1.id))
        ).first()
        if not existing_team:
            default_name = f"{min(user1.username, user2.username)}-{max(user1.username, user2.username)}"
            new_team = Team(user1_id=user1.id, user2_id=user2.id, name=default_name)
            db.session.add(new_team)
            logging.info(f"Created team: {default_name} ({user1.username} & {user2.username})")
    db.session.commit()

@app.route('/score_log/doubles', methods=['GET', 'POST'])
@login_required
def score_log_doubles():
    form = DoublesPlayerForm()
    # Include dummy in doubles dropdowns
    active_players = User.query.filter_by(active=True).order_by(User.username).all()
    player_choices = [(u.id, u.username) for u in active_players]
    form.team1_player1.choices = player_choices
    form.team1_player2.choices = player_choices
    form.team2_player1.choices = player_choices
    form.team2_player2.choices = player_choices
    
    if form.validate_on_submit():
        # Get or create teams based on selected players
        team1_players = {form.team1_player1.data, form.team1_player2.data}
        team2_players = {form.team2_player1.data, form.team2_player2.data}
        
        # Check for overlapping players (should be caught by form validation, but double-check)
        if team1_players & team2_players:
            flash('Players cannot be on both teams!', 'error')
            return render_template('score_log_doubles.html', title='Log Doubles Score', form=form)
        
        # Find or create team 1
        team1 = Team.query.filter(
            ((Team.user1_id == form.team1_player1.data) & (Team.user2_id == form.team1_player2.data)) |
            ((Team.user1_id == form.team1_player2.data) & (Team.user2_id == form.team1_player1.data))
        ).first()
        
        if not team1:
            # Create new team with default name
            user1 = User.query.get(form.team1_player1.data)
            user2 = User.query.get(form.team1_player2.data)
            team1_name = f"{min(user1.username, user2.username)}-{max(user1.username, user2.username)}"
            team1 = Team(user1_id=form.team1_player1.data, user2_id=form.team1_player2.data, name=team1_name)
            db.session.add(team1)
            db.session.flush()  # Get the ID
        
        # Find or create team 2
        team2 = Team.query.filter(
            ((Team.user1_id == form.team2_player1.data) & (Team.user2_id == form.team2_player2.data)) |
            ((Team.user1_id == form.team2_player2.data) & (Team.user2_id == form.team2_player1.data))
        ).first()
        
        if not team2:
            # Create new team with default name
            user1 = User.query.get(form.team2_player1.data)
            user2 = User.query.get(form.team2_player2.data)
            team2_name = f"{min(user1.username, user2.username)}-{max(user1.username, user2.username)}"
            team2 = Team(user1_id=form.team2_player1.data, user2_id=form.team2_player2.data, name=team2_name)
            db.session.add(team2)
            db.session.flush()  # Get the ID
        
        # Create the match
        match = Match(
            match_type='doubles', 
            user_id=current_user.id,
            team1_id=team1.id, 
            team2_id=team2.id,
            team1_score=form.team1_score.data, 
            team2_score=form.team2_score.data
        )
        db.session.add(match)
        db.session.commit()
        
        # Get player names for logging
        team1_player1_name = User.query.get(form.team1_player1.data).username
        team1_player2_name = User.query.get(form.team1_player2.data).username
        team2_player1_name = User.query.get(form.team2_player1.data).username
        team2_player2_name = User.query.get(form.team2_player2.data).username
        
        logging.info(f"Doubles match logged by {current_user.username} (ID: {current_user.id}): "
                    f"{team1_player1_name}-{team1_player2_name} vs {team2_player1_name}-{team2_player2_name}, "
                    f"{form.team1_score.data}-{form.team2_score.data}")
        
        flash('Doubles match score logged successfully!', 'success')
        return redirect(url_for('index'))
    
    return render_template('score_log_doubles.html', title='Log Doubles Score', form=form)

@app.route('/teams', methods=['GET', 'POST'])
@login_required
def teams():
    users = User.query.filter_by(active=True).filter(User.username != 'Dummy').order_by(User.username).all()
    all_combos = list(combinations(users, 2))
    teams = Team.query.all()
    team_dict = {(t.user1_id, t.user2_id): t for t in teams}
    
    # Ensure teams exist for current user
    ensure_all_teams()
    
    # Refresh teams after ensuring they exist
    teams = Team.query.all()
    team_dict = {(t.user1_id, t.user2_id): t for t in teams}
    
    # Get current user's teams with statistics
    user_teams = []
    for team in teams:
        # Only include teams where both players are active
        if is_team_active(team) and current_user.id in [team.user1_id, team.user2_id]:
            # Calculate wins and losses for this team
            total_matches = Match.query.filter(
                Match.match_type == 'doubles',
                or_(Match.team1_id == team.id, Match.team2_id == team.id)
            ).count()
            
            wins = Match.query.filter(
                Match.match_type == 'doubles',
                or_(
                    and_(Match.team1_id == team.id, Match.team1_score > Match.team2_score),
                    and_(Match.team2_id == team.id, Match.team2_score > Match.team1_score)
                )
            ).count()
            
            losses = total_matches - wins
            
            # Debug logging
            logging.info(f"Team {get_safe_team_display_name(team)} (ID: {team.id}): {total_matches} matches, {wins} wins, {losses} losses")
            
            user_teams.append({
                'team': team,
                'total_matches': total_matches,
                'wins': wins,
                'losses': losses,
                'win_rate': round((wins / total_matches * 100) if total_matches > 0 else 0, 1)
            })
    
    # Sort user teams by win rate (descending)
    user_teams.sort(key=lambda x: x['win_rate'], reverse=True)
    
    if request.method == 'POST':
        action = request.form.get('action')
        
        if action == 'create_team':
            # Create a new team
            user1_id = request.form.get('user1_id', type=int)
            user2_id = request.form.get('user2_id', type=int)
            team_name = request.form.get('team_name', '').strip()
            
            if not user1_id or not user2_id:
                flash('Invalid player selection.', 'error')
                return redirect(url_for('teams'))
            
            # Check if team already exists
            existing_team = Team.query.filter(
                ((Team.user1_id == user1_id) & (Team.user2_id == user2_id)) |
                ((Team.user1_id == user2_id) & (Team.user2_id == user1_id))
            ).first()
            
            if existing_team:
                flash('Team already exists!', 'error')
                return redirect(url_for('teams'))
            
            # Create new team
            new_team = Team(
                user1_id=user1_id,
                user2_id=user2_id,
                name=team_name if team_name else get_safe_team_name(Team(user1_id=user1_id, user2_id=user2_id))
            )
            db.session.add(new_team)
            db.session.commit()
            flash('Team created successfully!', 'success')
            
        elif action == 'update_team':
            # Update existing team name
            team_id = request.form.get('team_id', type=int)
            new_name = request.form.get('team_name', '').strip()
            
            if not team_id:
                flash('Invalid team selection.', 'error')
                return redirect(url_for('teams'))
            
            team = Team.query.get(team_id)
            if not team:
                flash('Team not found.', 'error')
                return redirect(url_for('teams'))
            
            # Check if current user is authorized to edit this team
            if current_user.id not in [team.user1_id, team.user2_id]:
                flash('You are not allowed to meddle with other team names.', 'error')
                return redirect(url_for('teams'))
            
            team.name = new_name if new_name else get_safe_team_name(team)
            db.session.commit()
            flash('Team name updated!', 'success')
        
        return redirect(url_for('teams'))
    
    return render_template('teams.html', title='Doubles Teams', all_combos=all_combos, team_dict=team_dict, current_user=current_user, user_teams=user_teams)

@app.route('/activity')
@login_required
def activity():
    user_filter = request.args.get('user_filter', type=int)
    date_filter = request.args.get('date_filter')
    start_date_filter = request.args.get('start_date_filter')
    end_date_filter = request.args.get('end_date_filter')
    page = request.args.get('page', 1, type=int)
    per_page = 20

    # Get matches with filters
    matches = Match.query.order_by(Match.timestamp.desc())

    if user_filter:
        # Filter by players involved in the match, not just who logged it
        # Get all teams where the user is a member
        user_teams = Team.query.filter(
            or_(Team.user1_id == user_filter, Team.user2_id == user_filter)
        ).all()
        team_ids = [team.id for team in user_teams]
        
        matches = matches.filter(
            or_(
                # Singles matches where the user participated
                and_(Match.match_type == 'singles', 
                     or_(Match.singles_player1_id == user_filter, 
                         Match.singles_player2_id == user_filter)),
                # Doubles matches where the user's teams participated
                and_(Match.match_type == 'doubles',
                     or_(Match.team1_id.in_(team_ids), Match.team2_id.in_(team_ids)))
            )
        )
    if date_filter:
        matches = matches.filter(db.func.date(Match.timestamp) == date_filter)
    if start_date_filter and end_date_filter:
        # Convert end date to include the full day (23:59:59)
        end_date = datetime.strptime(end_date_filter, '%Y-%m-%d') + timedelta(days=1) - timedelta(seconds=1)
        matches = matches.filter(
            Match.timestamp >= start_date_filter,
            Match.timestamp <= end_date
        )
    
    # Get total count for pagination
    total_matches = matches.count()
    
    # Apply pagination
    matches = matches.offset((page - 1) * per_page).limit(per_page)
    
    # Get attendance data with same filters
    if user_filter:
        # For user filtering, we need to find attendance records where the user was present
        # First get the dates where the user was present
        user_attendance_dates = db.session.query(
            Attendance.date
        ).filter(
            Attendance.user_id == user_filter,
            Attendance.present == True
        ).distinct()
        
        if date_filter:
            user_attendance_dates = user_attendance_dates.filter(Attendance.date == date_filter)
        if start_date_filter and end_date_filter:
            user_attendance_dates = user_attendance_dates.filter(
                Attendance.date >= start_date_filter,
                Attendance.date <= end_date_filter
            )
        
        # Then get the full attendance records for those dates
        attendance_records = []
        for date_record in user_attendance_dates.order_by(Attendance.date.desc()).all():
            # Get the full attendance record for this date (grouped by date only)
            full_record = db.session.query(
                Attendance.date,
                func.max(Attendance.timestamp).label('timestamp'),
                func.max(Attendance.logged_by).label('logged_by'),
                func.count(Attendance.id).label('total_players'),
                func.sum(sqlalchemy.case((Attendance.present == True, 1), else_=0)).label('present_players')
            ).filter(
                Attendance.date == date_record.date
            ).group_by(Attendance.date).first()
            
            if full_record:
                attendance_records.append(full_record)
    else:
        # No user filter - get all attendance records grouped by date only
        attendance_query = db.session.query(
            Attendance.date,
            func.max(Attendance.timestamp).label('timestamp'),
            func.max(Attendance.logged_by).label('logged_by'),
            func.count(Attendance.id).label('total_players'),
            func.sum(sqlalchemy.case((Attendance.present == True, 1), else_=0)).label('present_players')
        ).group_by(Attendance.date)
        
        if date_filter:
            attendance_query = attendance_query.filter(Attendance.date == date_filter)
        if start_date_filter and end_date_filter:
            attendance_query = attendance_query.filter(
                Attendance.date >= start_date_filter,
                Attendance.date <= end_date_filter
            )
        
        # Get attendance records ordered by date (most recent first)
        attendance_records = attendance_query.order_by(Attendance.date.desc()).all()
    
    users = User.query.filter_by(active=True).filter(User.username != 'Dummy').order_by(User.username).all()
    
    # Calculate pagination info
    total_pages = (total_matches + per_page - 1) // per_page
    has_prev = page > 1
    has_next = page < total_pages
    
    return render_template('activity.html', 
                         title='Activity', 
                         matches=matches.all(), 
                         attendance_records=attendance_records,
                         users=users,
                         page=page,
                         total_pages=total_pages,
                         has_prev=has_prev,
                         has_next=has_next,
                         total_matches=total_matches,
                         user_filter=user_filter,
                         date_filter=date_filter,
                         start_date_filter=start_date_filter,
                         end_date_filter=end_date_filter)

@app.route('/analytics')
@login_required
def analytics():
    # Get filter parameters
    player_id = request.args.get('player_id', type=int)
    team_id = request.args.get('team_id', type=int)
    time_filter = request.args.get('time_filter')
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    last_n_days = request.args.get('last_n_days', type=int)
    
    # Temporary debugging
    print(f"DEBUG: Received - time_filter='{time_filter}', start_date='{start_date}', end_date='{end_date}', last_n_days='{last_n_days}'")
    print(f"DEBUG: time_filter is truthy: {bool(time_filter)}")
    print(f"DEBUG: start_date is truthy: {bool(start_date)}")
    print(f"DEBUG: end_date is truthy: {bool(end_date)}")
    print(f"DEBUG: last_n_days is truthy: {bool(last_n_days)}")
    
    # Calculate date range based on filters
    date_filter = None
    is_default_today = False  # Flag to indicate if we're using default today filter
    
    if time_filter:
        today = date.today()
        if time_filter == 'today':
            date_filter = (today, today)
            print(f"DEBUG: Set date_filter for today: {date_filter}")
        elif time_filter == 'yesterday':
            yesterday = today - timedelta(days=1)
            date_filter = (yesterday, yesterday)
        elif time_filter == 'this_week':
            # Start of week (Monday)
            start_of_week = today - timedelta(days=today.weekday())
            date_filter = (start_of_week, today)
        elif time_filter == 'last_week':
            # Last week (Monday to Sunday)
            start_of_week = today - timedelta(days=today.weekday())
            start_of_last_week = start_of_week - timedelta(days=7)
            end_of_last_week = start_of_week - timedelta(days=1)
            date_filter = (start_of_last_week, end_of_last_week)
        elif time_filter == 'this_month':
            # Start of current month
            start_of_month = today.replace(day=1)
            date_filter = (start_of_month, today)
        elif time_filter == 'last_month':
            # Last month
            if today.month == 1:
                last_month = today.replace(year=today.year-1, month=12, day=1)
            else:
                last_month = today.replace(month=today.month-1, day=1)
            end_of_last_month = today.replace(day=1) - timedelta(days=1)
            date_filter = (last_month, end_of_last_month)
        elif time_filter == 'all_time':
            date_filter = None
    elif start_date and end_date:
        try:
            start_dt = datetime.strptime(start_date, '%Y-%m-%d').date()
            end_dt = datetime.strptime(end_date, '%Y-%m-%d').date()
            date_filter = (start_dt, end_dt)
            print(f"DEBUG: Set date_filter from custom dates: {date_filter}")
        except ValueError:
            date_filter = None
    elif last_n_days:
        end_dt = date.today()
        start_dt = end_dt - timedelta(days=last_n_days-1)
        date_filter = (start_dt, end_dt)
        print(f"DEBUG: Set date_filter from last_n_days: {date_filter}")
    else:
        # Default to today if no filters are provided
        today = date.today()
        date_filter = (today, today)
        is_default_today = True  # Set flag to indicate default today filter
        print(f"DEBUG: Set default date_filter to today: {date_filter}")
    
    print(f"DEBUG: Final date_filter: {date_filter}")
    print(f"DEBUG: Template values - time_filter: '{time_filter}', start_date: '{start_date}', end_date: '{end_date}', last_n_days: '{last_n_days}', is_default_today: {is_default_today}")
    
    # Helper function to filter matches by date range
    def filter_matches_by_date(query):
        if date_filter:
            start_dt, end_dt = date_filter
            # Convert to datetime for comparison
            start_datetime = datetime.combine(start_dt, datetime.min.time())
            end_datetime = datetime.combine(end_dt, datetime.max.time())
            return query.filter(Match.timestamp >= start_datetime, Match.timestamp <= end_datetime)
        return query
    
    players = User.query.filter_by(active=True).filter(User.username != 'Dummy').order_by(User.username).all()
    teams = Team.query.all()
    selected_player = User.query.get(player_id) if player_id else None
    selected_team = Team.query.get(team_id) if team_id else None

    def get_player_teams(user):
        return Team.query.filter(or_(Team.user1_id == user.id, Team.user2_id == user.id)).all()

    def get_win_trend(player, date_range=None):
        player_teams_ids = [team.id for team in get_player_teams(player)]
        query = Match.query.filter(
            or_(
                Match.singles_player1_id == player.id,
                Match.singles_player2_id == player.id,
                Match.team1_id.in_(player_teams_ids),
                Match.team2_id.in_(player_teams_ids)
            )
        )
        
        if date_range:
            start_dt, end_dt = date_range
            # Convert to datetime for comparison
            start_datetime = datetime.combine(start_dt, datetime.min.time())
            end_datetime = datetime.combine(end_dt, datetime.max.time())
            query = query.filter(Match.timestamp >= start_datetime, Match.timestamp <= end_datetime)
            
        all_matches = query.order_by(Match.timestamp.desc()).limit(2).all()

        if len(all_matches) < 2:
            return 'Stagnant'

        def did_player_win(match, p):
            p_teams_ids = [team.id for team in get_player_teams(p)]
            if match.match_type == 'singles':
                return (match.singles_player1_id == p.id and match.player1_score > match.player2_score) or \
                       (match.singles_player2_id == p.id and match.player2_score > match.player1_score)
            else:
                if not p_teams_ids: return False
                return (match.team1_id in p_teams_ids and match.team1_score > match.team2_score) or \
                       (match.team2_id in p_teams_ids and match.team2_score > match.team1_score)

        last_match_won = did_player_win(all_matches[0], player)
        second_last_match_won = did_player_win(all_matches[1], player)

        if last_match_won and second_last_match_won:
            return 'Uprising'
        elif not last_match_won and not second_last_match_won:
            return 'Declining'
        else:
            return 'Stagnant'

    def get_team_win_trend(team, date_range=None):
        query = Match.query.filter(
            Match.match_type == 'doubles',
            or_(Match.team1_id == team.id, Match.team2_id == team.id)
        )
        
        if date_range:
            start_dt, end_dt = date_range
            # Convert to datetime for comparison
            start_datetime = datetime.combine(start_dt, datetime.min.time())
            end_datetime = datetime.combine(end_dt, datetime.max.time())
            query = query.filter(Match.timestamp >= start_datetime, Match.timestamp <= end_datetime)
            
        all_matches = query.order_by(Match.timestamp.desc()).limit(2).all()

        if len(all_matches) < 2:
            return 'Stagnant'

        def did_team_win(match, t):
            if match.team1_id == t.id:
                return match.team1_score > match.team2_score
            elif match.team2_id == t.id:
                return match.team2_score > match.team1_score
            return False

        last_match_won = did_team_win(all_matches[0], team)
        second_last_match_won = did_team_win(all_matches[1], team)

        if last_match_won and second_last_match_won:
            return 'Uprising'
        elif not last_match_won and not second_last_match_won:
            return 'Declining'
        else:
            return 'Stagnant'

    # Player Analytics
    if selected_player:
        player_teams_ids = [team.id for team in get_player_teams(selected_player)]
        
        # Singles games
        singles_query = Match.query.filter(
            Match.match_type == 'singles', 
            or_(Match.singles_player1_id == selected_player.id, Match.singles_player2_id == selected_player.id)
        )
        total_singles_games = filter_matches_by_date(singles_query).count()
        
        # Doubles games
        doubles_query = Match.query.filter(
            Match.match_type == 'doubles',
            or_(Match.team1_id.in_(player_teams_ids), Match.team2_id.in_(player_teams_ids))
        )
        total_doubles_games = filter_matches_by_date(doubles_query).count()
        total_games = total_singles_games + total_doubles_games

        # Singles wins
        singles_wins_query = Match.query.filter(Match.match_type == 'singles').filter(
            ((Match.singles_player1_id == selected_player.id) & (Match.player1_score > Match.player2_score)) | 
            ((Match.singles_player2_id == selected_player.id) & (Match.player2_score > Match.player1_score))
        )
        singles_wins = filter_matches_by_date(singles_wins_query).count()
        
        # Doubles wins
        doubles_wins_query = Match.query.filter(Match.match_type == 'doubles').filter(
            ((Match.team1_id.in_(player_teams_ids)) & (Match.team1_score > Match.team2_score)) | 
            ((Match.team2_id.in_(player_teams_ids)) & (Match.team2_score > Match.team1_score))
        ) if player_teams_ids else Match.query.filter(Match.id == 0)
        doubles_wins = filter_matches_by_date(doubles_wins_query).count()
        total_wins = singles_wins + doubles_wins

        player_stats = { 
            'name': selected_player.username, 
            'total_games': total_games, 
            'total_wins': total_wins, 
            'win_trend': get_win_trend(selected_player, date_filter),
            'singles_games': total_singles_games,
            'doubles_games': total_doubles_games,
            'singles_wins': singles_wins,
            'doubles_wins': doubles_wins
        }

        # Nemesis player (with date filter)
        nemesis_query = db.session.query(User, func.count(Match.id).label('losses')).join(
            Match, (User.id == Match.singles_player1_id) | (User.id == Match.singles_player2_id)
        ).filter(
            User.id != selected_player.id,
            Match.match_type == 'singles'
        ).filter(
            ((Match.singles_player1_id == selected_player.id) & (Match.player1_score < Match.player2_score)) | 
            ((Match.singles_player2_id == selected_player.id) & (Match.player2_score < Match.player1_score))
        )
        nemesis_player = filter_matches_by_date(nemesis_query).group_by(User).order_by(func.count(Match.id).desc()).first()
        
        # Nemesis team (with date filter)
        nemesis_team_query = db.session.query(Team, func.count(Match.id).label('losses')).join(
            Match, (Team.id == Match.team1_id) | (Team.id == Match.team2_id)
        ).filter(
            Match.match_type == 'doubles',
            ~or_(Team.user1_id == selected_player.id, Team.user2_id == selected_player.id)
        ).filter(
            or_(
                and_(Match.team1_id.in_(player_teams_ids), Match.team1_score < Match.team2_score),
                and_(Match.team2_id.in_(player_teams_ids), Match.team2_score < Match.team1_score)
            )
        )
        nemesis_team = filter_matches_by_date(nemesis_team_query).group_by(Team).order_by(func.count(Match.id).desc()).first()

        return render_template('analytics.html', 
                             title='Analytics', 
                             players=players, 
                             teams=teams, 
                             selected_player=selected_player, 
                             selected_team=selected_team, 
                             player_stats=player_stats, 
                             nemesis_player=nemesis_player, 
                             nemesis_team=nemesis_team,
                             time_filter=time_filter,
                             start_date=start_date,
                             end_date=end_date,
                             last_n_days=last_n_days,
                             is_default_today=is_default_today,
                             today_date=date.today().strftime('%Y-%m-%d'))

    # Team Analytics
    elif selected_team:
        # Total matches
        total_matches_query = Match.query.filter(
            Match.match_type == 'doubles',
            or_(Match.team1_id == selected_team.id, Match.team2_id == selected_team.id)
        )
        total_matches = filter_matches_by_date(total_matches_query).count()
        
        # Wins
        wins_query = Match.query.filter(
            Match.match_type == 'doubles',
            or_(
                and_(Match.team1_id == selected_team.id, Match.team1_score > Match.team2_score),
                and_(Match.team2_id == selected_team.id, Match.team2_score > Match.team1_score)
            )
        )
        wins = filter_matches_by_date(wins_query).count()
        
        losses = total_matches - wins
        win_rate = round((wins / total_matches * 100) if total_matches > 0 else 0, 1)
        
        team_stats = {
            'name': selected_team.name if selected_team.name else f"{selected_team.user1.username}-{selected_team.user2.username}",
            'total_matches': total_matches,
            'wins': wins,
            'losses': losses,
            'win_rate': win_rate,
            'win_trend': get_team_win_trend(selected_team, date_filter)
        }
        
        # Find nemesis team (with date filter)
        nemesis_team_query = db.session.query(Team, func.count(Match.id).label('losses')).join(
            Match, 
            or_(
                and_(Match.team1_id == selected_team.id, Match.team2_id == Team.id, Match.team1_score < Match.team2_score),
                and_(Match.team2_id == selected_team.id, Match.team1_id == Team.id, Match.team2_score < Match.team1_score)
            )
        ).filter(
            Match.match_type == 'doubles',
            Team.id != selected_team.id
        )
        nemesis_team = filter_matches_by_date(nemesis_team_query).group_by(Team).order_by(func.count(Match.id).desc()).first()
        
        return render_template('analytics.html', 
                             title='Analytics', 
                             players=players, 
                             teams=teams, 
                             selected_player=selected_player, 
                             selected_team=selected_team, 
                             team_stats=team_stats, 
                             nemesis_team=nemesis_team,
                             time_filter=time_filter,
                             start_date=start_date,
                             end_date=end_date,
                             last_n_days=last_n_days,
                             is_default_today=is_default_today,
                             today_date=date.today().strftime('%Y-%m-%d'))

    # Overview Analytics
    else:
        player_analytics = []
        for player in players:
            player_teams_ids = [team.id for team in get_player_teams(player)]
            
            # Singles games
            singles_query = Match.query.filter(
                Match.match_type == 'singles', 
                or_(Match.singles_player1_id == player.id, Match.singles_player2_id == player.id)
            )
            total_singles_games = filter_matches_by_date(singles_query).count()
            
            # Doubles games
            doubles_query = Match.query.filter(
                Match.match_type == 'doubles',
                or_(Match.team1_id.in_(player_teams_ids), Match.team2_id.in_(player_teams_ids))
            )
            total_doubles_games = filter_matches_by_date(doubles_query).count()
            total_games = total_singles_games + total_doubles_games
            
            # Singles wins
            singles_wins_query = Match.query.filter(Match.match_type == 'singles').filter(
                ((Match.singles_player1_id == player.id) & (Match.player1_score > Match.player2_score)) | 
                ((Match.singles_player2_id == player.id) & (Match.player2_score > Match.player1_score))
            )
            player_singles_wins = filter_matches_by_date(singles_wins_query).count()
            
            # Doubles wins
            doubles_wins_query = Match.query.filter(Match.match_type == 'doubles').filter(
                ((Match.team1_id.in_(player_teams_ids)) & (Match.team1_score > Match.team2_score)) | 
                ((Match.team2_id.in_(player_teams_ids)) & (Match.team2_score > Match.team1_score))
            ) if player_teams_ids else Match.query.filter(Match.id == 0)
            player_doubles_wins = filter_matches_by_date(doubles_wins_query).count()
            total_wins = player_singles_wins + player_doubles_wins
            
            player_analytics.append({ 
                'name': player.username, 
                'total_games': total_games, 
                'total_wins': total_wins, 
                'win_trend': get_win_trend(player, date_filter),
                'singles_games': total_singles_games,
                'doubles_games': total_doubles_games,
                'singles_wins': player_singles_wins,
                'doubles_wins': player_doubles_wins
            })
        
        # Team Analytics
        team_analytics = []
        for team in teams:
            # Only include teams where both players are active
            if is_team_active(team):
            # Total matches
            total_matches_query = Match.query.filter(
                Match.match_type == 'doubles',
                or_(Match.team1_id == team.id, Match.team2_id == team.id)
            )
            total_matches = filter_matches_by_date(total_matches_query).count()
            
            # Wins
            wins_query = Match.query.filter(
                Match.match_type == 'doubles',
                or_(
                    and_(Match.team1_id == team.id, Match.team1_score > Match.team2_score),
                    and_(Match.team2_id == team.id, Match.team2_score > Match.team1_score)
                )
            )
            wins = filter_matches_by_date(wins_query).count()
            
            losses = total_matches - wins
            win_rate = round((wins / total_matches * 100) if total_matches > 0 else 0, 1)
            
            team_analytics.append({
                'id': team.id,
                    'name': get_safe_team_display_name(team),
                'user1': team.user1,
                'user2': team.user2,
                'total_matches': total_matches,
                'wins': wins,
                'losses': losses,
                'win_rate': win_rate,
                'win_trend': get_team_win_trend(team, date_filter)
            })
        
        # Top 3 singles players
        top_players = sorted(player_analytics, key=lambda x: x['singles_wins'], reverse=True)[:3]
        # Top 3 doubles teams
        top_teams = sorted(team_analytics, key=lambda x: x['wins'], reverse=True)[:3]
        
        return render_template('analytics.html', 
                             title='Analytics', 
                             player_analytics=player_analytics, 
                             team_analytics=team_analytics, 
                             players=players, 
                             teams=teams, 
                             selected_player=selected_player, 
                             selected_team=selected_team, 
                             top_players=top_players, 
                             top_teams=top_teams,
                             time_filter=time_filter,
                             start_date=start_date,
                             end_date=end_date,
                             last_n_days=last_n_days,
                             is_default_today=is_default_today,
                             today_date=date.today().strftime('%Y-%m-%d'))

@app.route('/player_management')
@login_required
@admin_required
def player_management():
    try:
        # Get all active players
        active_players = User.query.filter_by(active=True).order_by(User.username).all()
        inactive_players = User.query.filter_by(active=False).order_by(User.username).all()
        
        # Get all matches for counting
        matches = Match.query.all()
        
        return render_template('player_management.html', title='Player Management', 
                             active_players=active_players, inactive_players=inactive_players,
                             matches=matches)
    except Exception as e:
        flash('An error occurred while loading player management.', 'error')
        return redirect(url_for('index'))

@app.route('/deregister_player/<int:player_id>', methods=['POST'])
@login_required
@admin_required
def deregister_player(player_id):
    player = User.query.get_or_404(player_id)
    
    # Prevent self-deregistration
    if player.id == current_user.id:
        flash('You cannot deregister yourself!', 'error')
        return redirect(url_for('player_management'))
    
    # Check if player has any active teams
    active_teams = Team.query.filter(
        or_(Team.user1_id == player.id, Team.user2_id == player.id)
    ).all()
    
    # Soft delete the player (removed 30-day restriction)
    player.active = False
    db.session.commit()
    
    flash(f'Player {player.username} has been deregistered successfully.', 'success')
    return redirect(url_for('player_management'))

@app.route('/reactivate_player/<int:player_id>', methods=['POST'])
@login_required
@admin_required
def reactivate_player(player_id):
    player = User.query.get_or_404(player_id)
    
    if player.active:
        flash('Player is already active!', 'error')
        return redirect(url_for('player_management'))
    
    # Reactivate the player
    player.active = True
    db.session.commit()
    
    flash(f'Player {player.username} has been reactivated successfully.', 'success')
    return redirect(url_for('player_management'))

@app.route('/promote_to_admin/<int:user_id>', methods=['POST'])
@login_required
def promote_to_admin(user_id):
    try:
        # Only allow if this is the first user or if current user is admin
        if current_user.id == 1 or current_user.admin:
            user = User.query.get_or_404(user_id)
            
            # Prevent promoting already admin users
            if user.admin:
                flash(f'{user.username} is already an admin.', 'info')
                return redirect(url_for('player_management'))
                
            user.admin = True
            db.session.commit()
            flash(f'{user.username} has been promoted to admin.', 'success')
        else:
            flash('Access denied. Only admins can promote users.', 'error')
    except Exception as e:
        db.session.rollback()
        flash('An error occurred while promoting user.', 'error')
    
    return redirect(url_for('player_management'))

@app.route('/check_username/<username>')
def check_username(username):
    """API endpoint to check if username is available"""
    if len(username) < 3:
        return jsonify({'available': False, 'message': 'Username must be at least 3 characters long'})
    
    if len(username) > 20:
        return jsonify({'available': False, 'message': 'Username must be no more than 20 characters long'})
    
    # Check format
    if not re.match(r'^[a-zA-Z0-9_-]+$', username):
        return jsonify({'available': False, 'message': 'Username can only contain letters, numbers, underscores, and hyphens'})
    
    # Check reserved usernames
    reserved_usernames = [
        'admin', 'administrator', 'root', 'system', 'guest', 'anonymous',
        'test', 'demo', 'example', 'user', 'player', 'team', 'match',
        'score', 'analytics', 'activity', 'login', 'logout', 'register',
        'profile', 'settings', 'help', 'support', 'contact', 'about'
    ]
    
    if username.lower() in reserved_usernames:
        return jsonify({'available': False, 'message': 'This username is reserved and cannot be used'})
    
    # Check for existing user (case-insensitive)
    existing_user = User.query.filter(User.username.ilike(username)).first()
    if existing_user:
        return jsonify({'available': False, 'message': 'This username is already taken'})
    
    return jsonify({'available': True, 'message': 'Username is available'})

@app.route('/change_password', methods=['GET', 'POST'])
@login_required
def change_password():
    form = ChangePasswordForm()
    if form.validate_on_submit():
        # Verify current password
        if not current_user.check_password(form.current_password.data):
            flash('Current password is incorrect.', 'error')
            return render_template('change_password.html', title='Change Password', form=form)
        
        # Set new password
        current_user.set_password(form.new_password.data)
        db.session.commit()
        flash('Your password has been changed successfully!', 'success')
        return redirect(url_for('index'))
    
    return render_template('change_password.html', title='Change Password', form=form)

@app.route('/delete_match/<int:match_id>', methods=['POST'])
@login_required
def delete_match(match_id):
    match = Match.query.get_or_404(match_id)
    
    # Only allow deletion if user is admin or the match was logged by the current user
    if not current_user.admin and match.user_id != current_user.id:
        flash('You can only delete matches that you logged or if you are an admin.', 'error')
        return redirect(url_for('activity'))
    
    # Check if match is recent (within last 24 hours) for non-admin users
    if not current_user.admin:
        twenty_four_hours_ago = datetime.utcnow() - timedelta(hours=24)
        if match.timestamp < twenty_four_hours_ago:
            flash('You can only delete matches from the last 24 hours. Contact an admin for older matches.', 'error')
            return redirect(url_for('activity'))
    
    try:
        # Store match details for flash message
        match_type = match.match_type
        if match_type == 'singles':
            match_info = f"{match.singles_player1.username} vs {match.singles_player2.username} ({match.player1_score}-{match.player2_score})"
        else:
            team1_name = get_safe_team_display_name(match.team1)
            team2_name = get_safe_team_display_name(match.team2)
            match_info = f"{team1_name} vs {team2_name} ({match.team1_score}-{match.team2_score})"
        
        # Delete the match
        db.session.delete(match)
        db.session.commit()
        
        flash(f'Match deleted successfully: {match_info}', 'success')
    except Exception as e:
        db.session.rollback()
        flash('An error occurred while deleting the match.', 'error')
    
    return redirect(url_for('activity'))

@app.route('/admin_reset_password/<int:user_id>', methods=['GET', 'POST'])
@login_required
@admin_required
def admin_reset_password(user_id):
    user = User.query.get_or_404(user_id)
    form = AdminPasswordResetForm()
    
    if form.validate_on_submit():
        # Set new password
        user.set_password(form.new_password.data)
        db.session.commit()
        flash(f'Password for {user.username} has been reset successfully!', 'success')
        return redirect(url_for('player_management'))
    
    return render_template('admin_reset_password.html', title='Reset Password', form=form, user=user)

@app.route('/attendance', methods=['GET', 'POST'])
@login_required
def attendance():
    """Log attendance for all players on a specific date"""
    form = AttendanceLogForm()
    
    # Set default date to today
    if not form.date.data:
        form.date.data = datetime.now().date()
    
    if form.validate_on_submit():
        selected_date = form.date.data
        
        # Check if attendance already exists for this date
        existing_attendance = Attendance.query.filter_by(date=selected_date).first()
        if existing_attendance:
            flash(f'Attendance for {selected_date.strftime("%Y-%m-%d")} has already been logged.', 'warning')
            return redirect(url_for('attendance'))
        
        # Get all active players
        active_players = User.query.filter_by(active=True).filter(User.username != 'Dummy').order_by(User.username).all()
        
        # Process attendance data from form
        attendance_records = []
        for player in active_players:
            present = request.form.get(f'present_{player.id}') == 'on'
            attendance = Attendance(
                date=selected_date,
                user_id=player.id,
                present=present,
                logged_by=current_user.id
            )
            attendance_records.append(attendance)
        
        # Save all attendance records
        db.session.add_all(attendance_records)
        db.session.commit()
        
        present_count = sum(1 for a in attendance_records if a.present)
        total_count = len(attendance_records)
        flash(f'Attendance logged successfully for {selected_date.strftime("%Y-%m-%d")}. {present_count}/{total_count} players present.', 'success')
        return redirect(url_for('attendance_report'))
    
    # Get all active players for the form
    active_players = User.query.filter_by(active=True).filter(User.username != 'Dummy').order_by(User.username).all()
    
    return render_template('attendance.html', title='Log Attendance', form=form, players=active_players)

@app.route('/attendance/report', methods=['GET', 'POST'])
@login_required
def attendance_report():
    """View monthly attendance reports"""
    form = AttendanceReportForm()
    
    # Set default to current month/year
    if not form.month.data:
        form.month.data = datetime.now().month
    if not form.year.data:
        form.year.data = datetime.now().year
    
    report_data = None
    
    if form.validate_on_submit():
        month = form.month.data
        year = form.year.data
        
        # Get all active players
        active_players = User.query.filter_by(active=True).filter(User.username != 'Dummy').order_by(User.username).all()
        
        # Calculate attendance for each player
        report_data = []
        for player in active_players:
            # Count days present in the month
            days_present = Attendance.query.filter(
                Attendance.user_id == player.id,
                Attendance.present == True,
                func.extract('year', Attendance.date) == year,
                func.extract('month', Attendance.date) == month
            ).count()
            
            # Count total days logged in the month
            total_days = Attendance.query.filter(
                Attendance.user_id == player.id,
                func.extract('year', Attendance.date) == year,
                func.extract('month', Attendance.date) == month
            ).count()
            
            # Calculate attendance percentage
            attendance_percentage = round((days_present / total_days * 100) if total_days > 0 else 0, 1)
            
            report_data.append({
                'player': player,
                'days_present': days_present,
                'total_days': total_days,
                'attendance_percentage': attendance_percentage
            })
        
        # Sort by attendance percentage (descending)
        report_data.sort(key=lambda x: x['attendance_percentage'], reverse=True)
    
    return render_template('attendance_report.html', title='Attendance Report', form=form, report_data=report_data)

@app.route('/edit_match/<int:match_id>', methods=['GET', 'POST'])
@login_required
def edit_match(match_id):
    match = Match.query.get_or_404(match_id)
    
    # Check if user can edit this match (either admin or the person who logged it)
    if not current_user.admin and match.user_id != current_user.id:
        flash('You can only edit matches that you logged.', 'error')
        return redirect(url_for('activity'))
    
    if request.method == 'GET':
        if match.match_type == 'singles':
            form = SinglesScoreForm()
            form.player1.choices = [(u.id, u.username) for u in User.query.filter_by(active=True).order_by(User.username).all()]
            form.player2.choices = [(u.id, u.username) for u in User.query.filter_by(active=True).order_by(User.username).all()]
            form.player1.data = match.singles_player1_id
            form.player2.data = match.singles_player2_id
            form.player1_score.data = match.player1_score
            form.player2_score.data = match.player2_score
            return render_template('edit_match_singles.html', title='Edit Singles Match', form=form, match=match)
        else:
            form = DoublesPlayerForm()
            active_players = User.query.filter_by(active=True).order_by(User.username).all()
            player_choices = [(u.id, u.username) for u in active_players]
            
            # Set choices for all player dropdowns
            form.team1_player1.choices = player_choices
            form.team1_player2.choices = player_choices
            form.team2_player1.choices = player_choices
            form.team2_player2.choices = player_choices
            
            # Set current values from the match
            if match.team1:
                form.team1_player1.data = match.team1.user1_id
                form.team1_player2.data = match.team1.user2_id
            if match.team2:
                form.team2_player1.data = match.team2.user1_id
                form.team2_player2.data = match.team2.user2_id
            
            form.team1_score.data = match.team1_score
            form.team2_score.data = match.team2_score
            return render_template('edit_match_doubles.html', title='Edit Doubles Match', form=form, match=match)
    
    if request.method == 'POST':
        if match.match_type == 'singles':
            form = SinglesScoreForm()
            form.player1.choices = [(u.id, u.username) for u in User.query.filter_by(active=True).order_by(User.username).all()]
            form.player2.choices = [(u.id, u.username) for u in User.query.filter_by(active=True).order_by(User.username).all()]
            
            if form.validate_on_submit():
                # Store original values for logging
                original_data = {
                    'player1': match.singles_player1_id,
                    'player2': match.singles_player2_id,
                    'score1': match.player1_score,
                    'score2': match.player2_score
                }
                
                # Update match
                match.singles_player1_id = form.player1.data
                match.singles_player2_id = form.player2.data
                match.player1_score = form.player1_score.data
                match.player2_score = form.player2_score.data
                match.user_id = current_user.id  # Update who made the change
                
                db.session.commit()
                
                action_type = "Admin" if current_user.admin else "User"
                logging.info(f"{action_type} {current_user.username} (ID: {current_user.id}) edited singles match {match_id}: "
                           f"Player1: {original_data['player1']}->{form.player1.data}, "
                           f"Player2: {original_data['player2']}->{form.player2.data}, "
                           f"Score: {original_data['score1']}-{original_data['score2']} -> {form.player1_score.data}-{form.player2_score.data}")
                
                flash('Singles match updated successfully!', 'success')
                return redirect(url_for('activity'))
        else:
            form = DoublesPlayerForm()
            active_players = User.query.filter_by(active=True).order_by(User.username).all()
            player_choices = [(u.id, u.username) for u in active_players]
            
            # Set choices for all player dropdowns
            form.team1_player1.choices = player_choices
            form.team1_player2.choices = player_choices
            form.team2_player1.choices = player_choices
            form.team2_player2.choices = player_choices
            
            # Set current values from the match
            if match.team1:
                form.team1_player1.data = match.team1.user1_id
                form.team1_player2.data = match.team1.user2_id
            if match.team2:
                form.team2_player1.data = match.team2.user1_id
                form.team2_player2.data = match.team2.user2_id
            
            form.team1_score.data = match.team1_score
            form.team2_score.data = match.team2_score
            
            if form.validate_on_submit():
                # Store original values for logging
                original_data = {
                    'team1': match.team1_id,
                    'team2': match.team2_id,
                    'score1': match.team1_score,
                    'score2': match.team2_score
                }
                
                # Get or create teams based on selected players
                team1_players = {form.team1_player1.data, form.team1_player2.data}
                team2_players = {form.team2_player1.data, form.team2_player2.data}
                
                # Find or create team 1
                team1 = Team.query.filter(
                    ((Team.user1_id == form.team1_player1.data) & (Team.user2_id == form.team1_player2.data)) |
                    ((Team.user1_id == form.team1_player2.data) & (Team.user2_id == form.team1_player1.data))
                ).first()
                
                if not team1:
                    # Create new team with default name
                    user1 = User.query.get(form.team1_player1.data)
                    user2 = User.query.get(form.team1_player2.data)
                    team1_name = f"{min(user1.username, user2.username)}-{max(user1.username, user2.username)}"
                    team1 = Team(user1_id=form.team1_player1.data, user2_id=form.team1_player2.data, name=team1_name)
                    db.session.add(team1)
                    db.session.flush()  # Get the ID
                
                # Find or create team 2
                team2 = Team.query.filter(
                    ((Team.user1_id == form.team2_player1.data) & (Team.user2_id == form.team2_player2.data)) |
                    ((Team.user1_id == form.team2_player2.data) & (Team.user2_id == form.team2_player1.data))
                ).first()
                
                if not team2:
                    # Create new team with default name
                    user1 = User.query.get(form.team2_player1.data)
                    user2 = User.query.get(form.team2_player2.data)
                    team2_name = f"{min(user1.username, user2.username)}-{max(user1.username, user2.username)}"
                    team2 = Team(user1_id=form.team2_player1.data, user2_id=form.team2_player2.data, name=team2_name)
                    db.session.add(team2)
                    db.session.flush()  # Get the ID
                
                # Update match
                match.team1_id = team1.id
                match.team2_id = team2.id
                match.team1_score = form.team1_score.data
                match.team2_score = form.team2_score.data
                match.user_id = current_user.id  # Update who made the change
                
                db.session.commit()
                
                # Get player names for logging
                team1_player1_name = User.query.get(form.team1_player1.data).username
                team1_player2_name = User.query.get(form.team1_player2.data).username
                team2_player1_name = User.query.get(form.team2_player1.data).username
                team2_player2_name = User.query.get(form.team2_player2.data).username
                
                action_type = "Admin" if current_user.admin else "User"
                logging.info(f"{action_type} {current_user.username} (ID: {current_user.id}) edited doubles match {match_id}: "
                           f"Team1: {original_data['team1']}->{team1.id} ({team1_player1_name}-{team1_player2_name}), "
                           f"Team2: {original_data['team2']}->{team2.id} ({team2_player1_name}-{team2_player2_name}), "
                           f"Score: {original_data['score1']}-{original_data['score2']} -> {form.team1_score.data}-{form.team2_score.data}")
                
                flash('Doubles match updated successfully!', 'success')
                return redirect(url_for('activity'))
    
    # If validation fails, re-render the form
    if match.match_type == 'singles':
        return render_template('edit_match_singles.html', title='Edit Singles Match', form=form, match=match)
    else:
        return render_template('edit_match_doubles.html', title='Edit Doubles Match', form=form, match=match)

@app.route('/attendance/overwrite', methods=['GET', 'POST'])
@login_required
def overwrite_attendance():
    """Route to overwrite attendance for a specific date, with date selection. Admin or attendance logger can edit."""
    form = AttendanceLogForm()
    selected_date = form.date.data if form.date.data else None
    existing_attendance = []
    attendance_dict = {}
    show_form = False

    if request.method == 'POST':
        # Date must be selected
        if not form.date.data:
            flash('Please select a date to overwrite attendance.', 'error')
            return render_template('overwrite_attendance.html', title='Overwrite Attendance', form=form, players=[], selected_date=None, existing_attendance={})
        selected_date = form.date.data
        # Check if attendance exists for this date
        existing_attendance = Attendance.query.filter_by(date=selected_date).all()
        if not existing_attendance:
            flash(f'No attendance records found for {selected_date.strftime("%Y-%m-%d")}. Cannot overwrite.', 'error')
            return render_template('overwrite_attendance.html', title='Overwrite Attendance', form=form, players=[], selected_date=selected_date, existing_attendance={})
        
        # Check permissions - only admin or the person who logged the attendance can edit
        attendance_logger_id = existing_attendance[0].logged_by if existing_attendance else None
        if not current_user.admin and current_user.id != attendance_logger_id:
            flash('You can only edit attendance that you logged or have admin privileges.', 'error')
            return redirect(url_for('activity'))
        
        # Overwrite logic
        Attendance.query.filter_by(date=selected_date).delete()
        active_players = User.query.filter_by(active=True).filter(User.username != 'Dummy').order_by(User.username).all()
        attendance_records = []
        for player in active_players:
            present = request.form.get(f'present_{player.id}') == 'on'
            attendance = Attendance(
                date=selected_date,
                user_id=player.id,
                present=present,
                logged_by=current_user.id
            )
            attendance_records.append(attendance)
        db.session.add_all(attendance_records)
        db.session.commit()
        present_count = sum(1 for a in attendance_records if a.present)
        total_count = len(attendance_records)
        flash(f'Attendance overwritten successfully for {selected_date.strftime("%Y-%m-%d")}. {present_count}/{total_count} players present.', 'success')
        
        # Redirect back to activity page if that's where the request came from
        if request.referrer and 'activity' in request.referrer:
            return redirect(url_for('activity'))
        else:
            return redirect(url_for('attendance_report'))
    elif request.method == 'GET' and request.args.get('date'):
        # Date selected via GET param
        try:
            selected_date = datetime.strptime(request.args.get('date'), '%Y-%m-%d').date()
            form.date.data = selected_date
        except Exception:
            flash('Invalid date format.', 'error')
            return render_template('overwrite_attendance.html', title='Overwrite Attendance', form=form, players=[], selected_date=None, existing_attendance={})
        existing_attendance = Attendance.query.filter_by(date=selected_date).all()
        if not existing_attendance:
            flash(f'No attendance records found for {selected_date.strftime("%Y-%m-%d")}. Cannot overwrite.', 'error')
            return render_template('overwrite_attendance.html', title='Overwrite Attendance', form=form, players=[], selected_date=selected_date, existing_attendance={})
        
        # Check permissions - only admin or the person who logged the attendance can edit
        attendance_logger_id = existing_attendance[0].logged_by if existing_attendance else None
        if not current_user.admin and current_user.id != attendance_logger_id:
            flash('You can only edit attendance that you logged or have admin privileges.', 'error')
            return redirect(url_for('activity'))
        
        attendance_dict = {a.user_id: a.present for a in existing_attendance}
        show_form = True
    else:
        # Initial GET, just show date picker
        return render_template('overwrite_attendance.html', title='Overwrite Attendance', form=form, players=[], selected_date=None, existing_attendance={})

    # If we reach here, show the form for the selected date
    active_players = User.query.filter_by(active=True).filter(User.username != 'Dummy').order_by(User.username).all()
    return render_template('overwrite_attendance.html', title='Overwrite Attendance', form=form, players=active_players, selected_date=selected_date, existing_attendance=attendance_dict)

@app.route('/admin/export_database')
@login_required
@admin_required
def export_database():
    """Export database file for admin download"""
    import tempfile
    import shutil
    import os
    from flask import send_file, current_app
    
    # Determine database file path
    if os.path.exists('/data/app.db'):
        db_path = '/data/app.db'
    elif os.path.exists('production_app.db'):
        db_path = 'production_app.db'
    else:
        db_path = 'app.db'
    
    if not os.path.exists(db_path):
        flash('Database file not found!', 'error')
        return redirect(url_for('player_management'))
    
    temp_file = None
    try:
        # Create a temporary copy to avoid file locking issues
        temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        shutil.copy2(db_path, temp_file.name)
        temp_file.close()
        
        # Generate filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f'badminton_app_{timestamp}.db'
        
        logging.info(f"Admin {current_user.username} (ID: {current_user.id}) exported database from {db_path}")
        
        return send_file(
            temp_file.name,
            as_attachment=True,
            download_name=filename,
            mimetype='application/octet-stream'
        )
        
    except Exception as e:
        logging.error(f"Error exporting database: {str(e)}")
        flash(f'Error exporting database: {str(e)}', 'error')
        return redirect(url_for('player_management'))
    
    finally:
        # Clean up temporary file if it exists
        if temp_file and os.path.exists(temp_file.name):
            try:
                os.unlink(temp_file.name)
            except:
                pass  # Ignore cleanup errors 