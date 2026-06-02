import socket

class ServoControlRemoto:
    def __init__(self, ip, port=5000):
        self.ip = ip
        self.port = port
        self.conn = None

    def conectar(self):
        self.conn = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.conn.settimeout(5)
        self.conn.connect((self.ip, self.port))
        return True

    def enviar(self, msg):
        if not self.conn:
            raise ConnectionError("No conectado")
        self.conn.send((msg + "\n").encode())
        resp = self.conn.recv(1024).decode().strip()
        return resp

    def servo_write(self, canal, grados):
        return self.enviar(f"{canal},{grados}")

    def init(self):
        return self.enviar("INIT")

    def send_fingers(self, left, right):
        return self.enviar(f"FINGER L:{left} R:{right}")

    def ping(self):
        try:
            return self.enviar("PING") == "OK"
        except:
            return False

    def cerrar(self):
        if self.conn:
            self.conn.close()
            self.conn = None
