from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from cryptography.fernet import Fernet

import sqlite3
import os
import base64
import datetime
import time
import random
import string
import secrets

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', secrets.token_hex(16))

def setup_encryption():
    if not os.path.exists('secret.key'):
        key = Fernet.generate_key()
        with open('secret.key', 'wb') as key_file:
            key_file.write(key)
    
    with open('secret.key', 'rb') as key_file:
        key = key_file.read()
    
    return Fernet(key)

cipher_suite = setup_encryption()

def get_db_connection():
    conn = sqlite3.connect('user_data.db', timeout=20.0)
    conn.execute('PRAGMA journal_mode=WAL;')
    return conn

def init_db():
    with get_db_connection() as conn:
        c = conn.cursor()
        
        # Crear tabla users si no existe
        c.execute('''CREATE TABLE IF NOT EXISTS users (
                        username TEXT PRIMARY KEY,
                        password TEXT,
                        role TEXT)''')
        
        # Verificar si la columna role existe
        c.execute("PRAGMA table_info(users)")
        columns = [info[1] for info in c.fetchall()]
        if 'role' not in columns:
            c.execute("ALTER TABLE users ADD COLUMN role TEXT")
            default_role = cipher_suite.encrypt(b"user").decode()
            c.execute("UPDATE users SET role = ? WHERE role IS NULL", (default_role,))
        
        # Crear tabla military_data
        c.execute('''CREATE TABLE IF NOT EXISTS military_data (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        username TEXT,
                        full_name TEXT,
                        military_id TEXT,
                        rank_position TEXT,
                        unit TEXT,
                        visit_area TEXT,
                        purpose TEXT,
                        entry_datetime TEXT,
                        digital_signature TEXT,
                        photo_data TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (username) REFERENCES users (username))''')
        
        # Crear tabla personal_data
        c.execute('''CREATE TABLE IF NOT EXISTS personal_data (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        username TEXT,
                        name TEXT,
                        surname TEXT,
                        id_number TEXT,
                        phone TEXT,
                        city TEXT,
                        address TEXT,
                        neighborhood TEXT,
                        gender TEXT,
                        age TEXT,
                        email TEXT,
                        profession TEXT,
                        experience TEXT,
                        education TEXT,
                        skills TEXT,
                        FOREIGN KEY (username) REFERENCES users (username))''')
        
        # Crear tabla user_activity
        c.execute('''CREATE TABLE IF NOT EXISTS user_activity (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        username TEXT,
                        activity_type TEXT,
                        description TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (username) REFERENCES users (username))''')
        
        conn.commit()

def encrypt_data(data):
    if data:
        return cipher_suite.encrypt(data.encode()).decode()
    return None

def decrypt_data(encrypted_data):
    if encrypted_data:
        try:
            return cipher_suite.decrypt(encrypted_data.encode()).decode()
        except:
            return None
    return None

def log_activity(username, activity_type, description):
    try:
        encrypted_username = find_encrypted_username(username)
        encrypted_description = encrypt_data(description)  # Encriptar la descripción
        if encrypted_username:
            with get_db_connection() as conn:
                c = conn.cursor()
                c.execute("INSERT INTO user_activity (username, activity_type, description) VALUES (?, ?, ?)",
                         (encrypted_username, activity_type, encrypted_description))
                conn.commit()
    except Exception as e:
        print(f"Error logging activity: {e}")

def generate_digital_signature():
    timestamp = str(int(time.time()))
    random_part = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
    return f"MIL-{timestamp[-6:]}-{random_part}"

