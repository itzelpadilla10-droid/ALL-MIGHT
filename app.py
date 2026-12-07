
import pyodbc
import os
import secrets
import hashlib
import smtplib
import ssl

from datetime import datetime, date, timedelta
from email.message import EmailMessage

from flask import Flask, render_template, request, redirect, url_for, session
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv


ruta_env = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    ".env"
)

load_dotenv(dotenv_path=ruta_env, override=True)

app = Flask(__name__)

app.secret_key = os.getenv("SECRET_KEY")

# ==========================================
# CONEXIÓN A AZURE SQL SERVER
# ==========================================

conexion_bd = (
    "DRIVER={ODBC Driver 18 for SQL Server};"
    f"SERVER=tcp:{os.getenv('AZURE_SQL_SERVER')},1433;"
    f"DATABASE={os.getenv('AZURE_SQL_DATABASE')};"
    f"UID={os.getenv('AZURE_SQL_USER')};"
    f"PWD={os.getenv('AZURE_SQL_PASSWORD')};"
    "Encrypt=yes;"
    "TrustServerCertificate=no;"
    "Connection Timeout=30;"
)


# ==========================================
# CONFIGURACIÓN DE CORREO ALL MIGHT
# ==========================================

GMAIL_USER = os.getenv("GMAIL_USER")
GMAIL_APP_PASSWORD = os.getenv("GMAIL_APP_PASSWORD")

SMTP_SERVER = "smtp.gmail.com"
SMTP_PORT = 465


# ==========================================
# ENVIAR CORREO DE RECUPERACIÓN

# ==========================================
# ENVIAR CORREO DE RECUPERACIÓN
# ==========================================

def enviar_correo_recuperacion(destinatario, enlace):

    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        raise ValueError(
            "Faltan las credenciales de Gmail en el archivo .env"
        )

    mensaje = EmailMessage()

    mensaje["Subject"] = "Recuperación de contraseña | ALL MIGHT"
    mensaje["From"] = GMAIL_USER
    mensaje["To"] = destinatario

    mensaje.set_content(f"""
¡Hola!

Recibimos una solicitud para cambiar la contraseña de tu cuenta de ALL MIGHT.

Para crear una contraseña nueva, ingresa al siguiente enlace:

{enlace}

Este enlace estará disponible durante 30 minutos y solamente puede utilizarse una vez.

Si no solicitaste este cambio, puedes ignorar este correo.

¡Gracias por formar parte de ALL MIGHT!
""")

    contexto = ssl.create_default_context()

    servidor = smtplib.SMTP_SSL(
        SMTP_SERVER,
        465,
        context=contexto,
        timeout=30
    )

    try:

        servidor.login(
            GMAIL_USER,
            GMAIL_APP_PASSWORD
        )

        servidor.send_message(mensaje)

        
    finally:

        try:
            servidor.quit()

        except (smtplib.SMTPServerDisconnected, OSError):
            servidor.close()


# ==========================================
# CONFIGURACIÓN DE FLASK
# ==========================================

app.secret_key = "ALL_MIGHT_CLAVE_SECRETA_2026"

def requiere_admin():

    if "id_usuario" not in session:
        return redirect(url_for("login"))

    if session.get("rol") != "Administrador":
        return redirect(url_for("inicio"))

    return None


@app.before_request
def requerir_sesion():

    rutas_publicas = [
        "login",
        "registro",
        "static",
        "recuperar_contrasena",
        "restablecer_contrasena"
    ]

    if request.endpoint in rutas_publicas:
        return

    if "id_usuario" not in session:
        return redirect(url_for("login"))



# ==========================================
# CONEXIÓN A AZURE SQL SERVER
# ==========================================

conexion_bd = (
    "DRIVER={ODBC Driver 18 for SQL Server};"
    f"SERVER=tcp:{os.getenv('AZURE_SQL_SERVER')},1433;"
    f"DATABASE={os.getenv('AZURE_SQL_DATABASE')};"
    f"UID={os.getenv('AZURE_SQL_USER')};"
    f"PWD={os.getenv('AZURE_SQL_PASSWORD')};"
    "Encrypt=yes;"
    "TrustServerCertificate=no;"
    "Connection Timeout=30;"
)


@app.route("/")
def inicio():

    try:
        conexion = pyodbc.connect(conexion_bd)
        cursor = conexion.cursor()

        # CONTAR DONANTES
        cursor.execute("SELECT COUNT(*) FROM Donantes")
        donantes = cursor.fetchone()[0]

        # CONTAR LOTES CON EXISTENCIAS
        cursor.execute("SELECT COUNT(*) FROM Lotes WHERE Existencia > 0")
        inventario = cursor.fetchone()[0]

        # CONTAR ORGANIZACIONES
        cursor.execute("SELECT COUNT(*) FROM Organizaciones")
        organizaciones = cursor.fetchone()[0]

        # CONTAR SOLICITUDES
        cursor.execute("SELECT COUNT(*) FROM Solicitudes")
        solicitudes = cursor.fetchone()[0]

        cursor.close()
        conexion.close()

        return render_template(
            "index.html",
            donantes=donantes,
            inventario=inventario,
            organizaciones=organizaciones,
            solicitudes=solicitudes
        )

    except Exception as error:
        return f"Error al conectar con SQL Server: {error}"





@app.route("/donantes")
def pagina_donantes():

    acceso = requiere_admin()

    if acceso:
        return acceso

    try:
        conexion = pyodbc.connect(conexion_bd)
        cursor = conexion.cursor()

        buscar = request.args.get("buscar", "").strip()

        cursor.execute("""
            SELECT IdDonante, Nombre, Correo
            FROM Donantes
            WHERE Nombre LIKE ? OR Correo LIKE ?
            ORDER BY IdDonante
        """, "%" + buscar + "%", "%" + buscar + "%")

        donantes = cursor.fetchall()

        cursor.close()
        conexion.close()

        return render_template(
            "donantes.html",
            donantes=donantes,
            buscar=buscar
        )

    except Exception as error:
        return f"Error al consultar donantes: {error}"




