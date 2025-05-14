from fastapi import FastAPI
from routes import auth, cursos, ejercicios, estudiantes, docentes, admin

app = FastAPI()

app.include_router(auth.router)
app.include_router(cursos.router)
app.include_router(ejercicios.router)
app.include_router(estudiantes.router)
app.include_router(docentes.router)
app.include_router(admin.router)
