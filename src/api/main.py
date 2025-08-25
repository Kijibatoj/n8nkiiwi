from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Dict, Any, List, Optional
import os
import logging
from datetime import datetime

from ..core.workflow_engine import workflow_engine, WorkflowData
from ..workflows.issue_sync import issue_sync_manager
from ..models.config import SystemConfig, create_gitlab_taiga_sync_config
from .webhooks import create_webhook_routes
from .monitoring import create_monitoring_routes, MetricsMiddleware

# Configurar logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Crear aplicación FastAPI
app = FastAPI(
    title="FlowCraft API",
    description="Sistema de automatización inteligente para sincronización GitLab-Taiga",
    version="2.0.0"
)

# Configurar CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # En producción, especificar dominios
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Añadir middleware de métricas
app.add_middleware(MetricsMiddleware)

# Configuración global
system_config = SystemConfig()
config_file = "workflow_config.json"

# Modelos de request/response
class HealthResponse(BaseModel):
    status: str
    timestamp: str
    services_configured: int
    automations_count: int
    sync_pairs: int

class InfoResponse(BaseModel):
    name: str
    version: str
    description: str
    endpoints: Dict[str, Any]

class ServiceResponse(BaseModel):
    status: str
    service: Dict[str, Any]

class ServicesListResponse(BaseModel):
    services: List[Dict[str, Any]]

class AutomationResponse(BaseModel):
    id: str
    name: str
    active: bool
    nodes_count: int
    created_at: str
    updated_at: str

class AutomationsListResponse(BaseModel):
    automations: List[AutomationResponse]

class ExecuteResponse(BaseModel):
    status: str
    message: str
    execution_id: Optional[str] = None

class SyncSetupResponse(BaseModel):
    status: str
    sync_pair: Dict[str, Any]
    automations: Dict[str, Any]
class ServiceConfigRequest(BaseModel):
    name: str
    type: str
    url: str
    enabled: bool = True
    config: Dict[str, Any] = {}


class GitLabConfigRequest(ServiceConfigRequest):
    type: str = "gitlab"
    token: str
    project_id: Optional[str] = None


class TaigaConfigRequest(ServiceConfigRequest):
    type: str = "taiga"
    username: str
    password: str
    project_id: Optional[str] = None


class SyncPairRequest(BaseModel):
    name: str
    source_service: str
    source_project_id: str
    target_service: str
    target_project_id: str
    bidirectional: bool = True


class AutomationExecuteRequest(BaseModel):
    automation_id: str
    data: Dict[str, Any] = {}


class QuickSetupRequest(BaseModel):
    gitlab_url: str
    gitlab_token: str
    gitlab_project_id: str
    taiga_url: str
    taiga_username: str
    taiga_password: str
    taiga_project_id: str
    webhook_base_url: str = "http://localhost:8000"


# Eventos de inicio y cierre
@app.on_event("startup")
async def startup_event():
    """Inicializar la aplicación"""
    global system_config
    
    # Registrar conectores disponibles
    from ..connectors.demo_connector import DemoConnector
    from ..connectors.jsonplaceholder_connector import JSONPlaceholderConnector
    from ..connectors.github_connector import GitHubConnector
    from ..connectors.gitlab_connector import GitLabConnector
    from ..connectors.taiga_connector import TaigaConnector
    
    workflow_engine.register_connector('demo', DemoConnector)
    workflow_engine.register_connector('jsonplaceholder', JSONPlaceholderConnector)
    workflow_engine.register_connector('github', GitHubConnector)
    workflow_engine.register_connector('gitlab', GitLabConnector)
    workflow_engine.register_connector('taiga', TaigaConnector)
    logger.info("All connectors registered successfully")
    
    # Cargar configuración si existe
    if os.path.exists(config_file):
        try:
            system_config = SystemConfig.load_from_file(config_file)
            logger.info(f"Loaded configuration from {config_file}")
        except Exception as e:
            logger.warning(f"Failed to load config file: {str(e)}")
            system_config = SystemConfig()
    
    # Crear rutas de webhook
    webhook_secret = system_config.webhook_secret
    create_webhook_routes(app, webhook_secret)
    
    # Crear rutas web
    from ..web.routes import create_web_routes
    create_web_routes(app, system_config)
    
    # Crear rutas de monitoreo
    create_monitoring_routes(app)
    
    # Configurar issue sync manager si hay servicios configurados
    gitlab_config = system_config.get_gitlab_config("gitlab")
    taiga_config = system_config.get_taiga_config("taiga")
    
    if gitlab_config and taiga_config:
        issue_sync_manager.configure_services(gitlab_config, taiga_config)
        logger.info("Issue sync manager configured successfully")
    
    logger.info("FlowCraft API started successfully")