@app.route("/donante/<int:id_donante>")
def detalle_donante(id_donante):

    acceso = requiere_admin()

    if acceso:
        return acceso

    try:
        conexion = pyodbc.connect(conexion_bd)
        cursor = conexion.cursor()

        cursor.execute("""
            EXEC dbo.s_ConsultarDatosSensibles
                @Entidad = ?,
                @Id = ?
        """, "Donante", id_donante)

        datos = cursor.fetchone()

        cursor.close()
        conexion.close()

        if datos is None:
            return "Donante no encontrado."

        donante = {
            "id": datos[0],
            "nombre": datos[1],
            "identificador": datos[2]
        }

        return render_template(
            "detalle_donante.html",
            donante=donante
        )

    except Exception as error:
        return f"Error al consultar los datos del donante: {error}"









@app.route("/nuevo_donante", methods=["GET", "POST"])
def nuevo_donante():

    acceso = requiere_admin()

    if acceso:
        return acceso

    if request.method == "POST":

        nombre = request.form.get("nombre", "").strip()
        correo = request.form.get("correo", "").strip()
        identificador = request.form.get("identificador", "").strip()

        if identificador == "":
            identificador = None

        conexion = None

        try:
            conexion = pyodbc.connect(conexion_bd)
            cursor = conexion.cursor()

            cursor.execute("""
                SET NOCOUNT ON;

                DECLARE @Id INT;

                EXEC dbo.s_RegistrarDonante
                    @Nombre = ?,
                    @Correo = ?,
                    @IdentificadorFiscal = ?,
                    @IdDonante = @Id OUTPUT;

                SELECT @Id AS IdDonante;
            """, nombre, correo, identificador)

            while cursor.description is None:
                if not cursor.nextset():
                    raise Exception("No se recibió el ID del nuevo donante.")

            nuevo_id = cursor.fetchone()[0]

            conexion.commit()

            cursor.close()
            conexion.close()

            return redirect(url_for("pagina_donantes"))

        except Exception as error:

            if conexion is not None:
                conexion.rollback()
                conexion.close()

            return f"Error al registrar donante: {error}"

    return render_template("nuevo_donante.html")





@app.route("/alimentos")
def pagina_alimentos():

    try:
        conexion = pyodbc.connect(conexion_bd)
        cursor = conexion.cursor()

        cursor.execute("""
            SELECT IdAlimento, Nombre, Unidad
            FROM Alimentos
            ORDER BY IdAlimento
        """)

        alimentos = cursor.fetchall()

        cursor.close()
        conexion.close()

        return render_template(
            "alimentos.html",
            alimentos=alimentos
        )

    except Exception as error:
        return f"Error al consultar alimentos: {error}"





@app.route("/inventario")
def pagina_inventario():

    acceso = requiere_admin()

    if acceso:
        return acceso

    try:
        conexion = pyodbc.connect(conexion_bd)
        cursor = conexion.cursor()

        cursor.execute("""
            SELECT
                L.IdLote,
                A.Nombre,
                L.Recepcion,
                L.Caducidad,
                L.Existencia
            FROM Lotes L
            INNER JOIN Alimentos A
                ON L.IdAlimento = A.IdAlimento
            ORDER BY L.IdLote
        """)

        lotes = cursor.fetchall()

        cursor.close()
        conexion.close()

        fecha_actual = date.today()
        fecha_limite = fecha_actual + timedelta(days=30)

        return render_template(
            "inventario.html",
            lotes=lotes,
            fecha_actual=fecha_actual,
            fecha_limite=fecha_limite
        )

    except Exception as error:
        return f"Error al consultar inventario: {error}"





@app.route("/organizaciones")
def pagina_organizaciones():

    acceso = requiere_admin()

    if acceso:
        return acceso

    try:
        conexion = pyodbc.connect(conexion_bd)
        cursor = conexion.cursor()

        cursor.execute("""
            SELECT IdOrganizacion, Nombre, Zona
            FROM Organizaciones
            ORDER BY IdOrganizacion
        """)

        organizaciones = cursor.fetchall()

        cursor.close()
        conexion.close()

        return render_template(
            "organizaciones.html",
            organizaciones=organizaciones
        )

    except Exception as error:
        return f"Error al consultar organizaciones: {error}"






@app.route("/organizacion/<int:id_organizacion>")
def detalle_organizacion(id_organizacion):

    acceso = requiere_admin()

    if acceso:
        return acceso

    try:
        conexion = pyodbc.connect(conexion_bd)
        cursor = conexion.cursor()

        cursor.execute("""
            EXEC dbo.s_ConsultarDatosSensibles
                @Entidad = ?,
                @Id = ?
        """, "Organizacion", id_organizacion)

        while cursor.description is None:
            if not cursor.nextset():
                break

        datos = cursor.fetchone()

        cursor.close()
        conexion.close()

        if datos is None:
            return "Organización no encontrada."

        organizacion = {
            "id": datos[0],
            "nombre": datos[1],
            "documento": datos[2]
        }

        return render_template(
            "detalle_organizacion.html",
            organizacion=organizacion
        )

    except Exception as error:
        return f"Error al consultar los datos de la organización: {error}"






@app.route("/solicitudes")
def pagina_solicitudes():

    acceso = requiere_admin()

    if acceso:
        return acceso

    try:
        conexion = pyodbc.connect(conexion_bd)
        cursor = conexion.cursor()

        cursor.execute("""
            SELECT
                S.Folio,
                O.Nombre,
                S.Fecha,
                S.Estado
            FROM Solicitudes S
            INNER JOIN Organizaciones O
                ON S.IdOrganizacion = O.IdOrganizacion
            ORDER BY S.Folio
        """)

        solicitudes = cursor.fetchall()

        cursor.close()
        conexion.close()

        return render_template(
            "solicitudes.html",
            solicitudes=solicitudes
        )

    except Exception as error:
        return f"Error al consultar solicitudes: {error}"









