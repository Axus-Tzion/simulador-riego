# app.py
from flask import Flask, request, jsonify, send_file, send_from_directory
import threading, time, random, io
import pandas as pd
from datetime import datetime

app = Flask(__name__, static_folder='static', static_url_path='')

# Estado global simulado
estado = {
    "humedad": 50,
    "riego": False,
    "umbral": 40,
    "manual": False,  # si True, el usuario ha tomado control manual del riego
    "logs": []
}

lock = threading.Lock()

# Simulación automática (cambia humedad gradualmente)
def simulador_loop():
    while True:
        with lock:
            # si no está en modo manual, la humedad cambia aleatoriamente
            if not estado["manual"]:
                # pequeña variación aleatoria
                cambio = random.uniform(-2.5, 2.5)
                estado["humedad"] = max(0, min(100, estado["humedad"] + cambio))

                # lógica simple: si humedad < umbral => riego ON
                estado["riego"] = estado["humedad"] < estado["umbral"]
            else:
                # si está manual: si riego encendido, humedad sube lentamente
                if estado["riego"]:
                    estado["humedad"] = max(0, min(100, estado["humedad"] + random.uniform(1.0, 3.0)))
                else:
                    estado["humedad"] = max(0, min(100, estado["humedad"] + random.uniform(-1.5, 0.5)))

            # registrar log
            estado["logs"].append({
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "humedad": round(estado["humedad"], 2),
                "riego": estado["riego"]
            })
            # mantener logs en memoria limitados
            if len(estado["logs"]) > 1000:
                estado["logs"].pop(0)
        time.sleep(3)  # cada 3 segundos

# iniciar hilo simulador
t = threading.Thread(target=simulador_loop, daemon=True)
t.start()

# -----------------------
# Endpoints API
# -----------------------

@app.get('/')
def index():
    # sirve la interfaz estática
    return send_from_directory('static', 'index.html')

@app.get('/data')
def get_data():
    with lock:
        return jsonify({
            "humedad": round(estado["humedad"], 2),
            "estado": "Encendido" if estado["riego"] else "Apagado",
            "umbral": estado["umbral"],
            "manual": estado["manual"]
        })

@app.post('/simulador')
def set_simulator():
    # recibir humedad simulada desde UI
    cuerpo = request.get_json()
    if not cuerpo or "humedad" not in cuerpo:
        return jsonify({"error":"Falta campo humedad"}), 400
    with lock:
        estado["humedad"] = max(0, min(100, float(cuerpo["humedad"])))
        # al establecer manualmente humedad, no cambiamos modo manual:
        # lo dejamos para que el usuario decida si activa manual
    return jsonify({"ok": True})

@app.post('/riego')
def toggle_riego():
    # alterna control manual del riego
    with lock:
        estado["manual"] = True
        estado["riego"] = not estado["riego"]
    return jsonify({"riego": estado["riego"], "manual": estado["manual"]})

@app.post('/riego/manual')  # endpoint para desactivar el modo manual y volver al automático
def liberar_manual():
    with lock:
        estado["manual"] = False
    return jsonify({"manual": estado["manual"]})

@app.get('/logs')
def ver_logs():
    with lock:
        return jsonify(list(reversed(estado["logs"])))  # show newest first

@app.get('/excel')
def descargar_excel():
    with lock:
        df = pd.DataFrame(estado["logs"])
    buffer = io.BytesIO()
    # usamos engine por seguridad, pandas instalará openpyxl en requirements
    df.to_excel(buffer, index=False)
    buffer.seek(0)
    return send_file(buffer, download_name="historial_riego.xlsx", as_attachment=True, mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

@app.get('/config')
def get_config():
    with lock:
        return jsonify({"umbral": estado["umbral"], "manual": estado["manual"]})

@app.post('/config')
def set_config():
    cuerpo = request.get_json()
    if not cuerpo or "umbral" not in cuerpo:
        return jsonify({"error":"Falta campo umbral"}), 400
    with lock:
        estado["umbral"] = int(cuerpo["umbral"])
    return jsonify({"ok": True, "umbral": estado["umbral"]})

# arranque
if __name__ == '__main__':
    import os
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port)

