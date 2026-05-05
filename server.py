import eventlet
eventlet.monkey_patch()

import os
from flask import Flask, request, session
from flask_socketio import SocketIO, emit, join_room, leave_room
from flask_cors import CORS
from datetime import datetime

app = Flask(__name__)
app.config['SECRET_KEY'] = 'palladium-cloud-server-2024'
CORS(app, resources={r"/*": {"origins": "*"}})
socketio = SocketIO(app, cors_allowed_origins="*", async_mode='eventlet',
                     ping_timeout=60, ping_interval=25)

online_users = {}
chat_rooms = {'general': []}

@app.route('/')
def index():
    return {
        'status': 'online',
        'name': 'Palladium Cloud Server',
        'users': len(online_users)
    }

@socketio.on('connect')
def handle_connect():
    emit('server_message', {'type': 'system', 'content': 'Подключено к Palladium Cloud'})

@socketio.on('login')
def handle_login(data):
    username = data.get('username', 'Гость')
    online_users[request.sid] = {
        'username': username,
        'status': 'online',
        'joined': datetime.now().isoformat()
    }
    join_room('general')
    if username not in chat_rooms.get('general', []):
        chat_rooms.setdefault('general', []).append(username)
    session['username'] = username
    
    emit('update_users', get_users_list(), broadcast=True)
    emit('new_message', {
        'type': 'system',
        'content': f'{username} вошёл в Palladium',
        'timestamp': datetime.now().isoformat()
    }, broadcast=True)

@socketio.on('disconnect')
def handle_disconnect():
    user_data = online_users.pop(request.sid, None)
    if user_data:
        username = user_data['username']
        for room in chat_rooms.values():
            if username in room:
                room.remove(username)
        emit('update_users', get_users_list(), broadcast=True)
        emit('new_message', {
            'type': 'system',
            'content': f'{username} вышел',
            'timestamp': datetime.now().isoformat()
        }, broadcast=True)

@socketio.on('send_message')
def handle_message(data):
    username = online_users.get(request.sid, {}).get('username', 'Аноним')
    msg = {
        'sender': username,
        'content': data.get('content', ''),
        'type': data.get('type', 'message'),
        'timestamp': datetime.now().isoformat()
    }
    emit('new_message', msg, broadcast=True)

@socketio.on('status_change')
def handle_status_change(data):
    if request.sid in online_users:
        online_users[request.sid]['status'] = data.get('status', 'online')
        emit('update_users', get_users_list(), broadcast=True)

@socketio.on('game_invite')
def handle_game_invite(data):
    from_user = online_users.get(request.sid, {}).get('username')
    to_user = data.get('to')
    game = data.get('game')
    for sid, user_data in online_users.items():
        if user_data['username'] == to_user:
            emit('game_invite', {
                'from': from_user,
                'game': game,
                'message': f'{from_user} приглашает вас в {game}'
            }, room=sid)
            break

@socketio.on('call_start')
def handle_call_start(data):
    caller = online_users.get(request.sid, {}).get('username')
    target = data.get('target')
    call_type = data.get('type', 'video')
    for sid, user_data in online_users.items():
        if user_data['username'] == target:
            emit('incoming_call', {
                'from': caller,
                'type': call_type
            }, room=sid)
            break

def get_users_list():
    return [{'username': v['username'], 'status': v['status']} for v in online_users.values()]

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 10000))
    print(f'Palladium Cloud Server на порту {port}')
    socketio.run(app, host='0.0.0.0', port=port, debug=False)