@app.route("/surtir_solicitudes", methods=["GET", "POST"])
def pagina_surtir_solicitudes():

    acceso = requiere_admin()

    if acceso:
        return acceso

    conexion = None

    # Función para consultar solicitudes y sus alimentos
    def cargar_solicitudes(cursor):

        cursor.execute("""
            SELECT
                S.IdSolicitud,
                S.Folio,
                O.Nombre,
                S.Estado
            FROM Solicitudes S
            INNER JOIN Organizaciones O
                ON S.IdOrganizacion = O.IdOrganizacion
            WHERE S.Estado = 'Pendiente'
            ORDER BY S.Folio
        """)

        resultados = cursor.fetchall()

        solicitudes = []

        for solicitud in resultados:

            cursor.execute("""
                SELECT
                    A.Nombre AS NombreAlimento,
                    D.Cantidad,
                    A.Unidad
                FROM DetalleSolicitudes D
                INNER JOIN Alimentos A
                    ON D.IdAlimento = A.IdAlimento
                WHERE D.IdSolicitud = ?
            """, (solicitud.IdSolicitud,))

            detalles = cursor.fetchall()

            solicitudes.append({
                "IdSolicitud": solicitud.IdSolicitud,
                "Folio": solicitud.Folio,
                "Nombre": solicitud.Nombre,
                "Estado": solicitud.Estado,
                "Detalles": [
                    {
                        "NombreAlimento": detalle.NombreAlimento,
                        "Cantidad": detalle.Cantidad,
                        "Unidad": detalle.Unidad
                    }
                    for detalle in detalles
                ]
            })

        return solicitudes

    # Procesar el surtido
    if request.method == "POST":

        id_solicitud = request.form.get("id_solicitud")

        try:
            conexion = pyodbc.connect(conexion_bd)
            cursor = conexion.cursor()

            cursor.execute("""
                EXEC dbo.s_SurtirSolicitud
                    @IdSolicitud = ?
            """, (int(id_solicitud),))

            conexion.commit()

            cursor.close()
            conexion.close()
            conexion = None

            return render_template("exito_surtido.html")

        except Exception as error:

            if conexion is not None:
                conexion.rollback()
                conexion.close()
                conexion = None

            mensaje = str(error)

            try:
                conexion = pyodbc.connect(conexion_bd)
                cursor = conexion.cursor()

                solicitudes = cargar_solicitudes(cursor)

                cursor.close()
                conexion.close()
                conexion = None

            except Exception:
                solicitudes = []

            return render_template(
                "surtir_solicitudes.html",
                solicitudes=solicitudes,
                error=mensaje
            )

    # Consultar solicitudes pendientes
    try:
        conexion = pyodbc.connect(conexion_bd)
        cursor = conexion.cursor()

        solicitudes = cargar_solicitudes(cursor)

        cursor.close()
        conexion.close()
        conexion = None

        return render_template(
            "surtir_solicitudes.html",
            solicitudes=solicitudes
        )

    except Exception as error:

        if conexion is not None:
            conexion.close()

        return f"Error al consultar solicitudes: {error}"




@app.route("/vista_exito")
def vista_exito():

    acceso = requiere_admin()

    if acceso:
        return acceso

    return render_template("exito_surtido.html")






@app.route("/trazabilidad")
def pagina_trazabilidad():

    acceso = requiere_admin()

    if acceso:
        return acceso

    try:
        conexion = pyodbc.connect(conexion_bd)
        cursor = conexion.cursor()

        cursor.execute("""
            SELECT TOP 100
                IdAuditoria,
                Operacion,
                Fecha,
                Usuario,
                IdLote,
                ExistenciaAnterior,
                ExistenciaNueva,
                CaducidadAnterior,
                CaducidadNueva
            FROM AuditoriaDeLotes
            ORDER BY Fecha DESC
        """)

        auditoria_lotes = cursor.fetchall()

        cursor.execute("""
            SELECT TOP 100
                IdAuditoria,
                Operacion,
                Fecha,
                Usuario,
                IdSalida,
                CantidadAnterior,
                CantidadNueva
            FROM AuditoriaSalidasLote
            ORDER BY Fecha DESC
        """)

        auditoria_salidas = cursor.fetchall()

        cursor.execute("""
            SELECT TOP 100
                IdAuditoria,
                Operacion,
                Fecha,
                Usuario,
                IdSolicitud,
                EstadoAnterior,
                EstadoNuevo
            FROM AuditoriaSolicitudes
            ORDER BY Fecha DESC
        """)

        auditoria_solicitudes = cursor.fetchall()

        cursor.close()
        conexion.close()

        return render_template(
            "trazabilidad.html",
            auditoria_lotes=auditoria_lotes,
            auditoria_salidas=auditoria_salidas,
            auditoria_solicitudes=auditoria_solicitudes
        )

    except Exception as error:
        return f"Error al consultar la trazabilidad: {error}"





@app.route("/reportes")
def pagina_reportes():

    acceso = requiere_admin()

    if acceso:
        return acceso

    try:
        conexion = pyodbc.connect(conexion_bd)
        cursor = conexion.cursor()

        cursor.execute("SELECT COUNT(*) FROM Donantes")
        total_donantes = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM Organizaciones")
        total_organizaciones = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM Alimentos")
        total_alimentos = cursor.fetchone()[0]

        cursor.execute("""
            SELECT COUNT(*)
            FROM Lotes
            WHERE Existencia > 0
        """)
        lotes_disponibles = cursor.fetchone()[0]

        cursor.execute("""
            SELECT COUNT(*)
            FROM Solicitudes
            WHERE Estado = 'Confirmada'
        """)
        solicitudes_confirmadas = cursor.fetchone()[0]

        cursor.execute("""
            SELECT COUNT(*)
            FROM Solicitudes
            WHERE Estado = 'Pendiente'
        """)
        solicitudes_pendientes = cursor.fetchone()[0]

        cursor.close()
        conexion.close()

        return render_template(
            "reportes.html",
            total_donantes=total_donantes,
            total_organizaciones=total_organizaciones,
            total_alimentos=total_alimentos,
            lotes_disponibles=lotes_disponibles,
            solicitudes_confirmadas=solicitudes_confirmadas,
            solicitudes_pendientes=solicitudes_pendientes
        )

    except Exception as error:
        return f"Error al generar los reportes: {error}"

