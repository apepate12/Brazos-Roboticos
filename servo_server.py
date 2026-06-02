import socket
import time
import threading

try:
    import smbus2
    I2C_ADDR = 0x2D
    bus = smbus2.SMBus(1)
    print("I2C iniciado correctamente")
except Exception as e:
    print(f"I2C no disponible: {e}")
    print("Usando modo simulado (no movera servos)")
    class DummyBus:
        def write_byte_data(self, a, b, c): pass
    bus = DummyBus()

# ── OLED 2.42" I2C ─────────────────────────────────────────
oled = None
try:
    from luma.core.interface.serial import i2c as luma_i2c
    from luma.core.render import canvas
    from luma.oled.device import ssd1309
    from PIL import ImageDraw

    oled_serial = luma_i2c(port=1, address=0x3C)

    oled = ssd1309(oled_serial)
    print("OLED 2.42\" detectado correctamente")
except Exception as e:
    print(f"OLED no disponible: {e} - continuando sin display")

hand_state = {
    'left': ['c', 'c', 'c', 'c', 'c'],
    'right': ['c', 'c', 'c', 'c', 'c'],
}
_oled_lock = threading.Lock()

def draw_hand_shape(draw, cx, cy, fingers, mirror):
    """
    Dibuja una mano estilizada y detallada en alta definición para la OLED.
    cx, cy: Centro de la muñeca/base de la palma (aprox 32 y 96 para x, 55 para y)
    """
    # Ajustamos cy a la base inferior de la pantalla para dar más espacio a los dedos
    base_y = 52 
    
    # ── 1. DIBUJAR LA PALMA (Polígono estilizado) ──
    # Definimos los puntos de la palma según si es mano izquierda o derecha
    if not mirror:
        palm_points = [(cx-14, base_y), (cx-12, base_y-18), (cx+12, base_y-20), (cx+12, base_y)]
    else:
        palm_points = [(cx-12, base_y), (cx-12, base_y-20), (cx+12, base_y-18), (cx+14, base_y)]
        
    draw.polygon(palm_points, fill=255)

    # ── 2. CONFIGURACIÓN DE LOS 4 DEDOS (Índice a Meñique) ──
    # [índice, medio, anular, meñique]
    if not mirror:
        x_offsets = [-8, -2, 4, 9]  # De izquierda a derecha
    else:
        x_offsets = [8, 2, -4, -9]  # Espejado para la derecha

    # Longitudes máximas de los dedos abiertos (en píxeles)
    finger_lengths = [18, 22, 20, 15] 
    # Grosores de los dedos
    finger_widths = [3, 3, 3, 2]

    for i, xo in enumerate(x_offsets):
        is_open = fingers[i + 1] == 'o'
        fx = cx + xo
        fy_start = base_y - 19  # Donde nace el dedo en la palma
        
        if is_open:
            fy_end = fy_start - finger_lengths[i]  # Dedo estirado hacia arriba
        else:
            fy_end = fy_start - 4  # Dedo doblado (un pequeño muñón)

        # Dibujamos el dedo como una línea sólida y limpia
        draw.line([(fx, fy_start), (fx, fy_end)], fill=255, width=finger_widths[i])
        # Ponemos una punta redondeada estéticamente agradable
        draw.ellipse([fx - int(finger_widths[i]/2), fy_end - 1, fx + int(finger_widths[i]/2), fy_end + 1], fill=255)

    # ── 3. DIBUJAR EL PULGAR (Angulado) ──
    is_open = fingers[0] == 'o'
    thumb_x_start = cx - 11 if not mirror else cx + 11
    thumb_y_start = base_y - 10

    if is_open:
        # Pulgar extendido hacia afuera en diagonal
        thumb_x_end = cx - 20 if not mirror else cx + 20
        thumb_y_end = thumb_y_start - 10
    else:
        # Pulgar contraído hacia la palma
        thumb_x_end = cx - 13 if not mirror else cx + 13
        thumb_y_end = thumb_y_start - 3

    draw.line([(thumb_x_start, thumb_y_start), (thumb_x_end, thumb_y_end)], fill=255, width=3)
    draw.ellipse([thumb_x_end - 1, thumb_y_end - 1, thumb_x_end + 1, thumb_y_end + 1], fill=255)
def update_oled():
    if oled is None:
        return
    with _oled_lock:
        try:
            with canvas(oled) as draw:
                draw_hand_shape(draw, 32, 31, hand_state['left'], False)
                draw_hand_shape(draw, 96, 31, hand_state['right'], True)
        except Exception as e:
            print(f"Error actualizando OLED: {e}")

def servo_write(canal, grados):
    try:
        grados = max(0, min(180, int(grados)))
        bus.write_byte_data(I2C_ADDR, canal, grados)
        time.sleep(0.005)
    except Exception as e:
        print(f"Error servo canal {canal}: {e}")

NIVELES = {
    'menique': [180, 0],
    'anular':  [180, 0],
    'medio':   [180, 0],
    'indice':  [180, 0],
    'pulgar':  [180, 0],
}

CANALES = {
    'menique': 3, 'anular': 4, 'medio': 5,
    'indice': 6, 'pulgar': 7,
}

def inv(g):
    return 180 - g

def mano_abierta():
    try:
        for d in CANALES:
            g = NIVELES[d][0]
            if d == 'menique':
                g = inv(g)
            servo_write(CANALES[d], g)
        servo_write(8, 90)
        print("Mano abierta")
        hand_state['left'] = ['o', 'o', 'o', 'o', 'o']
        hand_state['right'] = ['o', 'o', 'o', 'o', 'o']
        update_oled()
    except Exception as e:
        print(f"Error en mano_abierta: {e}")

def process_msg(msg):
    global hand_state
    if msg == "INIT":
        mano_abierta()
        return "OK"
    elif msg == "PING":
        return "OK"
    elif msg.startswith("FINGER"):
        try:
            parts = msg.split()
            for part in parts[1:]:
                if part.startswith("L:"):
                    hand_state['left'] = list(part[2:])
                elif part.startswith("R:"):
                    hand_state['right'] = list(part[2:])
            update_oled()
            return "OK"
        except:
            return "ERR"
    else:
        try:
            canal, grados = msg.split(",")
            servo_write(int(canal), int(grados))
            return "OK"
        except:
            return "ERR"

HOST = '0.0.0.0'
PORT = 5000

server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
server.bind((HOST, PORT))
server.listen(1)
server.settimeout(1)

print(f"Servo + OLED Server en Puerto {PORT}")
print("Esperando conexiones...")

try:
    update_oled()
    while True:
        try:
            conn, addr = server.accept()
            print(f"Conectado: {addr}")
            conn.settimeout(None)
            try:
                while True:
                    data = conn.recv(1024)
                    if not data:
                        break
                    msg = data.decode().strip()
                    print(f"Recibido: {msg}")
                    resp = process_msg(msg)
                    conn.send((resp + "\n").encode())
            except ConnectionResetError:
                pass
            except Exception as e:
                print(f"Error en conexion: {e}")
            finally:
                try:
                    conn.close()
                except:
                    pass
                print(f"Desconectado: {addr}")
        except socket.timeout:
            continue
        except Exception as e:
            print(f"Error general: {e}")
except KeyboardInterrupt:
    print("Apagando...")
finally:
    try:
        server.close()
    except:
        pass