def find_encrypted_username(session_username):
    try:
        with get_db_connection() as conn:
            c = conn.cursor()
            c.execute("SELECT username FROM users")
            users = c.fetchall()
            
            for user in users:
                try:
                    stored_username = decrypt_data(user[0])
                    if stored_username == session_username:
                        return user[0]
                except:
                    continue
        return None
    except Exception as e:
        print(f"Error finding encrypted username: {e}")
        return None

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        role = request.form['role']
        admin_key = request.form.get('admin_key', '')
        
        # Validar contraseñas
        if password != confirm_password:
            flash('Las contraseñas no coinciden.', 'danger')
            return redirect(url_for('register'))
        
        # Validar rol
        if role not in ['user', 'admin']:
            flash('Rol no válido. Selecciona "Usuario" o "Administrador".', 'danger')
            return redirect(url_for('register'))
        
        # Verificar clave de administrador si se seleccionó rol admin
        if role == 'admin' and admin_key != 'admin_secret':  # Placeholder: cambiar en producción
            flash('Clave de administrador incorrecta.', 'danger')
            return redirect(url_for('register'))
        
        encrypted_username = encrypt_data(username)
        encrypted_password = encrypt_data(password)
        encrypted_role = encrypt_data(role)
        
        try:
            with get_db_connection() as conn:
                c = conn.cursor()
                c.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)", 
                         (encrypted_username, encrypted_password, encrypted_role))
                conn.commit()
                log_activity(username, 'register', f'Usuario {username} registrado con rol {role}')
                flash('Usuario registrado exitosamente. Por favor inicia sesión.', 'success')
                return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('El nombre de usuario ya existe. Por favor elige otro.', 'danger')
        except Exception as e:
            flash(f'Error al registrar usuario: {str(e)}', 'danger')
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        try:
            with get_db_connection() as conn:
                c = conn.cursor()
                c.execute("SELECT username, password, role FROM users")
                users = c.fetchall()
            
            for user in users:
                stored_username = decrypt_data(user[0])
                stored_password = decrypt_data(user[1])
                stored_role = decrypt_data(user[2])
                
                if stored_username == username and stored_password == password:
                    session['username'] = username
                    session['role'] = stored_role
                    log_activity(username, 'login', f'Usuario {username} inició sesión')
                    flash('Inicio de sesión exitoso.', 'success')
                    return redirect(url_for('dashboard'))
            
            flash('Credenciales incorrectas. Por favor intenta de nuevo.', 'danger')
        except Exception as e:
            flash(f'Error al iniciar sesión: {str(e)}', 'danger')
    
    return render_template('login.html')

@app.route('/dashboard')
def dashboard():
    if 'username' not in session:
        return redirect(url_for('login'))
    return render_template('dashboard.html', username=session['username'], role=session['role'])

@app.route('/admin/users', methods=['GET'])
def admin_users():
    if 'username' not in session or session.get('role') != 'admin':
        return jsonify({'success': False, 'message': 'No autorizado'}), 401
    
    try:
        with get_db_connection() as conn:
            c = conn.cursor()
            c.execute("SELECT username, role FROM users")
            users = c.fetchall()
        
        decrypted_users = []
        for user in users:
            decrypted_users.append({
                'username': decrypt_data(user[0]),
                'role': decrypt_data(user[1])
            })
        
        return jsonify({'success': True, 'users': decrypted_users})
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error: {str(e)}'}), 500
@app.route('/admin/activity_log')
def admin_activity_log():
    if 'username' not in session or session.get('role') != 'admin':
        return jsonify({'success': False, 'message': 'No autorizado'}), 401
    
    try:
        with get_db_connection() as conn:
            c = conn.cursor()
            c.execute("SELECT username, activity_type, description, created_at FROM user_activity ORDER BY created_at DESC")
            activities_db = c.fetchall()
            print(f"Actividades encontradas en DB: {activities_db}")  # Depuración
        
        if not activities_db:
            flash('No se encontraron actividades registradas.', 'info')
            return render_template('activity_log.html', username=session['username'], role=session.get('role'), activities=[])
        
        activities = []
        for activity in activities_db:
            try:
                decrypted_activity = {
                    'username': decrypt_data(activity[0]),
                    'activity_type': decrypt_data(activity[1]) if activity[1] else activity[1],  # Handle potential encryption,
                    'description': decrypt_data(activity[2]),
                    'created_at': activity[3]
                }
                activities.append(decrypted_activity)
                print(f"Actividad desencriptada: {decrypted_activity}")  # Depuración
            except Exception as e:
                print(f"Error al desencriptar actividad {activity}: {e}")  # Depuración
        
        if not activities:
            flash('No se pudieron desencriptar las actividades.', 'warning')
        
        return render_template('activity_log.html', username=session['username'], role=session.get('role'), activities=activities)
        
    except Exception as e:
        flash(f'Error al cargar el historial: {str(e)}', 'error')
        print(f"Error en admin_activity_log: {e}")  # Depuración
        return redirect(url_for('dashboard'))