@app.route("/registro", methods=["GET", "POST"])
def registro():

    if request.method == "POST":

        nombre = request.form["nombre"].strip()
        correo = request.form["correo"].strip().lower()
        password = request.form["password"]
        confirmar_password = request.form["confirmar_password"]

        if password != confirmar_password:
            return render_template(
                "registro.html",
                error="Las contraseñas no coinciden."
            )

        if len(password) < 8:
            return render_template(
                "registro.html",
                error="La contraseña debe tener al menos 8 caracteres."
            )

        try:
            conexion = pyodbc.connect(conexion_bd)
            cursor = conexion.cursor()

            cursor.execute(
                "SELECT COUNT(*) FROM Usuarios WHERE Correo = ?",
                correo
            )

            existe = cursor.fetchone()[0]

            if existe > 0:
                cursor.close()
                conexion.close()

                return render_template(
                    "registro.html",
                    error="Este correo ya tiene una cuenta registrada."
                )

            password_hash = generate_password_hash(password)

            cursor.execute("""
                INSERT INTO Usuarios
                (Nombre, Correo, PasswordHash, Rol)
                VALUES (?, ?, ?, 'Usuario')
            """, nombre, correo, password_hash)

            conexion.commit()

            cursor.close()
            conexion.close()

            return render_template(
                "login.html",
                mensaje="¡Tu cuenta fue creada correctamente! Ya puedes iniciar sesión."
            )

        except Exception as error:
            return f"Error al registrar la cuenta: {error}"

    return render_template("registro.html")


# ==========================================
# RECUPERAR CONTRASEÑA
# ==========================================



@app.route("/recuperar_contrasena", methods=["GET", "POST"])
def recuperar_contrasena():

    mensaje = None
    conexion = None
    cursor = None

    if request.method == "POST":

        correo = request.form.get("correo", "").strip().lower()

        print("\n========== INICIO DE RECUPERACIÓN ==========")
        print("CORREO INGRESADO:", correo)

        try:
            conexion = pyodbc.connect(conexion_bd)
            cursor = conexion.cursor()

            cursor.execute("""
                SELECT IdUsuario
                FROM Usuarios
                WHERE Correo = ?
                AND Activo = 1
            """, (correo,))

            usuario = cursor.fetchone()

            print("USUARIO ENCONTRADO:", usuario)

            if usuario:

                print("ENTRÓ AL BLOQUE DE ENVÍO")

                token = secrets.token_urlsafe(32)

                token_hash = hashlib.sha256(
                    token.encode()
                ).hexdigest()

                fecha_expiracion = datetime.now() + timedelta(minutes=30)

                cursor.execute("""
                    INSERT INTO RecuperacionContrasenas
                    (IdUsuario, TokenHash, FechaExpiracion)
                    VALUES (?, ?, ?)
                """, (
                    usuario[0],
                    token_hash,
                    fecha_expiracion
                ))

                conexion.commit()

                enlace = url_for(
                    "restablecer_contrasena",
                    token=token,
                    _external=True
                )

                print("TOKEN GENERADO CORRECTAMENTE")
                print("INTENTANDO ENVIAR CORREO...")

                try:
                    enviar_correo_recuperacion(correo, enlace)

                    print("====================================")
                    print("CORREO DE RECUPERACIÓN ENVIADO")
                    print("DESTINATARIO:", correo)
                    print("ENLACE:", enlace)
                    print("====================================")

                except Exception as error_correo:

                    print("====================================")
                    print("ERROR AL ENVIAR CORREO:")
                    print(repr(error_correo))
                    print("====================================")

            else:
                print("NO SE ENCONTRÓ UNA CUENTA ACTIVA CON ESE CORREO")

            cursor.close()
            cursor = None

            conexion.close()
            conexion = None

            mensaje = (
                "Si el correo está registrado, recibirás "
                "un enlace para recuperar tu contraseña."
            )

        except Exception as error:

            if cursor is not None:
                cursor.close()

            if conexion is not None:
                conexion.rollback()
                conexion.close()

            print("ERROR EN RECUPERACIÓN:")
            print(repr(error))

            mensaje = (
                "No fue posible procesar la solicitud. "
                "Inténtalo nuevamente."
            )

        print("========== FIN DE RECUPERACIÓN ==========\n")

    return render_template(
        "recuperar_contrasena.html",
        mensaje=mensaje
    )



# ==========================================
# RESTABLECER CONTRASEÑA
# ==========================================

@app.route("/restablecer_contrasena/<token>", methods=["GET", "POST"])
def restablecer_contrasena(token):

    token_hash = hashlib.sha256(
        token.encode()
    ).hexdigest()

    conexion = None

    try:
        conexion = pyodbc.connect(conexion_bd)
        cursor = conexion.cursor()

        cursor.execute("""
            SELECT IdRecuperacion, IdUsuario
            FROM RecuperacionContrasenas
            WHERE TokenHash = ?
            AND Usado = 0
            AND FechaExpiracion > GETDATE()
        """, (token_hash,))

        recuperacion = cursor.fetchone()

        if recuperacion is None:

            cursor.close()
            conexion.close()

            return render_template(
                "restablecer_contrasena.html",
                token=token,
                error="El enlace no es válido o ya expiró."
            )

        if request.method == "POST":

            password = request.form.get("password", "")
            confirmar = request.form.get("confirmar", "")

            if len(password) < 8:

                cursor.close()
                conexion.close()

                return render_template(
                    "restablecer_contrasena.html",
                    token=token,
                    error="La contraseña debe tener al menos 8 caracteres."
                )

            if password != confirmar:

                cursor.close()
                conexion.close()

                return render_template(
                    "restablecer_contrasena.html",
                    token=token,
                    error="Las contraseñas no coinciden."
                )

            nuevo_hash = generate_password_hash(password)

            cursor.execute("""
                UPDATE Usuarios
                SET PasswordHash = ?
                WHERE IdUsuario = ?
            """, (nuevo_hash, recuperacion[1]))

            cursor.execute("""
                UPDATE RecuperacionContrasenas
                SET Usado = 1
                WHERE IdRecuperacion = ?
            """, (recuperacion[0],))

            conexion.commit()

            cursor.close()
            conexion.close()

            return render_template(
                "restablecer_contrasena.html",
                token=token,
                exito=True
            )

        cursor.close()
        conexion.close()

        return render_template(
            "restablecer_contrasena.html",
            token=token
        )

    except Exception as error:

        if conexion is not None:
            conexion.close()

        return f"Error al restablecer la contraseña: {error}"


