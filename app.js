// Preguntas base (puedes mejorar esto o cargar dinámicamente)
let preguntas = [
    {
        pregunta: "¿Cuál es el siguiente número en la serie: 2, 4, 8, 16, ...?",
        opciones: ["18", "20", "32", "24"],
        respuesta: 2
    },
    {
        pregunta: "Si tienes 3 manzanas y tomas 2, ¿cuántas tienes?",
        opciones: ["1", "2", "3", "5"],
        respuesta: 1
    }
];

// Función para iniciar el módulo según rol
function iniciarModulo(rol) {
    if (rol === 'estudiante') {
        iniciarQuiz();
    }
    // Puedes agregar más lógica para docente/admin aquí si quieres
}

// Quiz para estudiantes
function iniciarQuiz() {
    let preguntaActual = 0;
    let puntaje = 0;

    const quizContainer = document.getElementById('quiz-container');
    const nextBtn = document.getElementById('next-btn');
    const scoreDisplay = document.getElementById('score');

    function mostrarPregunta() {
        const q = preguntas[preguntaActual];
        quizContainer.innerHTML = `
            <h2>${q.pregunta}</h2>
            ${q.opciones.map((op, i) => `
                <button onclick="verificarRespuesta(${i})">${op}</button>
            `).join('')}
        `;
        scoreDisplay.textContent = `Puntaje: ${puntaje}`;
        nextBtn.style.display = 'none';
    }

    window.verificarRespuesta = function(indice) {
        if (indice === preguntas[preguntaActual].respuesta) {
            puntaje++;
            alert("¡Correcto!");
        } else {
            alert("Incorrecto. Intenta con la siguiente.");
        }
        nextBtn.style.display = 'inline-block';
    }

    nextBtn.onclick = function() {
        preguntaActual++;
        if (preguntaActual < preguntas.length) {
            mostrarPregunta();
        } else {
            quizContainer.innerHTML = "<h2>¡Has terminado!</h2>";
            nextBtn.style.display = 'none';
        }
        scoreDisplay.textContent = `Puntaje: ${puntaje}`;
    }

    mostrarPregunta();
}

// Función para Docente: agregar pregunta
function mostrarAgregarPregunta() {
    document.getElementById('agregar-pregunta').style.display = 'block';
}

function agregarPregunta() {
    const pregunta = document.getElementById('nueva-pregunta').value;
    const opciones = [
        document.getElementById('opcion1').value,
        document.getElementById('opcion2').value,
        document.getElementById('opcion3').value,
        document.getElementById('opcion4').value
    ];
    const respuesta = parseInt(document.getElementById('respuesta-correcta').value);
    preguntas.push({ pregunta, opciones, respuesta });
    alert("Pregunta agregada (solo estará disponible en esta sesión).");
    document.getElementById('agregar-pregunta').style.display = 'none';
}

// Variables globales
let intentos = 0;

// Función para verificar respuesta con contador de intentos
function verificarRespuesta(indice) {
    intentos++;
    if (indice === preguntas[preguntaActual].respuesta) {
        puntaje++;
        alert("¡Correcto! Intentos: " + intentos);
        intentos = 0; // resetear intentos para la siguiente pregunta
    } else {
        alert("Incorrecto. Intenta de nuevo. Intentos: " + intentos);
    }
    nextBtn.style.display = 'inline-block';
}

// Función para navegar entre módulos
function irModulo(modulo) {
    window.location.href = modulo + '.html';
}

// Botones para navegación
const navButtons = `
<div class='nav-buttons'>
    <button onclick="irModulo('estudiante')">Estudiante</button>
    <button onclick="irModulo('docente')">Docente</button>
    <button onclick="irModulo('admin')">Administrador</button>
    <button onclick="irModulo('dashboard')">Dashboard</button>
</div>
`;

// Insertar botones de navegación en cada página
if(document.body) {
    document.body.insertAdjacentHTML('afterbegin', navButtons);
}
