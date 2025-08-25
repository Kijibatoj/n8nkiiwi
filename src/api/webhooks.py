from fastapi import FastAPI, Request, HTTPException, Depends, BackgroundTasks
from fastapi.responses import JSONResponse
import hmac
import hashlib
import json
import logging
from typing import Dict, Any
from ..core.workflow_engine import workflow_engine, WorkflowData
from ..workflows.issue_sync import issue_sync_manager

logger = logging.getLogger(__name__)


class WebhookHandler:
    """Manejador de webhooks para GitLab y Taiga"""
    
    def __init__(self, secret_token: str = None):
        self.secret_token = secret_token
    
    def verify_gitlab_signature(self, payload: bytes, signature: str) -> bool:
        """Verificar firma de webhook de GitLab"""
        if not self.secret_token:
            return True  # Sin verificación si no hay token
        
        expected = signature
        actual = payload.decode('utf-8')
        
        return hmac.compare_digest(expected, actual)
    
    def verify_taiga_signature(self, payload: bytes, signature: str) -> bool:
        """Verificar firma de webhook de Taiga"""
        if not self.secret_token:
            return True  # Sin verificación si no hay token
        
        expected_signature = hmac.new(
            self.secret_token.encode('utf-8'),
            payload,
            hashlib.sha256
        ).hexdigest()
        
        return hmac.compare_digest(f"sha256={expected_signature}", signature)
    
    async def handle_gitlab_webhook(self, request: Request, background_tasks: BackgroundTasks) -> Dict[str, Any]:
        """Manejar webhook de GitLab"""
        try:
            # Obtener headers
            event_type = request.headers.get('X-Gitlab-Event')
            token = request.headers.get('X-Gitlab-Token', '')
            
            # Leer payload
            payload = await request.body()
            data = json.loads(payload.decode('utf-8'))
            
            # Verificar firma si está configurada
            if self.secret_token and not self.verify_gitlab_signature(payload, token):
                raise HTTPException(status_code=401, detail="Invalid signature")
            
            logger.info(f"Received GitLab webhook: {event_type}")
            
            # Procesar solo eventos de issues
            if event_type == 'Issue Hook':
                # Añadir procesamiento en background
                background_tasks.add_task(
                    self._process_gitlab_issue_event,
                    data
                )
                
                return {"status": "accepted", "event": event_type}
            else:
                logger.info(f"Ignored GitLab event: {event_type}")
                return {"status": "ignored", "event": event_type}
                
        except Exception as e:
            logger.error(f"Error processing GitLab webhook: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Webhook processing failed: {str(e)}")
    
    async def handle_taiga_webhook(self, request: Request, background_tasks: BackgroundTasks) -> Dict[str, Any]:
        """Manejar webhook de Taiga"""
        try:
            # Obtener headers
            signature = request.headers.get('X-Taiga-Webhook-Signature', '')
            
            # Leer payload
            payload = await request.body()
            data = json.loads(payload.decode('utf-8'))
            
            # Verificar firma si está configurada
            if self.secret_token and not self.verify_taiga_signature(payload, signature):
                raise HTTPException(status_code=401, detail="Invalid signature")
            
            event_type = data.get('action', 'unknown')
            logger.info(f"Received Taiga webhook: {event_type}")
            
            # Procesar eventos de issues
            if data.get('type') == 'issue':
                # Añadir procesamiento en background
                background_tasks.add_task(
                    self._process_taiga_issue_event,
                    data
                )
                
                return {"status": "accepted", "event": event_type}
            else:
                logger.info(f"Ignored Taiga event: {event_type}")
                return {"status": "ignored", "event": event_type}
                
        except Exception as e:
            logger.error(f"Error processing Taiga webhook: {str(e)}")
            raise HTTPException(status_code=500, detail=f"Webhook processing failed: {str(e)}")
    
    async def _process_gitlab_issue_event(self, data: Dict[str, Any]):
        """Procesar evento de issue de GitLab"""
        try:
            # Extraer información del issue
            issue_data = data.get('object_attributes', {})
            project_data = data.get('project', {})
            action = issue_data.get('action', 'unknown')
            
            # Solo procesar creación y actualización de issues
            if action not in ['open', 'update', 'close']:
                logger.info(f"Ignored GitLab issue action: {action}")
                return
            
            # Crear datos de workflow
            workflow_data = WorkflowData({
                'source': 'gitlab',
                'action': action,
                'title': issue_data.get('title'),
                'description': issue_data.get('description', ''),
                'state': issue_data.get('state'),
                'gitlab_issue_id': issue_data.get('iid'),
                'gitlab_project_id': project_data.get('id'),
                'gitlab_issue_web_url': issue_data.get('url'),
                'labels': [label.get('title') for label in data.get('labels', [])],
                'created_at': issue_data.get('created_at'),
                'updated_at': issue_data.get('updated_at')
            })
            
            # Buscar workflows que manejen este evento
            await self._execute_matching_workflows('gitlab', workflow_data)
            
        except Exception as e:
            logger.error(f"Error processing GitLab issue event: {str(e)}")
    
    async def _process_taiga_issue_event(self, data: Dict[str, Any]):
        """Procesar evento de issue de Taiga"""
        try:
            # Extraer información del issue
            issue_data = data.get('data', {})
            action = data.get('action', 'unknown')
            
            # Solo procesar creación y actualización de issues
            if action not in ['create', 'change', 'delete']:
                logger.info(f"Ignored Taiga issue action: {action}")
                return
            
            # Crear datos de workflow
            workflow_data = WorkflowData({
                'source': 'taiga',
                'action': action,
                'title': issue_data.get('subject'),
                'subject': issue_data.get('subject'),
                'description': issue_data.get('description', ''),
                'status': issue_data.get('status_extra_info', {}).get('name'),
                'taiga_issue_id': issue_data.get('id'),
                'taiga_issue_ref': issue_data.get('ref'),
                'taiga_project_id': issue_data.get('project'),
                'tags': issue_data.get('tags', []),
                'created_date': issue_data.get('created_date'),
                'modified_date': issue_data.get('modified_date')
            })
            
            # Buscar workflows que manejen este evento
            await self._execute_matching_workflows('taiga', workflow_data)
            
        except Exception as e:
            logger.error(f"Error processing Taiga issue event: {str(e)}")
    
    async def _execute_matching_workflows(self, source: str, workflow_data: WorkflowData):
        """Ejecutar workflows que coincidan con el evento"""
        try:
            # Obtener todos los workflows activos
            workflows_info = workflow_engine.list_workflows()
            
            for workflow_info in workflows_info:
                if not workflow_info['active']:
                    continue
                
                workflow = workflow_engine.get_workflow(workflow_info['id'])
                if not workflow:
                    continue
                
                # Verificar si el workflow maneja este tipo de fuente
                trigger_nodes = workflow.get_trigger_nodes()
                for trigger_node in trigger_nodes:
                    connector_type = trigger_node.connector_type
                    
                    # Ejecutar workflow si coincide la fuente
                    if (source == 'gitlab' and 'gitlab' in connector_type) or \
                       (source == 'taiga' and 'taiga' in connector_type):
                        
                        logger.info(f"Executing workflow {workflow.name} for {source} event")
                        
                        try:
                            result = await workflow_engine.execute_workflow(
                                workflow.id, 
                                workflow_data
                            )
                            logger.info(f"Workflow execution result: {result}")
                            
                        except Exception as e:
                            logger.error(f"Workflow execution failed: {str(e)}")
                            
        except Exception as e:
            logger.error(f"Error executing matching workflows: {str(e)}")


# Crear instancia global del manejador
webhook_handler = WebhookHandler()


def create_webhook_routes(app: FastAPI, secret_token: str = None):
    """Crear rutas de webhook en la aplicación FastAPI"""
    global webhook_handler
    webhook_handler = WebhookHandler(secret_token)
    
    @app.post("/webhook/gitlab")
    async def gitlab_webhook(request: Request, background_tasks: BackgroundTasks):
        """Endpoint para webhooks de GitLab"""
        return await webhook_handler.handle_gitlab_webhook(request, background_tasks)
    
    @app.post("/webhook/taiga")
    async def taiga_webhook(request: Request, background_tasks: BackgroundTasks):
        """Endpoint para webhooks de Taiga"""
        return await webhook_handler.handle_taiga_webhook(request, background_tasks)
    
    @app.get("/webhook/health")
    async def webhook_health():
        """Endpoint de salud para webhooks"""
        return {"status": "healthy", "webhooks": ["gitlab", "taiga"]}
    
    logger.info("Webhook routes created successfully")