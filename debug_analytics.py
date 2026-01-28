#!/usr/bin/env python3

from datetime import datetime, timedelta, date
from app import app, db
from app.models import User, Match
from sqlalchemy import or_

def test_date_filtering():
    with app.app_context():
        # Test the date filtering logic
        time_filter = 'today'
        today = date.today()
        
        print(f"Today's date: {today}")
        
        if time_filter == 'today':
            date_filter = (today, today)
            print(f"Date filter for today: {date_filter}")
        
        # Check all matches in database
        all_matches = Match.query.all()
        print(f"Total matches in database: {len(all_matches)}")
        
        if all_matches:
            print("Sample matches:")
            for match in all_matches[:5]:
                print(f"  Match ID {match.id}: {match.timestamp} - Type: {match.match_type}")
                if match.match_type == 'singles':
                    print(f"    {match.singles_player1.username} vs {match.singles_player2.username} ({match.player1_score}-{match.player2_score})")
                else:
                    print(f"    Team {match.team1_id} vs Team {match.team2_id} ({match.team1_score}-{match.team2_score})")
        
        # Test with a specific player
        player = User.query.filter_by(active=True).filter(User.username != 'Dummy').first()
        if player:
            print(f"\nTesting with player: {player.username}")
            
            # Test singles games query
            singles_query = Match.query.filter(
                Match.match_type == 'singles', 
                or_(Match.singles_player1_id == player.id, Match.singles_player2_id == player.id)
            )
            
            # Apply date filter
            if date_filter:
                start_dt, end_dt = date_filter
                start_datetime = datetime.combine(start_dt, datetime.min.time())
                end_datetime = datetime.combine(end_dt, datetime.max.time())
                filtered_query = singles_query.filter(Match.timestamp >= start_datetime, Match.timestamp <= end_datetime)
                print(f"Date range: {start_datetime} to {end_datetime}")
            else:
                filtered_query = singles_query
                print("No date filter applied")
            
            total_singles_games = filtered_query.count()
            print(f"Total singles games in date range: {total_singles_games}")
            
            # Get all matches for this player to see what dates they have
            all_matches = singles_query.all()
            print(f"Total all-time singles games: {len(all_matches)}")
            for match in all_matches[:5]:  # Show first 5 matches
                print(f"  Match: {match.timestamp} - {match.singles_player1.username} vs {match.singles_player2.username}")
        else:
            print("No active players found")

if __name__ == '__main__':
    test_date_filtering() 