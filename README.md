# Kiwi - Sistema de Automatización Visual

🥝

**Kiwi** es un motor de automatización visual moderno que permite crear flujos de trabajo complejos mediante una interfaz drag-and-drop intuitiva, similar a n8n o Node-RED. Con conectores para múltiples servicios y una interfaz web completa, Kiwi facilita la automatización de procesos empresariales sin necesidad de programación.

## 🚀 ¿Qué es Kiwi?

Kiwi es una plataforma de automatización que permite:
- **Conectar diferentes servicios** (GitHub, GitLab, Taiga, APIs REST)
- **Crear flujos de trabajo visuales** con nodos drag-and-drop
- **Automatizar procesos** entre sistemas diversos
- **Monitorear ejecuciones** en tiempo real
- **Gestionar webhooks** automáticamente

## ✨ Características Principales

### 🎨 Editor Visual Intuitivo
- **Interfaz drag-and-drop** con conexiones visuales
- **Paleta de componentes** organizada por categorías
- **Sistema de nodos**: Triggers, Acciones, Condiciones y Transformaciones
- **Validación en tiempo real** de flujos de trabajo
- **Vista previa de ejecución** paso a paso

### 🔗 Conectores Integrados
- **GitHub**: Repositorios, issues, pull requests
- **GitLab**: Proyectos, issues, merge requests, webhooks
- **Taiga**: User stories, tasks, sincronización bidireccional
- **JSONPlaceholder**: API de pruebas para desarrollo
- **Demo**: Conector de demostración para testing

### 🌐 Interfaz Web Completa
- **Dashboard responsivo** con métricas en tiempo real
- **Editor visual** optimizado para desktop y móvil
- **Sistema de monitoreo** con logs y estadísticas
- **Gestión de webhooks** automatizada
- **Configuración de servicios** mediante interfaz web

### 📊 Monitoreo y Analytics
- **Métricas en tiempo real** de ejecuciones
- **Logs detallados** con rotación automática
- **Estado de servicios** conectados
- **Historial de webhooks** recibidos
- **Alertas y notificaciones** configurables

## 🛠️ Instalación

### Requisitos Previos
- **Python 3.8+**
- **pip** (gestor de paquetes de Python)
- **Git** (para clonar el repositorio)

### Instalación Rápida

```bash
# 1. Clonar el repositorio
git clone https://github.com/tu-usuario/kiwi-automation.git
cd kiwi-automation

# 2. Crear entorno virtual (recomendado)
python -m venv venv

# Activar entorno virtual
# En Windows:
venv\Scripts\activate
# En macOS/Linux:
source venv/bin/activate

# 3. Instalar dependencias
pip install -r requirements.txt

# 4. Ejecutar el servidor
python main.py
```

### Instalación con Docker

```bash
# Construir imagen
docker build -t kiwi-automation .

# Ejecutar contenedor
docker run -p 8000:8000 -v $(pwd)/logs:/app/logs kiwi-automation
```

## 🚀 Inicio Rápido

### 1. Acceder a la Interfaz Web
Abrir navegador en: **http://localhost:8000**

### 2. Configurar tu Primer Servicio

**Opción A: Mediante Interfaz Web**
1. Ir a **Configuración** → **Servicios**
2. Hacer clic en **"Agregar Servicio"**
3. Seleccionar tipo de servicio (GitHub, GitLab, etc.)
4. Introducir credenciales necesarias
5. Guardar configuración

**Opción B: Mediante API**
```bash
curl -X POST "http://localhost:8000/api/config/services" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "mi-github",
    "type": "github",
    "url": "https://api.github.com",
    "config": {
      "token": "tu_token_personal_aqui"
    }
  }'
```

### 3. Crear tu Primera Automatización

1. **Acceder al Editor**: http://localhost:8000/editor
2. **Arrastar nodos** desde la paleta lateral
3. **Conectar nodos** haciendo clic en puntos de conexión
4. **Configurar propiedades** de cada nodo
5. **Guardar** y **ejecutar** el flujo

### 4. Monitorear Ejecuciones
Visitar: http://localhost:8000/monitor para ver métricas en tiempo real.

## 📁 Estructura del Proyecto

