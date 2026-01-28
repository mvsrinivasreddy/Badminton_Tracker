#!/usr/bin/env python3
"""
Script to check detailed match information for analytics debugging
"""
import sqlite3
import os

def check_match_details(db_path):
    """Check detailed match information"""
    if not os.path.exists(db_path):
        print(f"Error: Database file '{db_path}' not found!")
        return
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        print(f"=== Detailed Match Analysis: {db_path} ===\n")
        
        # Check matches with all details
        print("--- MATCH DETAILS ---")
        cursor.execute("""
            SELECT id, match_type, timestamp, user_id, 
                   singles_player1_id, singles_player2_id, player1_score, player2_score,
                   team1_id, team2_id, team1_score, team2_score
            FROM match 
            ORDER BY id;
        """)
        matches = cursor.fetchall()
        print(f"Total matches: {len(matches)}")
        
        for match in matches:
            match_id, match_type, timestamp, user_id = match[0:4]
            print(f"\nMatch {match_id}: {match_type} on {timestamp} (logged by user {user_id})")
            
            if match_type == 'singles':
                p1_id, p2_id, p1_score, p2_score = match[4:8]
                print(f"  Players: {p1_id} vs {p2_id}")
                print(f"  Score: {p1_score} - {p2_score}")
                print(f"  Winner: {p1_id if p1_score > p2_score else p2_id}")
            else:  # doubles
                t1_id, t2_id, t1_score, t2_score = match[8:12]
                print(f"  Teams: {t1_id} vs {t2_id}")
                print(f"  Score: {t1_score} - {t2_score}")
                print(f"  Winner: {t1_id if t1_score > t2_score else t2_id}")
        
        # Check teams with player names
        print("\n--- TEAM DETAILS ---")
        cursor.execute("""
            SELECT t.id, t.name, t.user1_id, t.user2_id, 
                   u1.username as user1_name, u2.username as user2_name
            FROM team t
            JOIN user u1 ON t.user1_id = u1.id
            JOIN user u2 ON t.user2_id = u2.id
            ORDER BY t.id;
        """)
        teams = cursor.fetchall()
        print(f"Total teams: {len(teams)}")
        for team in teams:
            team_id, name, u1_id, u2_id, u1_name, u2_name = team
            team_name = name if name else f"{u1_name}-{u2_name}"
            print(f"  Team {team_id}: {team_name} ({u1_name} & {u2_name})")
        
        # Check analytics calculations
        print("\n--- ANALYTICS CALCULATION TEST ---")
        
        # Test singles wins for a specific player (let's use player ID 2 - Srinivas)
        player_id = 2
        cursor.execute("""
            SELECT COUNT(*) FROM match 
            WHERE match_type = 'singles' 
            AND ((singles_player1_id = ? AND player1_score > player2_score) 
                 OR (singles_player2_id = ? AND player2_score > player1_score))
        """, (player_id, player_id))
        singles_wins = cursor.fetchone()[0]
        
        cursor.execute("""
            SELECT COUNT(*) FROM match 
            WHERE match_type = 'singles' 
            AND (singles_player1_id = ? OR singles_player2_id = ?)
        """, (player_id, player_id))
        singles_games = cursor.fetchone()[0]
        
        print(f"Player ID {player_id} (Srinivas):")
        print(f"  Singles games: {singles_games}")
        print(f"  Singles wins: {singles_wins}")
        
        # Test doubles wins for the same player
        cursor.execute("""
            SELECT t.id FROM team t 
            WHERE t.user1_id = ? OR t.user2_id = ?
        """, (player_id, player_id))
        player_teams = [row[0] for row in cursor.fetchall()]
        
        if player_teams:
            placeholders = ','.join('?' * len(player_teams))
            cursor.execute(f"""
                SELECT COUNT(*) FROM match 
                WHERE match_type = 'doubles' 
                AND ((team1_id IN ({placeholders}) AND team1_score > team2_score) 
                     OR (team2_id IN ({placeholders}) AND team2_score > team1_score))
            """, player_teams + player_teams)
            doubles_wins = cursor.fetchone()[0]
            
            cursor.execute(f"""
                SELECT COUNT(*) FROM match 
                WHERE match_type = 'doubles' 
                AND (team1_id IN ({placeholders}) OR team2_id IN ({placeholders}))
            """, player_teams + player_teams)
            doubles_games = cursor.fetchone()[0]
            
            print(f"  Doubles games: {doubles_games}")
            print(f"  Doubles wins: {doubles_wins}")
            print(f"  Total games: {singles_games + doubles_games}")
            print(f"  Total wins: {singles_wins + doubles_wins}")
        else:
            print(f"  No teams found for player {player_id}")
        
        conn.close()
        
    except Exception as e:
        print(f"Error reading database: {e}")

if __name__ == '__main__':
    # Check local database
    check_match_details('app.db') 