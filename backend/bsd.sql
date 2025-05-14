-- Tabla de usuarios
CREATE TABLE usuarios (
    id_usuario SERIAL PRIMARY KEY,
    nombre VARCHAR(100),
    correo VARCHAR(100) UNIQUE,
    contrasena VARCHAR(255),
    rol ENUM('estudiante', 'docente', 'administrador') NOT NULL
);

-- Tabla de cursos
CREATE TABLE cursos (
    id_curso SERIAL PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    descripcion TEXT,
    id_docente INT,
    FOREIGN KEY (id_docente) REFERENCES usuarios(id_usuario)
);

-- Tabla de estudiantes inscritos en cursos
CREATE TABLE inscripciones (
    id_inscripcion SERIAL PRIMARY KEY,
    id_estudiante INT,
    id_curso INT,
    fecha_inscripcion DATE DEFAULT CURRENT_DATE,
    FOREIGN KEY (id_estudiante) REFERENCES usuarios(id_usuario),
    FOREIGN KEY (id_curso) REFERENCES cursos(id_curso)
);

-- Tabla de ejercicios
CREATE TABLE ejercicios (
    id_ejercicio SERIAL PRIMARY KEY,
    id_curso INT,
    titulo VARCHAR(100),
    descripcion TEXT,
    tipo ENUM('opcion_multiple', 'respuesta_corta', 'verdadero_falso'),
    opciones JSON, -- Para preguntas con opciones
    respuesta_correcta TEXT,
    FOREIGN KEY (id_curso) REFERENCES cursos(id_curso)
);

-- Tabla de respuestas de estudiantes
CREATE TABLE respuestas (
    id_respuesta SERIAL PRIMARY KEY,
    id_ejercicio INT,
    id_estudiante INT,
    respuesta TEXT,
    es_correcta BOOLEAN,
    fecha_respuesta TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (id_ejercicio) REFERENCES ejercicios(id_ejercicio),
    FOREIGN KEY (id_estudiante) REFERENCES usuarios(id_usuario)
);

-- Tabla de progreso del estudiante por curso
CREATE TABLE progreso (
    id_progreso SERIAL PRIMARY KEY,
    id_estudiante INT,
    id_curso INT,
    porcentaje_completado DECIMAL(5,2) DEFAULT 0,
    fecha_actualizacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (id_estudiante) REFERENCES usuarios(id_usuario),
    FOREIGN KEY (id_curso) REFERENCES cursos(id_curso)
);

-- Tabla de configuración de la plataforma
CREATE TABLE configuracion (
    id_configuracion SERIAL PRIMARY KEY,
    clave VARCHAR(100) UNIQUE,
    valor TEXT
);

-- Tabla de contenido adicional
CREATE TABLE contenidos (
    id_contenido SERIAL PRIMARY KEY,
    titulo VARCHAR(100),
    descripcion TEXT,
    url TEXT,
    tipo ENUM('video', 'pdf', 'enlace'),
    id_curso INT,
    FOREIGN KEY (id_curso) REFERENCES cursos(id_curso)
);
