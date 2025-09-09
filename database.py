from config import Config
import sqlite3
import os
import bcrypt

class Database:
    def __init__(self, db_path=None):
        self.db_path = db_path or Config.DATABASE_PATH
        self.init_database()
    
    def init_database(self):
        """Initialize the database with required tables"""
        # Ensure the database directory exists
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # Create users table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                is_admin BOOLEAN DEFAULT 0,
                is_active BOOLEAN DEFAULT 1,
                profile_data TEXT DEFAULT '{}',
                allowed_services TEXT DEFAULT 'tts,stt',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')
        
        # Create files table (consolidated for all file types)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                filename TEXT NOT NULL,
                original_filename TEXT NOT NULL,
                file_path TEXT NOT NULL,
                file_type TEXT NOT NULL,
                file_size INTEGER,
                mime_type TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        ''')
        
        # Create conversions table (for TTS/STT records)
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS conversions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                conversion_type TEXT NOT NULL,
                input_text TEXT,
                input_file_id INTEGER,
                output_text TEXT,
                output_file_id INTEGER,
                source_language TEXT,
                target_languages TEXT,
                status TEXT DEFAULT 'pending',
                error_message TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                completed_at TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (id),
                FOREIGN KEY (input_file_id) REFERENCES files (id),
                FOREIGN KEY (output_file_id) REFERENCES files (id)
            )
        ''')

        # Create feedback table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS feedback (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                subject TEXT NOT NULL,
                message TEXT NOT NULL,
                status TEXT DEFAULT 'open',
                admin_response TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (id)
            )
        ''')

        # Create demo activity table for tracking anonymous conversions
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS demo_activity (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                session_id TEXT NOT NULL,
                conversion_type TEXT NOT NULL,
                input_text TEXT,
                input_filename TEXT,
                output_filename TEXT,
                language TEXT,
                status TEXT DEFAULT 'completed',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        ''')

        conn.commit()
        conn.close()
    
    def authenticate_user(self, email, password):
        """Authenticate user with email and password"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM users WHERE email = ?', (email,))
        user = cursor.fetchone()
        
        conn.close()
        
        if user and bcrypt.checkpw(password.encode('utf-8'), user['password_hash'].encode('utf-8')):
            return dict(user)
        return None
    
    def create_user(self, username, email, password, is_admin=False):
        """Create a new user"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        try:
            password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
            cursor.execute('''
                INSERT INTO users (username, email, password_hash, is_admin)
                VALUES (?, ?, ?, ?)
            ''', (username, email, password_hash, is_admin))

            user_id = cursor.lastrowid
            conn.commit()
            conn.close()
            return user_id
        except sqlite3.IntegrityError:
            conn.close()
            return None
    
    def get_user_by_id(self, user_id):
        """Get user by ID"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute('SELECT * FROM users WHERE id = ?', (user_id,))
        user = cursor.fetchone()
        
        conn.close()
        return dict(user) if user else None
    
    def update_user(self, user_id, username, email, password=None):
        """Update user information. Hashes password if provided."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        try:
            if password:
                password_hash = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')
                cursor.execute('''
                    UPDATE users SET username = ?, email = ?, password_hash = ?
                    WHERE id = ?
                ''', (username, email, password_hash, user_id))
            else:
                cursor.execute('''
                    UPDATE users SET username = ?, email = ?
                    WHERE id = ?
                ''', (username, email, user_id))
            
            conn.commit()
            conn.close()
            return cursor.rowcount > 0
        except sqlite3.IntegrityError:
            conn.close()
            return False
    
    def create_file(self, user_id, filename, original_filename, file_path, file_type, file_size, mime_type):
        """Create a file record"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO files (user_id, filename, original_filename, file_path, file_type, file_size, mime_type)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (user_id, filename, original_filename, file_path, file_type, file_size, mime_type))
        
        file_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return file_id
    
    def get_file(self, file_id, user_id=None):
        """Get file by ID"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        if user_id:
            cursor.execute('SELECT * FROM files WHERE id = ? AND user_id = ?', (file_id, user_id))
        else:
            cursor.execute('SELECT * FROM files WHERE id = ?', (file_id,))
        
        file_record = cursor.fetchone()
        conn.close()
        return dict(file_record) if file_record else None
    
    def get_user_files(self, user_id, file_type=None):
        """Get all files for a user"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        if file_type:
            cursor.execute('''
                SELECT * FROM files 
                WHERE user_id = ? AND file_type = ?
                ORDER BY created_at DESC
            ''', (user_id, file_type))
        else:
            cursor.execute('''
                SELECT * FROM files 
                WHERE user_id = ?
                ORDER BY created_at DESC
            ''', (user_id,))
        
        files = cursor.fetchall()
        conn.close()
        return [dict(f) for f in files]
    
    def delete_file(self, file_id, user_id):
        """Delete a file record"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('DELETE FROM files WHERE id = ? AND user_id = ?', (file_id, user_id))
        conn.commit()
        conn.close()
        return cursor.rowcount > 0
    
    def create_conversion(self, user_id, conversion_type, source_language=None, input_text=None, input_file_id=None):
        """Create a conversion record"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO conversions (user_id, conversion_type, input_text, input_file_id, source_language)
            VALUES (?, ?, ?, ?, ?)
        ''', (user_id, conversion_type, input_text, input_file_id, source_language))
        
        conversion_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return conversion_id
    
    def update_conversion(self, conversion_id, status, output_text=None, output_file_id=None, error_message=None):
        """Update conversion status"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            UPDATE conversions 
            SET status = ?, output_text = ?, output_file_id = ?, error_message = ?, completed_at = CURRENT_TIMESTAMP
            WHERE id = ?
        ''', (status, output_text, output_file_id, error_message, conversion_id))
        
        conn.commit()
        conn.close()
        return cursor.rowcount > 0
    
    def get_user_stats(self, user_id):
        """Get user statistics"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        # Get file counts
        cursor.execute('''
            SELECT file_type, COUNT(*) as count 
            FROM files 
            WHERE user_id = ? 
            GROUP BY file_type
        ''', (user_id,))
        
        file_counts = cursor.fetchall()
        file_stats = {row['file_type']: row['count'] for row in file_counts}
        
        # Get conversion counts
        cursor.execute('''
            SELECT conversion_type, COUNT(*) as count 
            FROM conversions 
            WHERE user_id = ? 
            GROUP BY conversion_type
        ''', (user_id,))
        
        conversion_counts = cursor.fetchall()
        conversion_stats = {row['conversion_type']: row['count'] for row in conversion_counts}
        
        conn.close()
        
        return {
            'total_files': sum(file_stats.values()),
            'total_conversions': sum(conversion_stats.values()),
            'file_breakdown': file_stats,
            'conversion_breakdown': conversion_stats
        }
    
    def get_user_conversions(self, user_id, limit=None):
        """Get user conversions"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        query = '''
            SELECT c.*, f.original_filename as input_filename, of.original_filename as output_filename
            FROM conversions c
            LEFT JOIN files f ON c.input_file_id = f.id
            LEFT JOIN files of ON c.output_file_id = of.id
            WHERE c.user_id = ?
            ORDER BY c.created_at DESC
        '''
        
        if limit:
            query += f' LIMIT {limit}'
        
        cursor.execute(query, (user_id,))
        conversions = cursor.fetchall()
        conn.close()
        
        return [dict(c) for c in conversions]
    
    def add_conversion(self, conversion_data):
        """Add conversion record (alternative method)"""
        return self.create_conversion(
            conversion_data['user_id'],
            conversion_data['conversion_type'],
            conversion_data.get('source_language'),
            conversion_data.get('input_text'),
            conversion_data.get('input_file_id')
        )

    # Admin Management Methods
    def get_all_users(self):
        """Get all users for admin dashboard"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute('''
            SELECT id, username, email, is_admin, is_active, created_at, allowed_services
            FROM users ORDER BY created_at DESC
        ''')
        users = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return users

    def update_user_status(self, user_id, is_active):
        """Update user active status"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('UPDATE users SET is_active = ? WHERE id = ?', (is_active, user_id))
        conn.commit()
        conn.close()
        return cursor.rowcount > 0

    def update_user_services(self, user_id, allowed_services):
        """Update user allowed services"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('UPDATE users SET allowed_services = ? WHERE id = ?', (allowed_services, user_id))
        conn.commit()
        conn.close()
        return cursor.rowcount > 0

    def get_user_by_id(self, user_id):
        """Get user by ID"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute('SELECT * FROM users WHERE id = ?', (user_id,))
        user = cursor.fetchone()
        conn.close()
        return dict(user) if user else None

    def update_user_profile(self, user_id, profile_data):
        """Update user profile data"""
        import json
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('UPDATE users SET profile_data = ? WHERE id = ?',
                      (json.dumps(profile_data), user_id))
        conn.commit()
        conn.close()
        return cursor.rowcount > 0

    # Feedback Management Methods
    def add_feedback(self, user_id, subject, message):
        """Add user feedback"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('''
            INSERT INTO feedback (user_id, subject, message)
            VALUES (?, ?, ?)
        ''', (user_id, subject, message))

        feedback_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return feedback_id

    def get_all_feedback(self):
        """Get all feedback for admin"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute('''
            SELECT f.*, u.username, u.email
            FROM feedback f
            JOIN users u ON f.user_id = u.id
            ORDER BY f.created_at DESC
        ''')
        feedback = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return feedback

    def get_user_feedback(self, user_id):
        """Get feedback for specific user"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute('''
            SELECT * FROM feedback WHERE user_id = ? ORDER BY created_at DESC
        ''', (user_id,))
        feedback = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return feedback

    def update_feedback_response(self, feedback_id, admin_response, status='responded'):
        """Update feedback with admin response"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('''
            UPDATE feedback
            SET admin_response = ?, status = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
        ''', (admin_response, status, feedback_id))

        conn.commit()
        conn.close()
        return cursor.rowcount > 0

    def get_system_stats(self):
        """Get system statistics for admin dashboard"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        # Get user stats
        cursor.execute('SELECT COUNT(*) as total_users FROM users')
        total_users = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) as active_users FROM users WHERE is_active = 1')
        active_users = cursor.fetchone()[0]

        # Get file stats
        cursor.execute('SELECT COUNT(*) as total_files FROM files')
        total_files = cursor.fetchone()[0]

        # Get conversion stats
        cursor.execute('SELECT COUNT(*) as total_conversions FROM conversions')
        total_conversions = cursor.fetchone()[0]

        cursor.execute('SELECT COUNT(*) as pending_feedback FROM feedback WHERE status = "open"')
        pending_feedback = cursor.fetchone()[0]

        conn.close()

        return {
            'total_users': total_users,
            'active_users': active_users,
            'total_files': total_files,
            'total_conversions': total_conversions,
            'pending_feedback': pending_feedback
        }

    # Demo Activity Methods
    def create_demo_activity(self, session_id, conversion_type, input_text=None, input_filename=None,
                           output_filename=None, language=None, status='completed'):
        """Create a demo activity record"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('''
            INSERT INTO demo_activity (session_id, conversion_type, input_text, input_filename,
                                     output_filename, language, status)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', (session_id, conversion_type, input_text, input_filename, output_filename, language, status))

        activity_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return activity_id

    def get_recent_demo_activity(self, limit=10):
        """Get recent demo activity"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute('''
            SELECT * FROM demo_activity
            ORDER BY created_at DESC
            LIMIT ?
        ''', (limit,))

        activities = cursor.fetchall()
        conn.close()
        return [dict(activity) for activity in activities]

    def cleanup_old_demo_activity(self, days=7):
        """Clean up old demo activity records"""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('''
            DELETE FROM demo_activity
            WHERE created_at < datetime('now', '-{} days')
        '''.format(days))

        deleted_count = cursor.rowcount
        conn.commit()
        conn.close()
        return deleted_count