@app.route('/edit_military_data/<int:record_id>')
def edit_military_data(record_id):
    if 'username' not in session:
        return redirect(url_for('login'))
    
    try:
        encrypted_session_username = find_encrypted_username(session['username'])
        if not encrypted_session_username:
            flash('Usuario no encontrado', 'error')
            return redirect(url_for('dashboard'))
        
        with get_db_connection() as conn:
            c = conn.cursor()
            if session.get('role') == 'admin':
                # Para admins, no filtrar por username
                c.execute("SELECT * FROM military_data WHERE id=?", (record_id,))
            else:
                # Para usuarios normales, filtrar por username
                c.execute("SELECT * FROM military_data WHERE id=? AND username=?", 
                         (record_id, encrypted_session_username))
            data = c.fetchone()
        
        if data:
            # Desencriptar datos para el formulario
            decrypted_data = {
                'id': data[0],
                'full_name': decrypt_data(data[2]),
                'military_id': decrypt_data(data[3]),
                'rank': decrypt_data(data[4]),
                'unit': decrypt_data(data[5]),
                'visit_area': decrypt_data(data[6]),
                'purpose': decrypt_data(data[7]),
                'entry_datetime': decrypt_data(data[8]),
                'digital_signature': decrypt_data(data[9]),
                'photo_data': decrypt_data(data[10]) if data[10] else None
            }
            return render_template('edit_military_data.html', data=decrypted_data)
        else:
            flash('Registro no encontrado o no tienes permiso para editarlo', 'error')
            return redirect(url_for('military_records'))
            
    except Exception as e:
        flash(f'Error al cargar datos: {str(e)}', 'error')
        return redirect(url_for('military_records'))