@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        # Obtener los datos del formulario
        correo = (
            request.form.get("correo")
            or request.form.get("email")
            or ""
        ).strip().lower()

        password = (
            request.form.get("password")
            or request.form.get("contrasena")
            or ""
        )

        if not correo or not password:
            return render_template(
                "login.html",
                error="Ingresa tu correo y contraseña."
            )

        conexion = None

        try:
            conexion = pyodbc.connect(conexion_bd)
            cursor = conexion.cursor()

            cursor.execute("""
                SELECT
                    IdUsuario,
                    Nombre,
                    Correo,
                    PasswordHash,
                    Rol,
                    Activo
                FROM Usuarios
                WHERE LOWER(LTRIM(RTRIM(Correo))) = ?
            """, correo)

            usuario = cursor.fetchone()

            cursor.close()
            conexion.close()
            conexion = None

            if usuario is None:
                return render_template(
                    "login.html",
                    error="No se encontró una cuenta con ese correo."
                )

            if usuario[5] != True:
                return render_template(
                    "login.html",
                    error="Esta cuenta está desactivada."
                )

            if not check_password_hash(usuario[3], password):
                return render_template(
                    "login.html",
                    error="La contraseña es incorrecta."
                )

            session.clear()
            session["id_usuario"] = usuario[0]
            session["nombre"] = usuario[1]
            session["rol"] = usuario[4]

            return redirect(url_for("inicio"))

        except Exception as error:

            if conexion is not None:
                conexion.close()

            return f"Error al iniciar sesión: {error}"

    return render_template("login.html")



@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("login"))


@app.route("/mi_cuenta")
def mi_cuenta():

    try:
        conexion = pyodbc.connect(conexion_bd)
        cursor = conexion.cursor()

        cursor.execute("""
            SELECT Nombre, Correo, Rol, FechaRegistro
            FROM Usuarios
            WHERE IdUsuario = ?
        """, session["id_usuario"])

        usuario = cursor.fetchone()

        cursor.close()
        conexion.close()

        if usuario is None:
            return redirect(url_for("logout"))

        return render_template(
            "mi_cuenta.html",
            usuario=usuario
        )

    except Exception as error:
        return f"Error al consultar mi cuenta: {error}"


@app.route("/cambiar_password", methods=["GET", "POST"])
def cambiar_password():

    if request.method == "POST":

        password_actual = request.form["password_actual"]
        password_nueva = request.form["password_nueva"]
        confirmar_password = request.form["confirmar_password"]

        if len(password_nueva) < 8:
            return render_template(
                "cambiar_password.html",
                error="La nueva contraseña debe tener al menos 8 caracteres."
            )

        if password_nueva != confirmar_password:
            return render_template(
                "cambiar_password.html",
                error="Las nuevas contraseñas no coinciden."
            )

        try:
            conexion = pyodbc.connect(conexion_bd)
            cursor = conexion.cursor()

            cursor.execute("""
                SELECT PasswordHash
                FROM Usuarios
                WHERE IdUsuario = ?
            """, session["id_usuario"])

            usuario = cursor.fetchone()

            if usuario is None:
                cursor.close()
                conexion.close()

                return redirect(url_for("logout"))

            if not check_password_hash(usuario.PasswordHash, password_actual):
                cursor.close()
                conexion.close()

                return render_template(
                    "cambiar_password.html",
                    error="La contraseña actual es incorrecta."
                )

            password_hash = generate_password_hash(password_nueva)

            cursor.execute("""
                UPDATE Usuarios
                SET PasswordHash = ?
                WHERE IdUsuario = ?
            """, password_hash, session["id_usuario"])

            conexion.commit()

            cursor.close()
            conexion.close()

            return render_template(
                "cambiar_password.html",
                mensaje="¡Tu contraseña se actualizó correctamente!"
            )

        except Exception as error:
            return f"Error al cambiar la contraseña: {error}"

    return render_template("cambiar_password.html")


@app.route("/acerca")
def acerca():

    return render_template("acerca.html")


@app.route("/donar_alimentos", methods=["GET", "POST"])
def donar_alimentos():

    conexion = None

    try:
        conexion = pyodbc.connect(conexion_bd)
        cursor = conexion.cursor()

        cursor.execute("""
            SELECT A.IdAlimento, A.Nombre, A.Unidad
            FROM Alimentos A
            WHERE A.IdAlimento = (
                SELECT MIN(A2.IdAlimento)
                FROM Alimentos A2
                WHERE A2.Nombre = A.Nombre
                AND A2.Unidad = A.Unidad
            )
            ORDER BY A.Nombre
        """)

        alimentos = cursor.fetchall()

        if request.method == "POST":

            ids_alimentos = request.form.getlist("id_alimento")

            if not ids_alimentos:
                cursor.close()
                conexion.close()

                return render_template(
                    "donar_alimentos.html",
                    alimentos=alimentos,
                    error="Selecciona al menos un alimento."
                )

            detalles = []

            ids_validos = [str(alimento.IdAlimento) for alimento in alimentos]

            for id_alimento in ids_alimentos:

                if id_alimento not in ids_validos:
                    raise Exception("Se seleccionó un alimento no válido.")

                cantidad = int(
                    request.form.get("cantidad_" + id_alimento, "0")
                )

                caducidad = request.form.get(
                    "caducidad_" + id_alimento, ""
                )

                if cantidad <= 0:
                    raise Exception("Las cantidades deben ser mayores a cero.")

                if not caducidad:
                    raise Exception("Debes indicar la caducidad de cada alimento.")

                fecha_caducidad = date.fromisoformat(caducidad)

                if fecha_caducidad < date.today():
                    raise Exception("La fecha de caducidad no puede estar vencida.")

                detalles.append((
                    int(id_alimento),
                    cantidad,
                    fecha_caducidad
                ))

            cursor.execute("""
                INSERT INTO DonacionesUsuarios (IdUsuario)
                OUTPUT INSERTED.IdDonacion
                VALUES (?)
            """, session["id_usuario"])

            id_donacion = cursor.fetchone()[0]

            for detalle in detalles:

                cursor.execute("""
                    INSERT INTO DetalleDonacionesUsuarios
                    (IdDonacion, IdAlimento, Cantidad, Caducidad)
                    VALUES (?, ?, ?, ?)
                """,
                id_donacion,
                detalle[0],
                detalle[1],
                detalle[2])

            conexion.commit()

            session["mensaje_donacion"] = (
                "¡Tu propuesta de donación fue enviada correctamente!"
            )

            cursor.close()
            conexion.close()

            return redirect(url_for("donar_alimentos"))

        cursor.close()
        conexion.close()

        mensaje = session.pop("mensaje_donacion", None)

        return render_template(
            "donar_alimentos.html",
            alimentos=alimentos,
            mensaje=mensaje
        )

    except Exception as error:

        if conexion is not None:
            conexion.rollback()
            conexion.close()

        return f"Error al registrar la propuesta de donación: {error}"