@app.on_event("shutdown")
async def shutdown_event():
    """Limpiar al cerrar la aplicación"""
    # Guardar configuración
    try:
        system_config.save_to_file(config_file)
        logger.info(f"Configuration saved to {config_file}")
    except Exception as e:
        logger.error(f"Failed to save configuration: {str(e)}")


# Endpoints de configuración
@app.get("/api/config")
async def get_config() -> Dict[str, Any]:
    """Obtener configuración actual"""
    return system_config.dict()


@app.post("/api/config/services", response_model=ServiceResponse)
async def add_service(service_config: Dict[str, Any]) -> ServiceResponse:
    """Añadir configuración de servicio"""
    try:
        service_type = service_config.get('type')
        
        if service_type == 'gitlab':
            from ..models.config import GitLabConfig
            service = GitLabConfig(**service_config)
        elif service_type == 'taiga':
            from ..models.config import TaigaConfig
            service = TaigaConfig(**service_config)
        else:
            from ..models.config import ServiceConfig
            service = ServiceConfig(**service_config)
        
        system_config.add_service(service)
        
        # Reconfigurar issue sync manager si es necesario
        if service_type in ['gitlab', 'taiga']:
            await _reconfigure_sync_manager()
        
        return ServiceResponse(status="success", service=service.dict())
        
    except Exception as e:
        logger.error(f"Failed to add service: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/config/services", response_model=ServicesListResponse)
async def list_services() -> ServicesListResponse:
    """Listar servicios configurados"""
    return ServicesListResponse(services=[service.dict() for service in system_config.services.values()])


@app.delete("/api/config/services/{service_name}")
async def remove_service(service_name: str):
    """Eliminar servicio"""
    if service_name not in system_config.services:
        raise HTTPException(status_code=404, detail="Service not found")
    
    del system_config.services[service_name]
    return {"status": "success", "message": f"Service {service_name} removed"}


# Endpoints de automatizaciones
@app.get("/api/automations", response_model=AutomationsListResponse)
async def list_automations() -> AutomationsListResponse:
    """Listar automatizaciones"""
    automations = workflow_engine.list_workflows()
    return AutomationsListResponse(automations=[
        AutomationResponse(
            id=a["id"],
            name=a["name"],
            active=a["active"],
            nodes_count=a["nodes_count"],
            created_at=a["created_at"],
            updated_at=a["updated_at"]
        ) for a in automations
    ])

# Mantener compatibilidad con workflows
@app.get("/api/workflows", response_model=AutomationsListResponse)
async def list_workflows() -> AutomationsListResponse:
    """Listar workflows (compatibilidad)"""
    return await list_automations()