@app.route('/update_military_data/<int:record_id>', methods=['POST'])
def update_military_data(record_id):
    if 'username' not in session:
        return jsonify({'success': False, 'message': 'No autorizado'}), 401
    
    try:
        military_data = {
            'full_name': request.form.get('full_name', ''),
            'military_id': request.form.get('military_id', ''),
            'rank': request.form.get('rank', ''),
            'unit': request.form.get('unit', ''),
            'visit_area': request.form.get('visit_area', ''),
            'purpose': request.form.get('purpose', ''),
            'entry_datetime': request.form.get('entry_datetime', ''),
            'digital_signature': request.form.get('digital_signature', '')
        }
        
        photo_data = None
        if 'photo' in request.files:
            photo = request.files['photo']
            if photo and photo.filename:
                try:
                    photo_content = photo.read()
                    photo_data = base64.b64encode(photo_content).decode('utf-8')
                except Exception as e:
                    print(f"Error procesando foto: {e}")
        
        encrypted_session_username = find_encrypted_username(session['username'])
        if not encrypted_session_username:
            return jsonify({'success': False, 'message': 'Usuario no encontrado'}), 404
        
        encrypted_data = {}
        for key, value in military_data.items():
            if value:
                encrypted_data[key] = encrypt_data(value)
        
        with get_db_connection() as conn:
            c = conn.cursor()
            
            if session.get('role') == 'admin':
                # Para admins, no filtrar por username
                c.execute("SELECT id FROM military_data WHERE id=?", (record_id,))
            else:
                # Para usuarios normales, filtrar por username
                c.execute("SELECT id FROM military_data WHERE id=? AND username=?", 
                         (record_id, encrypted_session_username))
            existing = c.fetchone()
            
            if not existing:
                return jsonify({'success': False, 'message': 'Registro no encontrado o no tienes permiso'}), 404
            
            if photo_data:
                encrypted_photo = encrypt_data(photo_data)
                c.execute('''UPDATE military_data SET 
                            full_name=?, military_id=?, rank_position=?, unit=?, visit_area=?, 
                            purpose=?, entry_datetime=?, digital_signature=?, photo_data=?
                            WHERE id=?''',
                         (encrypted_data.get('full_name'), encrypted_data.get('military_id'), 
                          encrypted_data.get('rank'), encrypted_data.get('unit'), 
                          encrypted_data.get('visit_area'), encrypted_data.get('purpose'),
                          encrypted_data.get('entry_datetime'), encrypted_data.get('digital_signature'),
                          encrypted_photo, record_id))
            else:
                c.execute('''UPDATE military_data SET 
                            full_name=?, military_id=?, rank_position=?, unit=?, visit_area=?, 
                            purpose=?, entry_datetime=?, digital_signature=?
                            WHERE id=?''',
                         (encrypted_data.get('full_name'), encrypted_data.get('military_id'), 
                          encrypted_data.get('rank'), encrypted_data.get('unit'), 
                          encrypted_data.get('visit_area'), encrypted_data.get('purpose'),
                          encrypted_data.get('entry_datetime'), encrypted_data.get('digital_signature'),
                          record_id))
            
            if session.get('role') != 'admin':
                # Para usuarios normales, añadir filtro por username
                # Nota: Ya se verificó en la consulta anterior, pero para seguridad
                c.execute("SELECT 1 FROM military_data WHERE id=? AND username=?", (record_id, encrypted_session_username))
                if not c.fetchone():
                    return jsonify({'success': False, 'message': 'No tienes permiso para actualizar este registro'}), 403
            
            conn.commit()
        
        return jsonify({'success': True, 'message': 'Datos actualizados exitosamente'})
        
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error: {str(e)}'}), 500

        
@app.route('/capture_military_data', methods=['POST'])
def capture_military_data():
    if 'username' not in session:
        return jsonify({'success': False, 'message': 'No autorizado'}), 401
    
    try:
        military_data = {
            'full_name': request.form.get('full_name', ''),
            'military_id': request.form.get('military_id', ''),
            'rank': request.form.get('rank', ''),
            'unit': request.form.get('unit', ''),
            'visit_area': request.form.get('visit_area', ''),
            'purpose': request.form.get('purpose', ''),
            'entry_datetime': request.form.get('entry_datetime', ''),
            'digital_signature': request.form.get('digital_signature', '') or generate_digital_signature()
        }
        
        photo_data = None
        if 'photo' in request.files:
            photo = request.files['photo']
            if photo and photo.filename:
                try:
                    photo_content = photo.read()
                    photo_data = base64.b64encode(photo_content).decode('utf-8')
                except Exception as e:
                    print(f"Error procesando foto: {e}")
        
        encrypted_session_username = find_encrypted_username(session['username'])
        if not encrypted_session_username:
            return jsonify({'success': False, 'message': 'Usuario no encontrado'}), 404
        
        encrypted_data = {}
        for key, value in military_data.items():
            if value:
                encrypted_data[key] = encrypt_data(value)
        
        if photo_data:
            encrypted_data['photo_data'] = encrypt_data(photo_data)
        
        with get_db_connection() as conn:
            c = conn.cursor()
            c.execute('''INSERT INTO military_data 
                        (username, full_name, military_id, rank_position, unit, visit_area, 
                         purpose, entry_datetime, digital_signature, photo_data) 
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                     (encrypted_session_username, encrypted_data.get('full_name'), 
                      encrypted_data.get('military_id'), encrypted_data.get('rank'), 
                      encrypted_data.get('unit'), encrypted_data.get('visit_area'),
                      encrypted_data.get('purpose'), encrypted_data.get('entry_datetime'),
                      encrypted_data.get('digital_signature'), encrypted_data.get('photo_data')))
            conn.commit()
            
            log_activity(session['username'], 'capture_military_data', 
                        f'Capturó nuevos datos militares (Firma: {military_data["digital_signature"]})')
        
        return jsonify({'success': True, 'message': 'Datos militares guardados exitosamente'})
        
    except sqlite3.OperationalError as e:
        return jsonify({'success': False, 'message': f'Error de base de datos: {str(e)}'}), 500
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error del servidor: {str(e)}'}), 500

@app.route('/view_military_data')
def view_military_data():
    if 'username' not in session:
        return redirect(url_for('login'))
    
    try:
        encrypted_session_username = find_encrypted_username(session['username'])
        if not encrypted_session_username:
            flash('Usuario no encontrado', 'error')
            return redirect(url_for('dashboard'))
        
        with get_db_connection() as conn:
            c = conn.cursor()
            c.execute("SELECT * FROM military_data WHERE username=? ORDER BY created_at DESC", 
                     (encrypted_session_username,))
            data = c.fetchone()
        
        if data:
            decrypted_data = {
                'id': data[0],
                'full_name': decrypt_data(data[2]),
                'military_id': decrypt_data(data[3]),
                'rank': decrypt_data(data[4]),
                'unit': decrypt_data(data[5]),
                'visit_area': decrypt_data(data[6]),
                'purpose': decrypt_data(data[7]),
                'entry_datetime': decrypt_data(data[8]),
                'digital_signature': decrypt_data(data[9]),
                'photo_data': decrypt_data(data[10]) if data[10] else None,
                'created_at': data[11]
            }
            return render_template('view_military_data.html', data=decrypted_data)
        else:
            flash('No hay datos militares guardados.', 'warning')
            return redirect(url_for('dashboard'))
            
    except Exception as e:
        flash(f'Error al cargar datos: {str(e)}', 'error')
        return redirect(url_for('dashboard'))

@app.route('/capture_data', methods=['GET', 'POST'])
def capture_data():
    if 'username' not in session:
        return redirect(url_for('login'))
    
    if request.method == 'POST':
        try:
            personal_data = {
                'name': request.form['name'],
                'surname': request.form['surname'],
                'id_number': request.form['id_number'],
                'phone': request.form['phone'],
                'city': request.form['city'],
                'address': request.form['address'],
                'neighborhood': request.form['neighborhood'],
                'gender': request.form['gender'],
                'age': request.form['age'],
                'email': request.form['email'],
                'profession': request.form['profession'],
                'experience': request.form['experience'],
                'education': request.form['education'],
                'skills': request.form['skills']
            }
            
            encrypted_session_username = find_encrypted_username(session['username'])
            if not encrypted_session_username:
                flash('Usuario no encontrado', 'error')
                return redirect(url_for('dashboard'))
            
            encrypted_data = {key: encrypt_data(value) for key, value in personal_data.items()}
            
            with get_db_connection() as conn:
                c = conn.cursor()
                
                c.execute("SELECT * FROM personal_data WHERE username=?", (encrypted_session_username,))
                existing_data = c.fetchone()
                
                if existing_data:
                    c.execute('''UPDATE personal_data SET 
                                name=?, surname=?, id_number=?, phone=?, city=?, address=?, 
                                neighborhood=?, gender=?, age=?, email=?, profession=?, 
                                experience=?, education=?, skills=? WHERE username=?''',
                             (*encrypted_data.values(), encrypted_session_username))
                else:
                    c.execute('''INSERT INTO personal_data 
                                (username, name, surname, id_number, phone, city, address, neighborhood, 
                                 gender, age, email, profession, experience, education, skills) 
                                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                             (encrypted_session_username, *encrypted_data.values()))
                conn.commit()
                
                log_activity(session['username'], 'capture_personal_data', 
                            f'Capturó o actualizó datos personales')
            
            flash('Datos guardados exitosamente.', 'success')
            return redirect(url_for('view_data'))
            
        except Exception as e:
            flash(f'Error al guardar datos: {str(e)}', 'error')
    
    return render_template('capture_data.html')