@app.route("/donaciones_usuarios")
def pagina_donaciones_usuarios():

    acceso = requiere_admin()

    if acceso:
        return acceso

    conexion = None

    try:
        conexion = pyodbc.connect(conexion_bd)
        cursor = conexion.cursor()

        cursor.execute("""
            SELECT
                D.IdDonacion,
                U.Nombre,
                U.Correo,
                D.Fecha,
                D.Estado,
                A.Nombre,
                A.Unidad,
                DD.Cantidad,
                DD.Caducidad
            FROM DonacionesUsuarios D
            INNER JOIN Usuarios U
                ON D.IdUsuario = U.IdUsuario
            INNER JOIN DetalleDonacionesUsuarios DD
                ON D.IdDonacion = DD.IdDonacion
            INNER JOIN Alimentos A
                ON DD.IdAlimento = A.IdAlimento
            ORDER BY D.Fecha DESC, D.IdDonacion
        """)

        donaciones = cursor.fetchall()

        cursor.close()
        conexion.close()

        return render_template(
            "donaciones_usuarios.html",
            donaciones=donaciones
        )

    except Exception as error:

        if conexion is not None:
            conexion.close()

        return f"Error al consultar las propuestas de donación: {error}"


@app.route("/aprobar_donacion/<int:id_donacion>", methods=["POST"])
def aprobar_donacion(id_donacion):

    acceso = requiere_admin()

    if acceso:
        return acceso

    conexion = None

    try:
        conexion = pyodbc.connect(conexion_bd)
        cursor = conexion.cursor()

        # Verificar que la propuesta siga pendiente
        cursor.execute("""
            UPDATE DonacionesUsuarios
            SET Estado = 'Aprobada'
            WHERE IdDonacion = ?
            AND Estado = 'Pendiente'
        """, id_donacion)

        if cursor.rowcount != 1:
            conexion.rollback()
            cursor.close()
            conexion.close()

            return "Esta propuesta ya fue revisada o no existe."

        # Obtener los datos del usuario
        cursor.execute("""
            SELECT U.IdUsuario, U.Nombre, U.Correo
            FROM DonacionesUsuarios D
            INNER JOIN Usuarios U
                ON D.IdUsuario = U.IdUsuario
            WHERE D.IdDonacion = ?
        """, id_donacion)

        usuario = cursor.fetchone()

        if usuario is None:
            raise Exception("No se encontró al usuario de la donación.")

        # Buscar si el usuario ya está registrado como donante
        cursor.execute("""
            SELECT IdDonante
            FROM Donantes
            WHERE Correo = ?
        """, usuario.Correo)

        donante = cursor.fetchone()

        # Si no existe, registrarlo como donante
        if donante is None:

            cursor.execute("""
                INSERT INTO Donantes (Nombre, Correo)
                OUTPUT INSERTED.IdDonante
                VALUES (?, ?)
            """, usuario.Nombre, usuario.Correo)

            id_donante = cursor.fetchone()[0]

        else:
            id_donante = donante.IdDonante

        # Obtener los alimentos de la propuesta
        cursor.execute("""
            SELECT IdAlimento, Cantidad, Caducidad
            FROM DetalleDonacionesUsuarios
            WHERE IdDonacion = ?
        """, id_donacion)

        detalles = cursor.fetchall()

        if not detalles:
            raise Exception("La propuesta no contiene alimentos.")

        # Registrar cada alimento como un nuevo lote
        for detalle in detalles:

            cursor.execute("""
                INSERT INTO Lotes
                (IdDonante, IdAlimento, Recepcion, Caducidad, Existencia)
                VALUES (?, ?, ?, ?, ?)
            """,
            id_donante,
            detalle.IdAlimento,
            date.today(),
            detalle.Caducidad,
            detalle.Cantidad)

        conexion.commit()

        cursor.close()
        conexion.close()

        session["mensaje_donaciones"] = (
            "¡Donación aprobada! Los alimentos se agregaron al inventario."
        )

        return redirect(url_for("pagina_donaciones_usuarios"))

    except Exception as error:

        if conexion is not None:
            conexion.rollback()
            conexion.close()

        return f"Error al aprobar la donación: {error}"


@app.route("/rechazar_donacion/<int:id_donacion>", methods=["POST"])
def rechazar_donacion(id_donacion):

    acceso = requiere_admin()

    if acceso:
        return acceso

    conexion = None

    try:
        conexion = pyodbc.connect(conexion_bd)
        cursor = conexion.cursor()

        cursor.execute("""
            UPDATE DonacionesUsuarios
            SET Estado = 'Rechazada'
            WHERE IdDonacion = ?
            AND Estado = 'Pendiente'
        """, id_donacion)

        if cursor.rowcount != 1:
            conexion.rollback()
            cursor.close()
            conexion.close()

            return "Esta propuesta ya fue revisada o no existe."

        conexion.commit()

        cursor.close()
        conexion.close()

        session["mensaje_donaciones"] = (
            "La propuesta de donación fue rechazada."
        )

        return redirect(url_for("pagina_donaciones_usuarios"))

    except Exception as error:

        if conexion is not None:
            conexion.rollback()
            conexion.close()

        return f"Error al rechazar la donación: {error}"


