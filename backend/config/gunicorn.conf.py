# Solo constantes: el entorno lo lee únicamente config/env.py
bind = "0.0.0.0:8000"

# Síncrono y de un hilo: la guarda de descodificación de fotos solo vale así
worker_class = "sync"
threads = 1
# Tres descodificaciones de 40 MP a la vez caben en el límite de memoria del contenedor
workers = 3

timeout = 60
graceful_timeout = 30

# Un trabajador que acumula memoria tras una descodificación grande se renueva
max_requests = 500
max_requests_jitter = 50

# El latido en memoria evita que un disco lento bloquee a un trabajador
worker_tmp_dir = "/dev/shm"

# El usuario de la aplicación no tiene dónde crear el socket de control
control_socket_disable = True

# La línea de petición lleva la búsqueda del usuario: no se registra
accesslog = None
errorlog = "-"
loglevel = "warning"