@app.route('/view_data')
def view_data():
    if 'username' not in session:
        return redirect(url_for('login'))
    
    try:
        encrypted_session_username = find_encrypted_username(session['username'])
        if not encrypted_session_username:
            flash('Usuario no encontrado', 'error')
            return redirect(url_for('dashboard'))
        
        with get_db_connection() as conn:
            c = conn.cursor()
            c.execute("SELECT * FROM personal_data WHERE username=?", (encrypted_session_username,))
            data = c.fetchone()
        
        if data:
            decrypted_data = {
                'name': decrypt_data(data[2]),
                'surname': decrypt_data(data[3]),
                'id_number': decrypt_data(data[4]),
                'phone': decrypt_data(data[5]),
                'city': decrypt_data(data[6]),
                'address': decrypt_data(data[7]),
                'neighborhood': decrypt_data(data[8]),
                'gender': decrypt_data(data[9]),
                'age': decrypt_data(data[10]),
                'email': decrypt_data(data[11]),
                'profession': decrypt_data(data[12]),
                'experience': decrypt_data(data[13]),
                'education': decrypt_data(data[14]),
                'skills': decrypt_data(data[15])
            }
            return render_template('view_data.html', data=decrypted_data)
        else:
            flash('No hay datos guardados.', 'warning')
            return redirect(url_for('capture_data'))
            
    except Exception as e:
        flash(f'Error al cargar datos: {str(e)}', 'error')
        return redirect(url_for('dashboard'))