@app.route("/mis_movimientos")
def mis_movimientos():

    conexion = None

    try:
        conexion = pyodbc.connect(conexion_bd)
        cursor = conexion.cursor()

        # Consultar las donaciones del usuario
        cursor.execute("""
            SELECT
                D.IdDonacion,
                D.Fecha,
                D.Estado,
                A.Nombre,
                A.Unidad,
                DD.Cantidad,
                DD.Caducidad
            FROM DonacionesUsuarios D
            LEFT JOIN DetalleDonacionesUsuarios DD
                ON D.IdDonacion = DD.IdDonacion
            LEFT JOIN Alimentos A
                ON DD.IdAlimento = A.IdAlimento
            WHERE D.IdUsuario = ?
            ORDER BY D.Fecha DESC
        """, session["id_usuario"])

        donaciones = cursor.fetchall()

        # Consultar las solicitudes del usuario
        cursor.execute("""
            SELECT
                S.IdSolicitudUsuario,
                S.Fecha,
                S.Estado,
                A.Nombre,
                A.Unidad,
                DS.Cantidad
            FROM SolicitudesUsuarios S
            LEFT JOIN DetalleSolicitudesUsuarios DS
                ON S.IdSolicitudUsuario = DS.IdSolicitudUsuario
            LEFT JOIN Alimentos A
                ON DS.IdAlimento = A.IdAlimento
            WHERE S.IdUsuario = ?
            ORDER BY S.Fecha DESC
        """, session["id_usuario"])

        solicitudes = cursor.fetchall()

        cursor.close()
        conexion.close()

        return render_template(
            "mis_movimientos.html",
            donaciones=donaciones,
            solicitudes=solicitudes
        )

    except Exception as error:

        if conexion is not None:
            conexion.close()

        return f"Error al consultar tus movimientos: {error}"


@app.route("/solicitar_alimentos", methods=["GET", "POST"])
def solicitar_alimentos():

    conexion = None

    try:
        conexion = pyodbc.connect(conexion_bd)
        cursor = conexion.cursor()

        # Consultar alimentos únicos y sus existencias disponibles
        cursor.execute("""
            SELECT
                A.IdAlimento,
                A.Nombre,
                A.Unidad,
                (
                    SELECT SUM(L.Existencia)
                    FROM Lotes L
                    INNER JOIN Alimentos A2
                        ON L.IdAlimento = A2.IdAlimento
                    WHERE A2.Nombre = A.Nombre
                    AND A2.Unidad = A.Unidad
                ) AS Existencia
            FROM Alimentos A
            WHERE A.IdAlimento = (
                SELECT MIN(A3.IdAlimento)
                FROM Alimentos A3
                WHERE A3.Nombre = A.Nombre
                AND A3.Unidad = A.Unidad
            )
            ORDER BY A.Nombre
        """)

        alimentos = cursor.fetchall()

        if request.method == "POST":

            ids_alimentos = request.form.getlist("id_alimento")

            if not ids_alimentos:
                cursor.close()
                conexion.close()

                return render_template(
                    "solicitar_alimentos.html",
                    alimentos=alimentos,
                    error="Selecciona al menos un alimento."
                )

            existencias = {
                str(alimento.IdAlimento): int(alimento.Existencia or 0)
                for alimento in alimentos
            }

            detalles = []

            for id_alimento in ids_alimentos:

                if id_alimento not in existencias:
                    raise Exception("Se seleccionó un alimento no válido.")

                cantidad = int(
                    request.form.get("cantidad_" + id_alimento, "0")
                )

                disponible = existencias[id_alimento]

                if cantidad <= 0:
                    raise Exception("Las cantidades deben ser mayores a cero.")

                if cantidad > disponible:
                    raise Exception(
                        "No hay existencias suficientes para uno de los alimentos."
                    )

                detalles.append((
                    int(id_alimento),
                    cantidad
                ))

            # Crear la solicitud del usuario
            cursor.execute("""
                INSERT INTO SolicitudesUsuarios (IdUsuario)
                OUTPUT INSERTED.IdSolicitudUsuario
                VALUES (?)
            """, session["id_usuario"])

            id_solicitud = cursor.fetchone()[0]

            # Registrar cada alimento solicitado
            for detalle in detalles:

                cursor.execute("""
                    INSERT INTO DetalleSolicitudesUsuarios
                    (IdSolicitudUsuario, IdAlimento, Cantidad)
                    VALUES (?, ?, ?)
                """,
                id_solicitud,
                detalle[0],
                detalle[1])

            conexion.commit()

            session["mensaje_solicitud"] = (
                "¡Tu solicitud de alimentos fue enviada correctamente!"
            )

            cursor.close()
            conexion.close()

            return redirect(url_for("solicitar_alimentos"))

        cursor.close()
        conexion.close()

        mensaje = session.pop("mensaje_solicitud", None)

        return render_template(
            "solicitar_alimentos.html",
            alimentos=alimentos,
            mensaje=mensaje
        )

    except Exception as error:

        if conexion is not None:
            conexion.rollback()
            conexion.close()

        return f"Error al registrar la solicitud: {error}"


@app.route("/solicitudes_usuarios")
def pagina_solicitudes_usuarios():

    

    acceso = requiere_admin()
    if acceso:
        return acceso

    conexion = None

    try:
        conexion = pyodbc.connect(conexion_bd)
        cursor = conexion.cursor()

        cursor.execute("""
            SELECT
                S.IdSolicitudUsuario,
                U.Nombre,
                U.Correo,
                S.Fecha,
                S.Estado,
                A.Nombre,
                A.Unidad,
                DS.Cantidad
            FROM SolicitudesUsuarios S
            INNER JOIN Usuarios U
                ON S.IdUsuario = U.IdUsuario
            INNER JOIN DetalleSolicitudesUsuarios DS
                ON S.IdSolicitudUsuario = DS.IdSolicitudUsuario
            INNER JOIN Alimentos A
                ON DS.IdAlimento = A.IdAlimento
            ORDER BY S.Fecha DESC, S.IdSolicitudUsuario
        """)

        solicitudes = cursor.fetchall()

        cursor.close()
        conexion.close()

        return render_template(
            "solicitudes_usuarios.html",
            solicitudes=solicitudes
        )

    except Exception as error:

        if conexion is not None:
            conexion.close()

        return f"Error al consultar las solicitudes: {error}"


