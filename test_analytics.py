#!/usr/bin/env python3
"""
Script to test analytics calculations
"""
import sqlite3
import os

def test_analytics():
    """Test analytics calculations"""
    db_path = 'app.db'
    if not os.path.exists(db_path):
        print(f"Error: Database file '{db_path}' not found!")
        return
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        print("=== ANALYTICS TEST ===\n")
        
        # Get all active players (excluding Dummy)
        cursor.execute("SELECT id, username FROM user WHERE active = 1 AND username != 'Dummy' ORDER BY username")
        players = cursor.fetchall()
        print(f"Active players: {len(players)}")
        for player in players:
            print(f"  {player[0]}: {player[1]}")
        
        print("\n=== PLAYER ANALYTICS ===")
        for player_id, player_name in players:
            print(f"\n{player_name} (ID: {player_id}):")
            
            # Singles games and wins
            cursor.execute("""
                SELECT COUNT(*) FROM match 
                WHERE match_type = 'singles' 
                AND (singles_player1_id = ? OR singles_player2_id = ?)
            """, (player_id, player_id))
            singles_games = cursor.fetchone()[0]
            
            cursor.execute("""
                SELECT COUNT(*) FROM match 
                WHERE match_type = 'singles' 
                AND ((singles_player1_id = ? AND player1_score > player2_score) 
                     OR (singles_player2_id = ? AND player2_score > player1_score))
            """, (player_id, player_id))
            singles_wins = cursor.fetchone()[0]
            
            # Doubles games and wins
            cursor.execute("""
                SELECT t.id FROM team t 
                WHERE t.user1_id = ? OR t.user2_id = ?
            """, (player_id, player_id))
            player_teams = [row[0] for row in cursor.fetchall()]
            
            doubles_games = 0
            doubles_wins = 0
            if player_teams:
                placeholders = ','.join('?' * len(player_teams))
                cursor.execute(f"""
                    SELECT COUNT(*) FROM match 
                    WHERE match_type = 'doubles' 
                    AND (team1_id IN ({placeholders}) OR team2_id IN ({placeholders}))
                """, player_teams + player_teams)
                doubles_games = cursor.fetchone()[0]
                
                cursor.execute(f"""
                    SELECT COUNT(*) FROM match 
                    WHERE match_type = 'doubles' 
                    AND ((team1_id IN ({placeholders}) AND team1_score > team2_score) 
                         OR (team2_id IN ({placeholders}) AND team2_score > team1_score))
                """, player_teams + player_teams)
                doubles_wins = cursor.fetchone()[0]
            
            total_games = singles_games + doubles_games
            total_wins = singles_wins + doubles_wins
            
            print(f"  Singles: {singles_games} games, {singles_wins} wins")
            print(f"  Doubles: {doubles_games} games, {doubles_wins} wins")
            print(f"  Total: {total_games} games, {total_wins} wins")
            if total_games > 0:
                win_rate = (total_wins / total_games) * 100
                print(f"  Win rate: {win_rate:.1f}%")
        
        print("\n=== TEAM ANALYTICS ===")
        cursor.execute("""
            SELECT t.id, t.name, t.user1_id, t.user2_id, 
                   u1.username as user1_name, u2.username as user2_name
            FROM team t
            JOIN user u1 ON t.user1_id = u1.id
            JOIN user u2 ON t.user2_id = u2.id
            ORDER BY t.id
        """)
        teams = cursor.fetchall()
        
        team_stats = []
        for team_id, name, u1_id, u2_id, u1_name, u2_name in teams:
            team_name = name if name else f"{u1_name}-{u2_name}"
            
            # Total matches
            cursor.execute("""
                SELECT COUNT(*) FROM match 
                WHERE match_type = 'doubles' 
                AND (team1_id = ? OR team2_id = ?)
            """, (team_id, team_id))
            total_matches = cursor.fetchone()[0]
            
            # Wins
            cursor.execute("""
                SELECT COUNT(*) FROM match 
                WHERE match_type = 'doubles' 
                AND ((team1_id = ? AND team1_score > team2_score) 
                     OR (team2_id = ? AND team2_score > team1_score))
            """, (team_id, team_id))
            wins = cursor.fetchone()[0]
            
            losses = total_matches - wins
            win_rate = (wins / total_matches * 100) if total_matches > 0 else 0
            
            if total_matches > 0:  # Only show teams with matches
                team_stats.append({
                    'name': team_name,
                    'players': f"{u1_name} & {u2_name}",
                    'matches': total_matches,
                    'wins': wins,
                    'losses': losses,
                    'win_rate': win_rate
                })
        
        # Sort by wins descending
        team_stats.sort(key=lambda x: x['wins'], reverse=True)
        
        print(f"Teams with matches: {len(team_stats)}")
        for team in team_stats[:10]:  # Show top 10 teams
            print(f"\n{team['name']} ({team['players']}):")
            print(f"  {team['matches']} matches, {team['wins']} wins, {team['losses']} losses")
            print(f"  Win rate: {team['win_rate']:.1f}%")
        
        conn.close()
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == '__main__':
    test_analytics() 