@app.route('/delete_military_data/<int:record_id>', methods=['DELETE'])
def delete_military_data(record_id):
    if 'username' not in session:
        return jsonify({'success': False, 'message': 'No autorizado'}), 401
    
    try:
        encrypted_session_username = find_encrypted_username(session['username'])
        if not encrypted_session_username:
            return jsonify({'success': False, 'message': 'Usuario no encontrado'}), 404
        
        with get_db_connection() as conn:
            c = conn.cursor()
            
            if session.get('role') == 'admin':
                # Para admins, no filtrar por username
                c.execute("SELECT id FROM military_data WHERE id=?", (record_id,))
            else:
                # Para usuarios normales, filtrar por username
                c.execute("SELECT id FROM military_data WHERE id=? AND username=?", 
                         (record_id, encrypted_session_username))
            existing = c.fetchone()
            
            if not existing:
                return jsonify({'success': False, 'message': 'Registro no encontrado o no tienes permiso'}), 404
            
            c.execute("DELETE FROM military_data WHERE id=?", (record_id,))
            conn.commit()
            
            if c.rowcount > 0:
                return jsonify({'success': True, 'message': 'Expediente eliminado exitosamente'})
            else:
                return jsonify({'success': False, 'message': 'No se pudo eliminar el registro'}), 404
                
    except Exception as e:
        return jsonify({'success': False, 'message': f'Error: {str(e)}'}), 500

@app.route('/military_records')
def military_records():
    if 'username' not in session:
        return redirect(url_for('login'))
    
    try:
        encrypted_session_username = find_encrypted_username(session['username'])
        if not encrypted_session_username:
            flash('Usuario no encontrado', 'error')
            return redirect(url_for('dashboard'))
        
        with get_db_connection() as conn:
            c = conn.cursor()
            if session.get('role') == 'admin':
                c.execute("SELECT * FROM military_data ORDER BY created_at DESC")
            else:
                c.execute("SELECT * FROM military_data WHERE username=? ORDER BY created_at DESC", 
                         (encrypted_session_username,))
            all_data = c.fetchall()
        
        if all_data:
            decrypted_records = []
            is_admin = session.get('role') == 'admin'
            for data in all_data:
                decrypted_record = {
                    'id': data[0],
                    'full_name': decrypt_data(data[2]),
                    'military_id': decrypt_data(data[3]),
                    'rank': decrypt_data(data[4]),
                    'unit': decrypt_data(data[5]),
                    'visit_area': decrypt_data(data[6]),
                    'purpose': decrypt_data(data[7]),
                    'entry_datetime': decrypt_data(data[8]),
                    'digital_signature': decrypt_data(data[9]),
                    'photo_data': decrypt_data(data[10]) if data[10] else None,
                    'created_at': data[11]
                }
                if is_admin:
                    decrypted_record['owner_username'] = decrypt_data(data[1])
                decrypted_records.append(decrypted_record)
            
            return render_template('military_records.html', records=decrypted_records, is_admin=is_admin)
        else:
            flash('No hay hojas de vida militares registradas.', 'warning')
            return render_template('military_records.html', records=[], is_admin=False)
            
    except Exception as e:
        flash(f'Error al cargar las hojas de vida: {str(e)}', 'error')
        return redirect(url_for('dashboard'))

@app.route('/api/military_data/<record_id>')
def get_military_data_json(record_id):
    if 'username' not in session:
        return jsonify({'success': False, 'message': 'No autorizado'}), 401
    
    try:
        encrypted_session_username = find_encrypted_username(session['username'])
        if not encrypted_session_username:
            return jsonify({'success': False, 'message': 'Usuario no encontrado'}), 404
        
        with get_db_connection() as conn:
            c = conn.cursor()
            c.execute("SELECT * FROM military_data WHERE id=? AND username=?", 
                     (record_id, encrypted_session_username))
            data = c.fetchone()
        
        if data:
            decrypted_data = {
                'id': data[0],
                'full_name': decrypt_data(data[2]),
                'military_id': decrypt_data(data[3]),
                'rank': decrypt_data(data[4]),
                'unit': decrypt_data(data[5]),
                'visit_area': decrypt_data(data[6]),
                'purpose': decrypt_data(data[7]),
                'entry_datetime': decrypt_data(data[8]),
                'digital_signature': decrypt_data(data[9]),
                'photo_data': decrypt_data(data[10]) if data[10] else None,
                'created_at': data[11]
            }
            return jsonify({'success': True, 'data': decrypted_data})
        else:
            return jsonify({'success': False, 'message': 'Registro no encontrado'}), 404
            
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/logout')
def logout():
    if 'username' in session:
        log_activity(session['username'], 'logout', f'Usuario {session["username"]} cerró sesión')
    session.pop('username', None)
    session.pop('role', None)
    flash('Has cerrado sesión exitosamente.', 'info')
    return redirect(url_for('index'))

if __name__ == '__main__':
    init_db()
    app.run(debug=True)