@app.route("/aprobar_solicitud_usuario/<int:id_solicitud>", methods=["POST"])
def aprobar_solicitud_usuario(id_solicitud):

    acceso = requiere_admin()
    if acceso:
        return acceso

    conexion = None

    try:
        conexion = pyodbc.connect(conexion_bd)
        cursor = conexion.cursor()

        # Consultar los alimentos de la solicitud
        cursor.execute("""
            SELECT IdDetalleSolicitudUsuario, IdAlimento, Cantidad
            FROM DetalleSolicitudesUsuarios
            WHERE IdSolicitudUsuario = ?
        """, id_solicitud)

        detalles = cursor.fetchall()

        if not detalles:
            raise Exception("La solicitud no tiene alimentos registrados.")

        # Verificar que la solicitud siga pendiente
        cursor.execute("""
            SELECT Estado
            FROM SolicitudesUsuarios
            WHERE IdSolicitudUsuario = ?
        """, id_solicitud)

        solicitud = cursor.fetchone()

        if solicitud is None or solicitud.Estado != "Pendiente":
            raise Exception("La solicitud ya fue atendida o no existe.")

        # Descontar los alimentos de los lotes disponibles
        for detalle in detalles:

            cantidad_restante = detalle.Cantidad

            cursor.execute("""
                SELECT IdLote, Existencia
                FROM Lotes
                WHERE IdAlimento = ?
                AND Caducidad >= CAST(GETDATE() AS DATE)
                AND Existencia > 0
                ORDER BY Caducidad ASC, Recepcion ASC
            """, detalle.IdAlimento)

            lotes = cursor.fetchall()

            for lote in lotes:

                if cantidad_restante <= 0:
                    break

                cantidad_salida = min(
                    cantidad_restante,
                    lote.Existencia
                )

                cursor.execute("""
                    UPDATE Lotes
                    SET Existencia = Existencia - ?
                    WHERE IdLote = ?
                """, cantidad_salida, lote.IdLote)

                cursor.execute("""
                    INSERT INTO SalidasLoteUsuarios
                    (IdDetalleSolicitudUsuario, IdLote, Cantidad)
                    VALUES (?, ?, ?)
                """,
                detalle.IdDetalleSolicitudUsuario,
                lote.IdLote,
                cantidad_salida)

                cantidad_restante -= cantidad_salida

            if cantidad_restante > 0:
                raise Exception(
                    "No hay existencias suficientes para aprobar esta solicitud."
                )

        # Cambiar el estado de la solicitud
        cursor.execute("""
            UPDATE SolicitudesUsuarios
            SET Estado = 'Aprobada'
            WHERE IdSolicitudUsuario = ?
        """, id_solicitud)

        conexion.commit()

        cursor.close()
        conexion.close()

        return redirect(url_for("pagina_solicitudes_usuarios"))

    except Exception as error:

        if conexion is not None:
            conexion.rollback()
            conexion.close()

        return f"No se pudo aprobar la solicitud: {error}"


@app.route("/rechazar_solicitud_usuario/<int:id_solicitud>", methods=["POST"])
def rechazar_solicitud_usuario(id_solicitud):


    acceso = requiere_admin()
    if acceso:
        return acceso

    conexion = None

    try:
        conexion = pyodbc.connect(conexion_bd)
        cursor = conexion.cursor()

        cursor.execute("""
            UPDATE SolicitudesUsuarios
            SET Estado = 'Rechazada'
            WHERE IdSolicitudUsuario = ?
            AND Estado = 'Pendiente'
        """, id_solicitud)

        if cursor.rowcount == 0:
            raise Exception(
                "La solicitud ya fue atendida o no existe."
            )

        conexion.commit()

        cursor.close()
        conexion.close()

        return redirect(url_for("pagina_solicitudes_usuarios"))

    except Exception as error:

        if conexion is not None:
            conexion.rollback()
            conexion.close()

        return f"No se pudo rechazar la solicitud: {error}"

    

@app.route("/entregar_solicitud_usuario/<int:id_solicitud>", methods=["POST"])
def entregar_solicitud_usuario(id_solicitud):

    acceso = requiere_admin()
    if acceso:
        return acceso

    conexion = None

    try:
        conexion = pyodbc.connect(conexion_bd)
        cursor = conexion.cursor()

        # Cambiar el estado de la solicitud
        cursor.execute("""
            UPDATE SolicitudesUsuarios
            SET Estado = 'Entregada'
            WHERE IdSolicitudUsuario = ?
            AND Estado = 'Aprobada'
        """, id_solicitud)

        if cursor.rowcount == 0:
            raise Exception(
                "La solicitud no está aprobada o ya fue entregada."
            )

        # Registrar la fecha y hora de entrega
        cursor.execute("""
            INSERT INTO EntregasSolicitudesUsuarios
            (IdSolicitudUsuario)
            VALUES (?)
        """, id_solicitud)

        conexion.commit()

        cursor.close()
        conexion.close()
        conexion = None

        return redirect(url_for("pagina_solicitudes_usuarios"))

    except Exception as error:

        if conexion is not None:
            conexion.rollback()
            conexion.close()

        return f"No se pudo registrar la entrega: {error}"

    
@app.route("/historial_entregas")
def pagina_historial_entregas():

    acceso = requiere_admin()
    if acceso:
        return acceso

    conexion = None

    try:
        conexion = pyodbc.connect(conexion_bd)
        cursor = conexion.cursor()

        cursor.execute("""
            SELECT
                E.IdEntrega,
                E.IdSolicitudUsuario,
                U.Nombre,
                U.Correo,
                A.Nombre,
                A.Unidad,
                DS.Cantidad,
                L.IdLote,
                E.FechaEntrega
            FROM EntregasSolicitudesUsuarios E
            INNER JOIN SolicitudesUsuarios S
                ON E.IdSolicitudUsuario = S.IdSolicitudUsuario
            INNER JOIN Usuarios U
                ON S.IdUsuario = U.IdUsuario
            INNER JOIN DetalleSolicitudesUsuarios DS
                ON S.IdSolicitudUsuario = DS.IdSolicitudUsuario
            INNER JOIN Alimentos A
                ON DS.IdAlimento = A.IdAlimento
            INNER JOIN SalidasLoteUsuarios SL
                ON DS.IdDetalleSolicitudUsuario = SL.IdDetalleSolicitudUsuario
            INNER JOIN Lotes L
                ON SL.IdLote = L.IdLote
            ORDER BY E.FechaEntrega DESC, E.IdEntrega
        """)

        entregas = cursor.fetchall()

        cursor.close()
        conexion.close()
        conexion = None

        return render_template(
            "historial_entregas.html",
            entregas=entregas
        )

    except Exception as error:

        if conexion is not None:
            conexion.close()

        return f"Error al consultar el historial: {error}"




if __name__ == "__main__":
    app.run(debug=False)
