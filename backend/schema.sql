PRAGMA foreign_keys = ON;

-- Tabla de usuarios
CREATE TABLE IF NOT EXISTS usuarios (
    id_usuario INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    correo TEXT NOT NULL UNIQUE COLLATE NOCASE,
    contrasena TEXT NOT NULL,
    rol TEXT NOT NULL CHECK (rol IN ('estudiante', 'docente', 'administrador')),
    activo INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1)),
    fecha_creacion TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Tabla de cursos
CREATE TABLE IF NOT EXISTS cursos (
    id_curso INTEGER PRIMARY KEY AUTOINCREMENT,
    nombre TEXT NOT NULL,
    descripcion TEXT NOT NULL DEFAULT '',
    categoria TEXT NOT NULL DEFAULT 'Pensamiento Lógico',
    nivel TEXT NOT NULL DEFAULT 'Inicial' CHECK (nivel IN ('Inicial', 'Intermedio', 'Avanzado')),
    icono TEXT NOT NULL DEFAULT 'brain',
    id_docente INTEGER,
    fecha_creacion TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (id_docente) REFERENCES usuarios(id_usuario) ON DELETE SET NULL
);

-- Tabla de estudiantes inscritos en cursos
CREATE TABLE IF NOT EXISTS inscripciones (
    id_inscripcion INTEGER PRIMARY KEY AUTOINCREMENT,
    id_estudiante INTEGER NOT NULL,
    id_curso INTEGER NOT NULL,
    fecha_inscripcion TEXT NOT NULL DEFAULT (date('now')),
    UNIQUE (id_estudiante, id_curso),
    FOREIGN KEY (id_estudiante) REFERENCES usuarios(id_usuario) ON DELETE CASCADE,
    FOREIGN KEY (id_curso) REFERENCES cursos(id_curso) ON DELETE CASCADE
);

-- Tabla de contenido de apoyo por curso
CREATE TABLE IF NOT EXISTS contenidos (
    id_contenido INTEGER PRIMARY KEY AUTOINCREMENT,
    titulo TEXT NOT NULL,
    descripcion TEXT NOT NULL DEFAULT '',
    url TEXT NOT NULL DEFAULT '',
    tipo TEXT NOT NULL CHECK (tipo IN ('video', 'pdf', 'enlace', 'lectura')),
    id_curso INTEGER NOT NULL,
    fecha_creacion TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (id_curso) REFERENCES cursos(id_curso) ON DELETE CASCADE
);

-- Tabla de ejercicios
CREATE TABLE IF NOT EXISTS ejercicios (
    id_ejercicio INTEGER PRIMARY KEY AUTOINCREMENT,
    id_curso INTEGER NOT NULL,
    titulo TEXT NOT NULL,
    descripcion TEXT NOT NULL,
    tipo TEXT NOT NULL CHECK (tipo IN ('opcion_multiple', 'respuesta_corta', 'verdadero_falso')),
    opciones TEXT,
    respuesta_correcta TEXT NOT NULL,
    explicacion TEXT NOT NULL DEFAULT '',
    puntuacion INTEGER NOT NULL DEFAULT 10 CHECK (puntuacion > 0),
    fecha_creacion TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (id_curso) REFERENCES cursos(id_curso) ON DELETE CASCADE
);

-- Tabla de respuestas de estudiantes
CREATE TABLE IF NOT EXISTS respuestas (
    id_respuesta INTEGER PRIMARY KEY AUTOINCREMENT,
    id_ejercicio INTEGER NOT NULL,
    id_estudiante INTEGER NOT NULL,
    respuesta TEXT NOT NULL,
    es_correcta INTEGER NOT NULL CHECK (es_correcta IN (0, 1)),
    puntaje_obtenido INTEGER NOT NULL DEFAULT 0,
    fecha_respuesta TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (id_ejercicio) REFERENCES ejercicios(id_ejercicio) ON DELETE CASCADE,
    FOREIGN KEY (id_estudiante) REFERENCES usuarios(id_usuario) ON DELETE CASCADE
);

-- Tabla de progreso consolidado del estudiante por curso
CREATE TABLE IF NOT EXISTS progreso (
    id_progreso INTEGER PRIMARY KEY AUTOINCREMENT,
    id_estudiante INTEGER NOT NULL,
    id_curso INTEGER NOT NULL,
    porcentaje_completado REAL NOT NULL DEFAULT 0 CHECK (porcentaje_completado >= 0 AND porcentaje_completado <= 100),
    ejercicios_completados INTEGER NOT NULL DEFAULT 0,
    ejercicios_correctos INTEGER NOT NULL DEFAULT 0,
    puntaje_total INTEGER NOT NULL DEFAULT 0,
    fecha_actualizacion TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (id_estudiante, id_curso),
    FOREIGN KEY (id_estudiante) REFERENCES usuarios(id_usuario) ON DELETE CASCADE,
    FOREIGN KEY (id_curso) REFERENCES cursos(id_curso) ON DELETE CASCADE
);

-- Tabla de configuración global de la plataforma
CREATE TABLE IF NOT EXISTS configuracion (
    id_configuracion INTEGER PRIMARY KEY AUTOINCREMENT,
    clave TEXT NOT NULL UNIQUE,
    valor TEXT NOT NULL
);

-- Tabla de tickets de soporte
CREATE TABLE IF NOT EXISTS tickets_soporte (
    id_ticket INTEGER PRIMARY KEY AUTOINCREMENT,
    id_usuario INTEGER,
    nombre_contacto TEXT NOT NULL,
    correo_contacto TEXT NOT NULL,
    asunto TEXT NOT NULL,
    mensaje TEXT NOT NULL,
    estado TEXT NOT NULL DEFAULT 'abierto' CHECK (estado IN ('abierto', 'en_proceso', 'resuelto')),
    fecha_creacion TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (id_usuario) REFERENCES usuarios(id_usuario) ON DELETE SET NULL
);

-- Índices para consultas frecuentes
CREATE INDEX IF NOT EXISTS idx_cursos_docente ON cursos(id_docente);
CREATE INDEX IF NOT EXISTS idx_inscripciones_estudiante ON inscripciones(id_estudiante);
CREATE INDEX IF NOT EXISTS idx_inscripciones_curso ON inscripciones(id_curso);
CREATE INDEX IF NOT EXISTS idx_contenidos_curso ON contenidos(id_curso);
CREATE INDEX IF NOT EXISTS idx_ejercicios_curso ON ejercicios(id_curso);
CREATE INDEX IF NOT EXISTS idx_respuestas_estudiante ON respuestas(id_estudiante);
CREATE INDEX IF NOT EXISTS idx_respuestas_ejercicio ON respuestas(id_ejercicio);
CREATE INDEX IF NOT EXISTS idx_respuestas_fecha ON respuestas(fecha_respuesta);
CREATE INDEX IF NOT EXISTS idx_progreso_estudiante ON progreso(id_estudiante);
CREATE INDEX IF NOT EXISTS idx_tickets_usuario ON tickets_soporte(id_usuario);