```
kiwi-automation/
├── main.py                      # 🎯 Punto de entrada principal
├── requirements.txt             # 📦 Dependencias Python
├── workflow_config.json         # ⚙️ Configuración de servicios
├── Dockerfile                   # 🐳 Configuración Docker
├── logs/                        # 📋 Logs del sistema
│   └── workflow_engine_*.log   # Logs diarios rotatorios
├── src/                         # 💻 Código fuente
│   ├── api/                     # 🌐 API REST
│   │   ├── main.py             # Servidor FastAPI
│   │   ├── monitoring.py       # Endpoints de monitoreo
│   │   └── webhooks.py         # Gestión de webhooks
│   ├── connectors/              # 🔗 Conectores de servicios
│   │   ├── base_connector.py   # Clase base
│   │   ├── github_connector.py # Conector GitHub
│   │   ├── gitlab_connector.py # Conector GitLab
│   │   ├── taiga_connector.py  # Conector Taiga
│   │   └── ...                 # Otros conectores
│   ├── core/                    # 🎛️ Motor de workflows
│   │   └── workflow_engine.py  # Motor principal
│   ├── web/                     # 🎨 Interfaz web
│   │   ├── routes.py           # Rutas web
│   │   └── templates/          # Templates HTML
│   │       ├── base.html       # Template base
│   │       ├── dashboard.html  # Dashboard principal
│   │       ├── editor.html     # Editor visual
│   │       └── ...            # Otras páginas
│   └── utils/                   # 🛠️ Utilidades
│       ├── logging.py          # Configuración de logs
│       └── exceptions.py       # Excepciones personalizadas
└── tests/                       # 🧪 Tests unitarios
    └── ...
```

## 🔧 Configuración Avanzada

### Variables de Entorno

```bash
# Archivo .env
HOST=localhost          # Dirección del servidor
PORT=8000              # Puerto del servidor
DEBUG=true             # Modo debug
LOG_LEVEL=INFO         # Nivel de logging
WEBHOOK_SECRET=mi_secreto_webhook
```

### Configuración de Servicios

#### GitHub
```json
{
  "name": "github",
  "type": "github",
  "config": {
    "token": "ghp_xxxxxxxxxxxxxxxxxx",
    "api_url": "https://api.github.com"
  }
}
```

#### GitLab
```json
{
  "name": "gitlab",
  "type": "gitlab",
  "config": {
    "token": "glpat-xxxxxxxxxxxxxxxxxx",
    "url": "https://gitlab.com",
    "project_id": "12345"
  }
}
```

#### Taiga
```json
{
  "name": "taiga",
  "type": "taiga",
  "config": {
    "url": "https://api.taiga.io",
    "username": "tu_usuario",
    "password": "tu_password",
    "project_slug": "tu-proyecto"
  }
}
```

## 📖 Guía de Uso

### Tipos de Nodos

#### 🎯 Triggers (Disparadores)
- **Webhook Trigger**: Inicia flujo cuando recibe HTTP request
- **Scheduler Trigger**: Ejecuta flujo en horarios programados
- **Demo Trigger**: Genera datos de prueba

#### ⚡ Actions (Acciones)
- **GitHub Actions**: Crear issues, comentarios, etc.
- **GitLab Actions**: Gestionar merge requests, proyectos
- **Taiga Actions**: Crear/modificar user stories
- **HTTP Actions**: Realizar llamadas API personalizadas

#### 🤔 Conditions (Condiciones)
- **Data Filter**: Filtrar datos según criterios
- **Value Comparison**: Comparar valores numéricos/texto
- **Existence Check**: Verificar existencia de campos

#### 🔄 Transforms (Transformaciones)
- **Data Mapping**: Mapear campos entre formatos
- **Text Processing**: Procesar y formatear texto
- **JSON Manipulation**: Transformar estructuras JSON

### Ejemplo: Sincronización GitLab-Taiga

1. **Trigger**: Webhook de GitLab al crear issue
2. **Condition**: Verificar que el issue tenga label "sync"
3. **Transform**: Mapear campos de GitLab a formato Taiga
4. **Action**: Crear user story en Taiga

## 🌐 API REST

### Endpoints Principales

