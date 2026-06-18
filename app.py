from flask import Flask, render_template, request, send_from_directory, redirect, url_for, session
from werkzeug.security import generate_password_hash, check_password_hash
import boto3
import os
import json
import time

ALLOWED_EXTENSIONS = ['mp3', 'wav']

login_attempts = {}
blocked_users={}

app = Flask(__name__)
app.secret_key = 'rizzcloudsecret'

s3 = boto3.client(
    's3',
    aws_access_key_id=os.environ.get(""),
    aws_secret_access_key=os.environ.get(""),
    region_name='ap-south-1'
)

@app.route('/', methods=['GET', 'POST'])
def home():

    if request.method == 'POST':
        username = request.form['username']
        if username not in login_attempts:
            login_attempts[username] = 0

        if username in blocked_users:
            if time.time() - blocked_users[username]<30:
                return render_template(
                    'index.html',
                    error="Too many failed login attempts. Try again after 30 seconds."
                )
            else:
                login_attempts[username] = 0
                del blocked_users[username]

        password = request.form['password']

        with open('users.json', 'r') as file:
            users = json.load(file)

        if username in users and check_password_hash(users[username], password):
            session['user'] = username
            login_attempts[username]= 0
            return redirect( url_for('dashboard'))
        else:
            login_attempts[username]+= 1

            if login_attempts[username] >= 3:
                blocked_users[username] = time.time()
                
            return render_template(
                'index.html',
                error="Invalid Username or Password"
            )
    
    return render_template('index.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        hashed_password = generate_password_hash(password)

        with open('users.json', 'r') as file:
            users = json.load(file)

        users[username] = hashed_password

        with open('users.json', 'w') as file:
            json.dump(users, file)

        return redirect( url_for('home'))
    return render_template('signup.html')

@app.route('/dashboard', methods=['GET', 'POST'])
def dashboard():
    message = ""

    files = os.listdir('uploads')

    total_songs=len(files)


    if 'user' not in session:
        return redirect(url_for('home'))

    if request.method == 'POST':

        music_file = request.files['music_file']
        
        if music_file.filename =="":
            message = "Please select a music file"

           
            return render_template(
                'dashboard.html',
                files=files,
                username=session['user'],
                message=message, total_songs=total_songs
            )
        
        file_extension = music_file.filename.split('.')[-1].lower()

        if file_extension not in ALLOWED_EXTENSIONS:
            message = "Only MP3 and WAV files are allowed"

            return render_template(
                'dashboard.html',
                files=files,
                username=session['user'],
                message=message,
                total_songs=total_songs
            )

        music_file.save('uploads/'+ music_file.filename)

        s3.upload_file(
            'uploads/'+ music_file.filename,
            'rizzcloud-music-vault-rishi',
            music_file.filename
        )
        message = "Music uploaded successfully!"
    files = os.listdir('uploads')
    return render_template('dashboard.html', files=files, username=session['user'], message=message, total_songs=total_songs)

@app.route('/uploads/<filename>')
def uploaded_file(filename):
    return send_from_directory('uploads', filename)

@app.route('/logout')
def logout():
    session.pop('user', None)
    return redirect(url_for('home'))

@app.route('/delete/<filename>')
def delete_file(filename):

    os.remove('uploads/'+ filename)

    return redirect( url_for('dashboard'))

if __name__ == '__main__':
    app.run(debug=True)