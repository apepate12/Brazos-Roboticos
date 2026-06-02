import time
import threading
import json
from flask import Flask, render_template, Response, jsonify, request
from servo_cliente import ServoControlRemoto

app = Flask(__name__)

PI_IP = '192.168.0.101'

# Map from HTML lastAngles index (0-9) to servo channel
# HTML order: [thumb, index, middle, ring, pinky]
# Original mapping had thumb↔pinky swapped; fixed by swapping indices 0↔4 and 5↔9
CANAL_MAP = [7, 4, 5, 6, 3, 13, 10, 11, 12, 9]
# HTML sends open=180, closed=0 for ALL fingers, but servos differ:
#   thumb/pinky: 180=open, 0=closed → pass-through
#   index/middle/ring: 0=open, 180=closed → need 180-angle
INVERT_180 = {1, 2, 3, 5, 6, 7, 8}

pi = None

def send_angles_to_pi(angles):
    if not pi:
        return False
    try:
        for i, angle in enumerate(angles):
            angle = max(0, min(180, int(angle)))
            if i in INVERT_180:
                angle = 180 - angle
            pi.servo_write(CANAL_MAP[i], angle)
        left  = ''.join('o' if a == 180 else 'c' for a in angles[:5])
        right = ''.join('o' if a == 180 else 'c' for a in angles[5:10])
        pi.send_fingers(left, right)
        return True
    except Exception as e:
        print(f"Error enviando a Pi: {e}")
        return False

# ── Routes ──
@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/servos', methods=['POST'])
def api_servos():
    data = request.get_json()
    if not data or 'angles' not in data:
        return jsonify({'ok': False, 'error': 'Formato invalido'}), 400
    angles = data['angles']
    if len(angles) != 10:
        return jsonify({'ok': False, 'error': 'Se requieren 10 angulos'}), 400
    ok = send_angles_to_pi(angles)
    return jsonify({'ok': ok})

@app.route('/api/ping')
def api_ping():
    con = pi.ping() if pi else False
    return jsonify({'conectado': con})

@app.route('/api/mano-abierta')
def api_mano_abierta():
    open_angles = [180, 180, 180, 180, 180, 180, 180, 180, 180, 180]
    send_angles_to_pi(open_angles)
    return jsonify({'ok': True})


if __name__ == '__main__':
    pi = ServoControlRemoto(PI_IP)
    try:
        pi.conectar()
        print("Conectado a Raspberry Pi")
        pi.enviar("INIT")
    except Exception as e:
        print(f"Sin conexion a Pi ({e}) - modo offline")
        class DummyPi:
            def servo_write(self, c, g): pass
            def send_fingers(self, l, r): pass
            def ping(self): return True
            def conectar(self): return True
            def enviar(self, m): return "OK"
            def cerrar(self): pass
        pi = DummyPi()

    app.run(host='0.0.0.0', port=5000, debug=False, threaded=True)
