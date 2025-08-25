from fastapi import Request, HTTPException, Form
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
import json
from typing import Dict, Any, Optional
from ..core.workflow_engine import workflow_engine
from ..workflows.issue_sync import issue_sync_manager
from ..models.config import SystemConfig

templates = Jinja2Templates(directory="src/web/templates")


def create_web_routes(app, system_config: SystemConfig):
    """Crear rutas web para la interfaz"""
    
    @app.get("/", response_class=HTMLResponse)
    async def dashboard(request: Request):
        """Dashboard principal"""
        automations = workflow_engine.list_workflows()
        sync_status = issue_sync_manager.get_sync_status()
        
        return templates.TemplateResponse("dashboard.html", {
            "request": request,
            "automations": automations,
            "workflows": automations,
            "sync_status": sync_status,
            "services": list(system_config.services.keys()),
            "page_title": "FlowCraft Dashboard"
        })
    
    @app.get("/workflows", response_class=HTMLResponse)
    async def workflows_page(request: Request):
        """Página de workflows"""
        workflows = workflow_engine.list_workflows()
        return templates.TemplateResponse("workflows.html", {
            "request": request,
            "workflows": workflows,
            "page_title": "Workflows"
        })
    
    @app.get("/workflows/{workflow_id}", response_class=HTMLResponse)
    async def workflow_detail(request: Request, workflow_id: str):
        """Detalle de workflow"""
        workflow = workflow_engine.get_workflow(workflow_id)
        if not workflow:
            raise HTTPException(status_code=404, detail="Workflow not found")
        
        return templates.TemplateResponse("workflow_detail.html", {
            "request": request,
            "workflow": workflow,
            "page_title": f"Workflow: {workflow.name}"
        })
    
    @app.get("/editor", response_class=HTMLResponse)
    async def workflow_editor(request: Request, workflow_id: Optional[str] = None):
        """Editor visual de workflows"""
        workflow = None
        if workflow_id:
            workflow = workflow_engine.get_workflow(workflow_id)
        
        return templates.TemplateResponse("workflow_editor.html", {
            "request": request,
            "workflow": workflow,
            "workflow_json": json.dumps({
                "id": workflow.id if workflow else "",
                "name": workflow.name if workflow else "",
                "nodes": [
                    {
                        "id": node.id,
                        "name": node.name,
                        "type": node.type.value,
                        "connector_type": node.connector_type,
                        "parameters": node.parameters,
                        "position": node.position,
                        "connections": node.connections
                    } for node in workflow.nodes
                ] if workflow else []
            }),
            "page_title": "Editor de Automatizaciones"
        })
    
    @app.get("/config", response_class=HTMLResponse)
    async def config_page(request: Request):
        """Página de configuración"""
        return templates.TemplateResponse("config.html", {
            "request": request,
            "config": system_config,
            "services": system_config.services,
            "page_title": "Configuración"
        })
    
    @app.post("/config/quick-setup", response_class=HTMLResponse)
    async def web_quick_setup(
        request: Request,
        gitlab_url: str = Form(...),
        gitlab_token: str = Form(...),
        gitlab_project_id: str = Form(...),
        taiga_url: str = Form(...),
        taiga_username: str = Form(...),
        taiga_password: str = Form(...),
        taiga_project_id: str = Form(...),
        webhook_base_url: str = Form("http://localhost:8000")
    ):
        """Configuración rápida desde web"""
        try:
            from ..models.config import create_gitlab_taiga_sync_config
            
            # Crear configuración
            new_config = create_gitlab_taiga_sync_config(
                gitlab_url=gitlab_url,
                gitlab_token=gitlab_token,
                gitlab_project_id=gitlab_project_id,
                taiga_url=taiga_url,
                taiga_username=taiga_username,
                taiga_password=taiga_password,
                taiga_project_id=taiga_project_id,
                webhook_base_url=webhook_base_url
            )
            
            # Actualizar configuración global
            system_config.services.update(new_config.services)
            system_config.sync_pairs.update(new_config.sync_pairs)
            
            # Configurar issue sync manager
            gitlab_config = system_config.get_gitlab_config("gitlab")
            taiga_config = system_config.get_taiga_config("taiga")
            if gitlab_config and taiga_config:
                issue_sync_manager.configure_services(gitlab_config, taiga_config)
                
                # Crear workflows
                result = await issue_sync_manager.create_bidirectional_sync(
                    gitlab_project_id,
                    taiga_project_id,
                    webhook_base_url
                )
            
            return RedirectResponse(url="/?success=Configuración completada correctamente", status_code=303)
            
        except Exception as e:
            return RedirectResponse(url=f"/config?error={str(e)}", status_code=303)
    
    @app.get("/monitor", response_class=HTMLResponse)
    async def monitor_page(request: Request):
        """Página de monitoreo"""
        workflows = workflow_engine.list_workflows()
        sync_status = issue_sync_manager.get_sync_status()
        
        # Estadísticas básicas
        stats = {
            "total_workflows": len(workflows),
            "active_workflows": len([w for w in workflows if w.get("active", True)]),
            "total_services": len(system_config.services),
            "sync_pairs": len(system_config.sync_pairs)
        }
        
        return templates.TemplateResponse("monitor.html", {
            "request": request,
            "workflows": workflows,
            "sync_status": sync_status,
            "stats": stats,
            "executions": workflow_engine.running_executions,
            "page_title": "Monitor"
        })
    
    @app.get("/webhooks", response_class=HTMLResponse)
    async def webhooks_page(request: Request):
        """Página de webhooks"""
        webhook_urls = {
            "gitlab": f"{system_config.webhook_base_url}/webhook/gitlab",
            "taiga": f"{system_config.webhook_base_url}/webhook/taiga"
        }
        
        return templates.TemplateResponse("webhooks.html", {
            "request": request,
            "webhook_urls": webhook_urls,
            "services": system_config.services,
            "page_title": "Webhooks"
        })
    
    @app.get("/api-management", response_class=HTMLResponse)
    async def api_management_page(request: Request):
        """Página de gestión de APIs"""
        import datetime
        
        # Obtener métricas básicas
        workflows = workflow_engine.list_workflows()
        sync_status = issue_sync_manager.get_sync_status()
        
        # Calcular métricas de ejemplo
        total_endpoints = 10
        healthy_endpoints = 8
        total_requests = sum([145, 89, 34, 12, 67, 23, 8, 156, 45, 32])  # Ejemplo
        avg_response_time = 75  # ms
        
        return templates.TemplateResponse("api_management.html", {
            "request": request,
            "total_endpoints": total_endpoints,
            "healthy_endpoints": healthy_endpoints,
            "total_requests": total_requests,
            "avg_response_time": avg_response_time,
            "base_url": system_config.webhook_base_url or "http://localhost:8000",
            "api_version": "2.0.0",
            "server_url": system_config.webhook_base_url or "http://localhost:8000",
            "uptime": str(datetime.datetime.now().replace(microsecond=0)),
            "total_system_requests": total_requests,
            "page_title": "Gestión de APIs"
        })
    
    @app.post("/workflows/{workflow_id}/execute")
    async def execute_workflow_web(workflow_id: str, test_data: str = Form("{}")):
        """Ejecutar workflow desde web"""
        try:
            from ..core.workflow_engine import WorkflowData
            
            data = json.loads(test_data) if test_data else {}
            workflow_data = WorkflowData(data)
            
            result = await workflow_engine.execute_workflow(workflow_id, workflow_data)
            
            return RedirectResponse(
                url=f"/workflows/{workflow_id}?success=Workflow executed successfully", 
                status_code=303
            )
            
        except Exception as e:
            return RedirectResponse(
                url=f"/workflows/{workflow_id}?error={str(e)}", 
                status_code=303
            )