```bash
# Estado del sistema
GET /api/health

# Información de la API
GET /api/info

# Listar automatizaciones
GET /api/automations

# Ejecutar automatización
POST /api/automations/execute
{
  "automation_id": "workflow_123",
  "data": {"key": "value"}
}

# Configurar servicio
POST /api/config/services
{
  "name": "mi_servicio",
  "type": "github",
  "config": {...}
}
```

### Documentación Interactiva
Acceder a: **http://localhost:8000/docs** para ver documentación Swagger completa.

## 🧪 Testing

```bash
# Ejecutar tests
python -m pytest tests/

# Tests con cobertura
python -m pytest tests/ --cov=src --cov-report=html

# Test específico
python -m pytest tests/test_workflow_engine.py
```

## 🐛 Debugging y Logs

### Configuración de Logs
```python
# utils/logging.py
LOG_LEVELS = {
    'DEBUG': logging.DEBUG,
    'INFO': logging.INFO,
    'WARNING': logging.WARNING,
    'ERROR': logging.ERROR
}
```

### Ubicación de Logs
- **Logs principales**: `logs/workflow_engine_YYYYMMDD.log`
- **Logs de API**: `logs/api_YYYYMMDD.log`
- **Logs de webhooks**: `logs/webhooks_YYYYMMDD.log`

### Monitor Web
- **URL**: http://localhost:8000/monitor
- **Características**:
  - Métricas en tiempo real
  - Logs del sistema integrados
  - Estado de servicios conectados
  - Gráficos de rendimiento

## 🔒 Seguridad

### Mejores Prácticas
- **Variables de entorno** para credenciales sensibles
- **Validación de entrada** en todos los endpoints
- **Sanitización de datos** en templates
- **Logging de operaciones** críticas
- **Webhooks con secretos** para verificación

### Configuración CORS
```python
# Para producción, especificar dominios exactos
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://tu-dominio.com"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["*"],
)
```

## 🔧 Desarrollo y Extensión

### Crear Nuevo Conector

```python
# src/connectors/mi_conector.py
from .base_connector import BaseConnector

class MiConnector(BaseConnector):
    def __init__(self, **config):
        self.api_key = config.get('api_key')
        self.base_url = config.get('base_url')
    
    async def test_connection(self) -> bool:
        # Implementar test de conectividad
        return True
    
    async def execute_action(self, parameters, data):
        # Implementar lógica de acción
        return {"status": "success"}
```

### Registrar Conector
```python
# En src/api/main.py
from .connectors.mi_conector import MiConnector

workflow_engine.register_connector('mi_conector', MiConnector)
```

## 🤝 Contribuir

### Cómo Contribuir
1. **Fork** el repositorio
2. Crear **rama feature**: `git checkout -b feature/mi-funcionalidad`
3. **Commit** cambios: `git commit -am 'Añadir mi funcionalidad'`
4. **Push** a la rama: `git push origin feature/mi-funcionalidad`
5. Crear **Pull Request**

### Estilo de Código
- Seguir **PEP 8** para Python
- **Documentar funciones** con docstrings
- **Tests unitarios** para nuevas funcionalidades
- **Commits descriptivos** en español

## 📄 Licencia

Este proyecto está bajo la Licencia MIT. Ver archivo [LICENSE](LICENSE) para más detalles.

## 🆘 Soporte

### Documentación
- **Wiki**: [GitHub Wiki](https://github.com/tu-usuario/kiwi-automation/wiki)
- **API Docs**: http://localhost:8000/docs (cuando ejecutes el servidor)

### Comunidad
- **Issues**: [GitHub Issues](https://github.com/tu-usuario/kiwi-automation/issues)
- **Discussions**: [GitHub Discussions](https://github.com/tu-usuario/kiwi-automation/discussions)

### FAQ

**P: ¿Cómo cambio el puerto del servidor?**
R: Usar variable de entorno `PORT=9000` o modificar `main.py`

**P: ¿Puedo usar Kiwi en producción?**
R: Sí, pero asegúrate de configurar CORS, variables de entorno y HTTPS adecuadamente.

**P: ¿Cómo añado un nuevo servicio?**
R: Crear un conector siguiendo la guía de desarrollo y registrarlo en el motor.

---

**🥝 Kiwi - Automatización Visual Simplificada**

*Hecho con ❤️ para la comunidad de automatización*