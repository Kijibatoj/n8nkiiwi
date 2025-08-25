import asyncio
import logging
from typing import Dict, Any, Optional
from ..core.workflow_engine import (
    workflow_engine, Workflow, Node, NodeType, WorkflowData
)
from ..connectors.gitlab_connector import GitLabConnector, GitLabWebhookTrigger
from ..connectors.taiga_connector import TaigaConnector, TaigaWebhookTrigger

logger = logging.getLogger(__name__)


class IssueSyncWorkflowManager:
    """Gestor de workflows para sincronización bidireccional de issues entre GitLab y Taiga"""
    
    def __init__(self):
        self.gitlab_config = {}
        self.taiga_config = {}
        self._register_connectors()
    
    def _register_connectors(self):
        """Registrar conectores en el motor de workflow"""
        workflow_engine.register_connector('gitlab', GitLabConnector)
        workflow_engine.register_connector('gitlab_webhook', GitLabWebhookTrigger)
        workflow_engine.register_connector('taiga', TaigaConnector)
        workflow_engine.register_connector('taiga_webhook', TaigaWebhookTrigger)
    
    def configure_services(self, gitlab_config: Dict[str, Any], taiga_config: Dict[str, Any]):
        """Configurar servicios GitLab y Taiga"""
        self.gitlab_config = gitlab_config
        self.taiga_config = taiga_config
        logger.info("Services configured successfully")
    
    async def create_gitlab_to_taiga_sync(self, 
                                        gitlab_project_id: str, 
                                        taiga_project_id: str,
                                        webhook_url: str = None) -> Workflow:
        """Crear workflow de sincronización de GitLab a Taiga"""
        
        workflow = workflow_engine.create_workflow("GitLab to Taiga Issue Sync")
        
        # Nodo trigger: Webhook de GitLab
        trigger_params = {
            **self.gitlab_config,
            'project_id': gitlab_project_id,
            'webhook_url': webhook_url,
            'events': ['issues_events']
        }
        
        trigger_node = Node(
            id="gitlab_trigger",
            name="GitLab Issue Webhook",
            type=NodeType.TRIGGER,
            connector_type="gitlab_webhook",
            parameters=trigger_params,
            connections=["condition_node"]
        )
        
        # Nodo condición: Verificar si es creación de issue
        condition_node = Node(
            id="condition_node",
            name="Check Issue Action",
            type=NodeType.CONDITION,
            connector_type="gitlab_webhook",
            parameters={'check_action': 'open'},
            connections=["transform_node"]
        )
        
        # Nodo transformación: Mapear datos de GitLab a Taiga
        transform_node = Node(
            id="transform_node",
            name="Transform GitLab to Taiga",
            type=NodeType.TRANSFORM,
            connector_type="gitlab",
            parameters={'transform_type': 'gitlab_to_taiga'},
            connections=["taiga_action"]
        )
        
        # Nodo acción: Crear issue en Taiga
        action_params = {
            **self.taiga_config,
            'action': 'create_issue',
            'project_id': taiga_project_id
        }
        
        taiga_action = Node(
            id="taiga_action",
            name="Create Taiga Issue",
            type=NodeType.ACTION,
            connector_type="taiga",
            parameters=action_params
        )
        
        # Añadir nodos al workflow
        workflow.add_node(trigger_node)
        workflow.add_node(condition_node)
        workflow.add_node(transform_node)
        workflow.add_node(taiga_action)
        
        logger.info(f"Created GitLab to Taiga sync workflow: {workflow.id}")
        return workflow
    
    async def create_taiga_to_gitlab_sync(self, 
                                        taiga_project_id: str, 
                                        gitlab_project_id: str,
                                        webhook_url: str = None) -> Workflow:
        """Crear workflow de sincronización de Taiga a GitLab"""
        
        workflow = workflow_engine.create_workflow("Taiga to GitLab Issue Sync")
        
        # Nodo trigger: Webhook de Taiga
        trigger_params = {
            **self.taiga_config,
            'project_id': taiga_project_id,
            'webhook_url': webhook_url
        }
        
        trigger_node = Node(
            id="taiga_trigger",
            name="Taiga Issue Webhook",
            type=NodeType.TRIGGER,
            connector_type="taiga_webhook",
            parameters=trigger_params,
            connections=["condition_node"]
        )
        
        # Nodo condición: Verificar si es creación de issue
        condition_node = Node(
            id="condition_node",
            name="Check Issue Action",
            type=NodeType.CONDITION,
            connector_type="taiga_webhook",
            parameters={'check_action': 'create'},
            connections=["transform_node"]
        )
        
        # Nodo transformación: Mapear datos de Taiga a GitLab
        transform_node = Node(
            id="transform_node",
            name="Transform Taiga to GitLab",
            type=NodeType.TRANSFORM,
            connector_type="taiga",
            parameters={'transform_type': 'taiga_to_gitlab'},
            connections=["gitlab_action"]
        )
        
        # Nodo acción: Crear issue en GitLab
        action_params = {
            **self.gitlab_config,
            'action': 'create_issue',
            'project_id': gitlab_project_id
        }
        
        gitlab_action = Node(
            id="gitlab_action",
            name="Create GitLab Issue",
            type=NodeType.ACTION,
            connector_type="gitlab",
            parameters=action_params
        )
        
        # Añadir nodos al workflow
        workflow.add_node(trigger_node)
        workflow.add_node(condition_node)
        workflow.add_node(transform_node)
        workflow.add_node(gitlab_action)
        
        logger.info(f"Created Taiga to GitLab sync workflow: {workflow.id}")
        return workflow
    
    async def create_bidirectional_sync(self, 
                                      gitlab_project_id: str, 
                                      taiga_project_id: str,
                                      base_webhook_url: str) -> Dict[str, str]:
        """Crear sincronización bidireccional completa"""
        
        # URLs específicas para cada webhook
        gitlab_webhook_url = f"{base_webhook_url}/webhook/gitlab"
        taiga_webhook_url = f"{base_webhook_url}/webhook/taiga"
        
        # Crear workflow GitLab -> Taiga
        gitlab_to_taiga = await self.create_gitlab_to_taiga_sync(
            gitlab_project_id, 
            taiga_project_id, 
            gitlab_webhook_url
        )
        
        # Crear workflow Taiga -> GitLab
        taiga_to_gitlab = await self.create_taiga_to_gitlab_sync(
            taiga_project_id, 
            gitlab_project_id, 
            taiga_webhook_url
        )
        
        logger.info("Bidirectional sync workflows created successfully")
        
        return {
            'gitlab_to_taiga_workflow_id': gitlab_to_taiga.id,
            'taiga_to_gitlab_workflow_id': taiga_to_gitlab.id,
            'gitlab_webhook_url': gitlab_webhook_url,
            'taiga_webhook_url': taiga_webhook_url
        }
    
    async def sync_existing_issues(self, gitlab_project_id: str, taiga_project_id: str) -> Dict[str, Any]:
        """Sincronizar issues existentes"""
        results = {
            'gitlab_to_taiga': {'synced': 0, 'errors': []},
            'taiga_to_gitlab': {'synced': 0, 'errors': []}
        }
        
        try:
            # Crear conectores
            gitlab_conn = GitLabConnector(**self.gitlab_config)
            taiga_conn = TaigaConnector(**self.taiga_config)
            
            # Obtener issues de GitLab
            gitlab_data = WorkflowData()
            gitlab_issues_result = await gitlab_conn.execute_action(
                {'action': 'list_issues', 'project_id': gitlab_project_id},
                gitlab_data
            )
            
            # Obtener issues de Taiga
            taiga_data = WorkflowData()
            taiga_issues_result = await taiga_conn.execute_action(
                {'action': 'list_issues', 'project_id': taiga_project_id},
                taiga_data
            )
            
            gitlab_issues = gitlab_issues_result.get('issues', [])
            taiga_issues = taiga_issues_result.get('issues', [])
            
            # Mapear issues existentes para evitar duplicados
            existing_taiga_titles = {issue['subject'] for issue in taiga_issues}
            existing_gitlab_titles = {issue['title'] for issue in gitlab_issues}
            
            # Sincronizar GitLab -> Taiga
            for gitlab_issue in gitlab_issues:
                if gitlab_issue['title'] not in existing_taiga_titles:
                    try:
                        sync_data = WorkflowData({
                            'title': gitlab_issue['title'],
                            'description': f"Synced from GitLab: {gitlab_issue['gitlab_issue_web_url']}\n\n{gitlab_issue['description']}"
                        })
                        
                        await taiga_conn.execute_action(
                            {
                                'action': 'create_issue',
                                'project_id': taiga_project_id,
                                'subject': gitlab_issue['title'],
                                'description': sync_data.get('description')
                            },
                            sync_data
                        )
                        
                        results['gitlab_to_taiga']['synced'] += 1
                        
                    except Exception as e:
                        error_msg = f"Failed to sync GitLab issue {gitlab_issue['gitlab_issue_id']}: {str(e)}"
                        logger.error(error_msg)
                        results['gitlab_to_taiga']['errors'].append(error_msg)
            
            # Sincronizar Taiga -> GitLab
            for taiga_issue in taiga_issues:
                if taiga_issue['subject'] not in existing_gitlab_titles:
                    try:
                        sync_data = WorkflowData({
                            'title': taiga_issue['subject'],
                            'description': f"Synced from Taiga: {taiga_issue['permalink']}\n\n{taiga_issue['description']}"
                        })
                        
                        await gitlab_conn.execute_action(
                            {
                                'action': 'create_issue',
                                'project_id': gitlab_project_id,
                                'title': taiga_issue['subject'],
                                'description': sync_data.get('description')
                            },
                            sync_data
                        )
                        
                        results['taiga_to_gitlab']['synced'] += 1
                        
                    except Exception as e:
                        error_msg = f"Failed to sync Taiga issue {taiga_issue['taiga_issue_id']}: {str(e)}"
                        logger.error(error_msg)
                        results['taiga_to_gitlab']['errors'].append(error_msg)
            
            logger.info(f"Existing issues sync completed: {results}")
            return results
            
        except Exception as e:
            logger.error(f"Failed to sync existing issues: {str(e)}")
            raise
    
    async def test_sync_workflow(self, workflow_id: str, test_data: Dict[str, Any] = None) -> Dict[str, Any]:
        """Probar workflow de sincronización"""
        
        if not test_data:
            test_data = {
                'title': 'Test Issue Sync',
                'description': 'This is a test issue for workflow validation',
                'action': 'opened'
            }
        
        workflow_data = WorkflowData(test_data)
        result = await workflow_engine.execute_workflow(workflow_id, workflow_data)
        
        logger.info(f"Workflow test completed: {result}")
        return result
    
    def get_sync_status(self) -> Dict[str, Any]:
        """Obtener estado de sincronización"""
        workflows = workflow_engine.list_workflows()
        sync_workflows = [w for w in workflows if 'Sync' in w['name']]
        
        return {
            'total_workflows': len(workflows),
            'sync_workflows': len(sync_workflows),
            'workflows': sync_workflows,
            'engine_status': 'active' if workflow_engine.workflows else 'inactive'
        }


# Instancia global del gestor de sincronización
issue_sync_manager = IssueSyncWorkflowManager()