@app.post("/api/automations/execute", response_model=ExecuteResponse)
async def execute_automation(request: AutomationExecuteRequest, background_tasks: BackgroundTasks) -> ExecuteResponse:
    """Ejecutar automatización"""
    try:
        workflow_data = WorkflowData(request.data)
        
        # Ejecutar en background
        background_tasks.add_task(
            _execute_workflow_background,
            request.automation_id,
            workflow_data
        )
        
        return ExecuteResponse(status="accepted", message="Automation execution started")
        
    except Exception as e:
        logger.error(f"Failed to execute automation: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))

# Mantener compatibilidad con workflows
@app.post("/api/workflows/execute", response_model=ExecuteResponse)
async def execute_workflow(request: AutomationExecuteRequest, background_tasks: BackgroundTasks) -> ExecuteResponse:
    """Ejecutar workflow (compatibilidad)"""
    return await execute_automation(request, background_tasks)


async def _execute_workflow_background(workflow_id: str, workflow_data: WorkflowData):
    """Ejecutar workflow en background"""
    try:
        result = await workflow_engine.execute_workflow(workflow_id, workflow_data)
        logger.info(f"Workflow {workflow_id} executed successfully: {result}")
    except Exception as e:
        logger.error(f"Workflow {workflow_id} execution failed: {str(e)}")


# Endpoints de sincronización
@app.post("/api/sync/setup", response_model=SyncSetupResponse)
async def setup_sync(request: SyncPairRequest) -> SyncSetupResponse:
    """Configurar sincronización bidireccional"""
    try:
        # Verificar que los servicios existen
        source_config = system_config.get_service_config(request.source_service)
        target_config = system_config.get_service_config(request.target_service)
        
        if not source_config or not target_config:
            raise HTTPException(status_code=400, detail="Source or target service not found")
        
        # Configurar issue sync manager
        await _reconfigure_sync_manager()
        
        # Crear workflows de sincronización
        if request.bidirectional:
            result = await issue_sync_manager.create_bidirectional_sync(
                request.source_project_id,
                request.target_project_id,
                system_config.webhook_base_url
            )
        else:
            # Crear solo un workflow unidireccional
            if request.source_service == "gitlab":
                workflow = await issue_sync_manager.create_gitlab_to_taiga_sync(
                    request.source_project_id,
                    request.target_project_id,
                    f"{system_config.webhook_base_url}/webhook/gitlab"
                )
                result = {"gitlab_to_taiga_workflow_id": workflow.id}
            else:
                workflow = await issue_sync_manager.create_taiga_to_gitlab_sync(
                    request.source_project_id,
                    request.target_project_id,
                    f"{system_config.webhook_base_url}/webhook/taiga"
                )
                result = {"taiga_to_gitlab_workflow_id": workflow.id}
        
        # Guardar par de sincronización
        from ..models.config import SyncPairConfig
        sync_pair = SyncPairConfig(
            id=f"{request.source_service}_{request.target_service}_sync",
            name=request.name,
            source_service=request.source_service,
            source_project_id=request.source_project_id,
            target_service=request.target_service,
            target_project_id=request.target_project_id,
            bidirectional=request.bidirectional,
            workflows=result
        )
        system_config.add_sync_pair(sync_pair)
        
        return SyncSetupResponse(status="success", sync_pair=sync_pair.dict(), automations=result)
        
    except Exception as e:
        logger.error(f"Failed to setup sync: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/sync/status")
async def get_sync_status():
    """Obtener estado de sincronización"""
    try:
        status = issue_sync_manager.get_sync_status()
        return status
    except Exception as e:
        logger.error(f"Failed to get sync status: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/sync/existing")
async def sync_existing_issues(
    gitlab_project_id: str,
    taiga_project_id: str,
    background_tasks: BackgroundTasks
):
    """Sincronizar issues existentes"""
    try:
        # Verificar que los servicios están configurados
        gitlab_config = system_config.get_gitlab_config("gitlab")
        taiga_config = system_config.get_taiga_config("taiga")
        
        if not gitlab_config or not taiga_config:
            raise HTTPException(status_code=400, detail="GitLab or Taiga service not configured")
        
        # Ejecutar sincronización en background
        background_tasks.add_task(
            _sync_existing_issues_background,
            gitlab_project_id,
            taiga_project_id
        )
        
        return {"status": "accepted", "message": "Existing issues sync started"}
        
    except Exception as e:
        logger.error(f"Failed to sync existing issues: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


async def _sync_existing_issues_background(gitlab_project_id: str, taiga_project_id: str):
    """Sincronizar issues existentes en background"""
    try:
        await _reconfigure_sync_manager()
        result = await issue_sync_manager.sync_existing_issues(gitlab_project_id, taiga_project_id)
        logger.info(f"Existing issues sync completed: {result}")
    except Exception as e:
        logger.error(f"Existing issues sync failed: {str(e)}")


# Endpoints de salud y información
@app.get("/api/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Endpoint de salud"""
    return HealthResponse(
        status="healthy",
        timestamp=datetime.now().isoformat(),
        services_configured=len(system_config.services),
        automations_count=len(workflow_engine.workflows),
        sync_pairs=len(system_config.sync_pairs)
    )


@app.get("/api/info", response_model=InfoResponse)
async def get_info() -> InfoResponse:
    """Información del sistema"""
    return InfoResponse(
        name="FlowCraft API",
        version="2.0.0",
        description="Sistema de automatización inteligente para sincronización GitLab-Taiga",
        endpoints={
            "config": "/api/config",
            "automations": "/api/automations",
            "workflows": "/api/workflows",  # compatibilidad
            "sync": "/api/sync",
            "webhooks": {
                "gitlab": "/webhook/gitlab",
                "taiga": "/webhook/taiga"
            }
        }
    )


# Funciones auxiliares
async def _reconfigure_sync_manager():
    """Reconfigurar issue sync manager con la configuración actual"""
    gitlab_config = system_config.get_gitlab_config("gitlab")
    taiga_config = system_config.get_taiga_config("taiga")
    
    if gitlab_config and taiga_config:
        issue_sync_manager.configure_services(gitlab_config, taiga_config)
        logger.info("Issue sync manager reconfigured")
    else:
        logger.warning("Cannot reconfigure sync manager: missing service configurations")


# Endpoint para configuración de demo
@app.post("/api/demo-setup")
async def demo_setup():
    """Configurar automatizaciones de demostración"""
    try:
        from ..core.workflow_engine import Node, NodeType
        
        # Crear automatización de demo con JSONPlaceholder
        demo_workflow = workflow_engine.create_workflow("Demo: JSONPlaceholder Data Flow")
        
        # Nodo trigger
        trigger_node = Node(
            id="demo_trigger",
            name="Demo Trigger",
            type=NodeType.TRIGGER,
            connector_type="demo",
            parameters={
                "action_type": "generate_data",
                "data_type": "users",
                "count": 3
            }
        )
        
        # Nodo acción - obtener posts
        action_node = Node(
            id="get_posts_node", 
            name="Get Posts from JSONPlaceholder",
            type=NodeType.ACTION,
            connector_type="jsonplaceholder",
            parameters={
                "action_type": "get_posts",
                "limit": 5
            }
        )
        
        # Nodo condición
        condition_node = Node(
            id="check_posts_node",
            name="Check if Posts Found",
            type=NodeType.CONDITION,
            connector_type="jsonplaceholder",
            parameters={
                "condition_type": "has_posts"
            }
        )
        
        # Nodo transformación
        transform_node = Node(
            id="transform_posts_node",
            name="Transform Posts Data",
            type=NodeType.TRANSFORM,
            connector_type="jsonplaceholder",
            parameters={
                "transform_type": "extract_titles"
            }
        )
        
        # Establecer conexiones
        trigger_node.connections = [action_node.id]
        action_node.connections = [condition_node.id]
        condition_node.connections = [transform_node.id]
        
        # Agregar nodos al workflow
        demo_workflow.add_node(trigger_node)
        demo_workflow.add_node(action_node)
        demo_workflow.add_node(condition_node)
        demo_workflow.add_node(transform_node)
        
        # Crear automatización de GitHub
        github_workflow = workflow_engine.create_workflow("Demo: GitHub Repository Analysis")
        
        github_trigger = Node(
            id="github_trigger",
            name="GitHub Trigger",
            type=NodeType.TRIGGER,
            connector_type="demo",
            parameters={
                "action_type": "log_event",
                "event_type": "github_analysis_started"
            }
        )
        
        github_action = Node(
            id="get_repos_node",
            name="Get User Repositories",
            type=NodeType.ACTION,
            connector_type="github",
            parameters={
                "action_type": "get_repos",
                "username": "octocat",
                "per_page": 5
            }
        )
        
        github_transform = Node(
            id="analyze_repos_node",
            name="Analyze Repositories",
            type=NodeType.TRANSFORM,
            connector_type="github",
            parameters={
                "transform_type": "repo_summary"
            }
        )
        
        # Establecer conexiones GitHub
        github_trigger.connections = [github_action.id]
        github_action.connections = [github_transform.id]
        
        # Agregar nodos al workflow GitHub
        github_workflow.add_node(github_trigger)
        github_workflow.add_node(github_action)
        github_workflow.add_node(github_transform)
        
        return {
            "status": "success",
            "message": "Demo automations created successfully",
            "automations": [
                {
                    "id": demo_workflow.id,
                    "name": demo_workflow.name,
                    "nodes": len(demo_workflow.nodes)
                },
                {
                    "id": github_workflow.id,
                    "name": github_workflow.name,
                    "nodes": len(github_workflow.nodes)
                }
            ]
        }
        
    except Exception as e:
        logger.error(f"Demo setup failed: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))

# Endpoint para configuración rápida (desarrollo)
@app.post("/api/quick-setup")
async def quick_setup(request: QuickSetupRequest):
    """Configuración rápida para desarrollo"""
    try:
        global system_config
        
        # Crear configuración completa
        system_config = create_gitlab_taiga_sync_config(
            gitlab_url=request.gitlab_url,
            gitlab_token=request.gitlab_token,
            gitlab_project_id=request.gitlab_project_id,
            taiga_url=request.taiga_url,
            taiga_username=request.taiga_username,
            taiga_password=request.taiga_password,
            taiga_project_id=request.taiga_project_id,
            webhook_base_url=request.webhook_base_url
        )
        
        # Configurar issue sync manager
        gitlab_config = system_config.get_gitlab_config("gitlab")
        taiga_config = system_config.get_taiga_config("taiga")
        issue_sync_manager.configure_services(gitlab_config, taiga_config)
        
        # Crear workflows de sincronización
        result = await issue_sync_manager.create_bidirectional_sync(
            request.gitlab_project_id,
            request.taiga_project_id,
            request.webhook_base_url
        )
        
        return {
            "status": "success",
            "message": "Quick setup completed",
            "config": system_config.dict(),
            "automations": result
        }
        
    except Exception as e:
        logger.error(f"Quick setup failed: {str(e)}")
        raise HTTPException(status_code=400, detail=str(e))


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)