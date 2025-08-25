import gitlab
import asyncio
from typing import Dict, Any, Optional, List
from ..core.base_connector import ActionConnector, TriggerConnector
from ..core.workflow_engine import WorkflowData
import logging

logger = logging.getLogger(__name__)


class GitLabConnector(ActionConnector):
    """Conector para GitLab API"""
    
    def __init__(self, **config):
        super().__init__(**config)
        self.validate_required_config(['url', 'token'])
        self.client = None
        self._connect()
    
    def _connect(self):
        """Conectar a GitLab"""
        try:
            self.client = gitlab.Gitlab(
                url=self.get_config('url'),
                private_token=self.get_config('token')
            )
            self.client.auth()
            self.logger.info("Connected to GitLab successfully")
        except Exception as e:
            self.logger.error(f"Failed to connect to GitLab: {str(e)}")
            raise
    
    async def test_connection(self) -> bool:
        """Probar conexión a GitLab"""
        try:
            if not self.client:
                self._connect()
            
            # Realizar una consulta simple para verificar la conexión
            user = self.client.user
            self.logger.info(f"GitLab connection test successful. User: {user.name}")
            return True
        except Exception as e:
            self.logger.error(f"GitLab connection test failed: {str(e)}")
            return False
    
    async def execute_action(self, parameters: Dict[str, Any], data: WorkflowData) -> Optional[Dict[str, Any]]:
        """Ejecutar acción en GitLab"""
        action = parameters.get('action')
        
        if action == 'create_issue':
            return await self._create_issue(parameters, data)
        elif action == 'update_issue':
            return await self._update_issue(parameters, data)
        elif action == 'get_issue':
            return await self._get_issue(parameters, data)
        elif action == 'list_issues':
            return await self._list_issues(parameters, data)
        elif action == 'close_issue':
            return await self._close_issue(parameters, data)
        else:
            raise ValueError(f"Unknown GitLab action: {action}")
    
    async def _create_issue(self, parameters: Dict[str, Any], data: WorkflowData) -> Dict[str, Any]:
        """Crear issue en GitLab"""
        try:
            project_id = parameters.get('project_id')
            title = parameters.get('title') or data.get('title')
            description = parameters.get('description') or data.get('description', '')
            labels = parameters.get('labels', [])
            assignee_ids = parameters.get('assignee_ids', [])
            
            if not project_id or not title:
                raise ValueError("project_id and title are required for creating issue")
            
            project = self.client.projects.get(project_id)
            
            issue_data = {
                'title': title,
                'description': description,
                'labels': labels
            }
            
            if assignee_ids:
                issue_data['assignee_ids'] = assignee_ids
            
            issue = project.issues.create(issue_data)
            
            result = {
                'gitlab_issue_id': issue.iid,
                'gitlab_issue_web_url': issue.web_url,
                'gitlab_project_id': project_id,
                'title': issue.title,
                'description': issue.description,
                'state': issue.state,
                'created_at': issue.created_at
            }
            
            self.logger.info(f"Created GitLab issue: {issue.iid} in project {project_id}")
            return result
            
        except Exception as e:
            self.logger.error(f"Failed to create GitLab issue: {str(e)}")
            raise
    
    async def _update_issue(self, parameters: Dict[str, Any], data: WorkflowData) -> Dict[str, Any]:
        """Actualizar issue en GitLab"""
        try:
            project_id = parameters.get('project_id')
            issue_iid = parameters.get('issue_iid') or data.get('gitlab_issue_id')
            
            if not project_id or not issue_iid:
                raise ValueError("project_id and issue_iid are required for updating issue")
            
            project = self.client.projects.get(project_id)
            issue = project.issues.get(issue_iid)
            
            # Actualizar campos si se proporcionan
            update_data = {}
            if 'title' in parameters:
                update_data['title'] = parameters['title']
            if 'description' in parameters:
                update_data['description'] = parameters['description']
            if 'state_event' in parameters:
                update_data['state_event'] = parameters['state_event']
            if 'labels' in parameters:
                update_data['labels'] = parameters['labels']
            if 'assignee_ids' in parameters:
                update_data['assignee_ids'] = parameters['assignee_ids']
            
            if update_data:
                issue = issue.save()
                for key, value in update_data.items():
                    setattr(issue, key, value)
                issue.save()
            
            result = {
                'gitlab_issue_id': issue.iid,
                'gitlab_issue_web_url': issue.web_url,
                'gitlab_project_id': project_id,
                'title': issue.title,
                'description': issue.description,
                'state': issue.state,
                'updated_at': issue.updated_at
            }
            
            self.logger.info(f"Updated GitLab issue: {issue.iid} in project {project_id}")
            return result
            
        except Exception as e:
            self.logger.error(f"Failed to update GitLab issue: {str(e)}")
            raise
    
    async def _get_issue(self, parameters: Dict[str, Any], data: WorkflowData) -> Dict[str, Any]:
        """Obtener issue de GitLab"""
        try:
            project_id = parameters.get('project_id')
            issue_iid = parameters.get('issue_iid') or data.get('gitlab_issue_id')
            
            if not project_id or not issue_iid:
                raise ValueError("project_id and issue_iid are required for getting issue")
            
            project = self.client.projects.get(project_id)
            issue = project.issues.get(issue_iid)
            
            result = {
                'gitlab_issue_id': issue.iid,
                'gitlab_issue_web_url': issue.web_url,
                'gitlab_project_id': project_id,
                'title': issue.title,
                'description': issue.description,
                'state': issue.state,
                'labels': issue.labels,
                'created_at': issue.created_at,
                'updated_at': issue.updated_at,
                'author': {
                    'id': issue.author['id'],
                    'name': issue.author['name'],
                    'username': issue.author['username']
                } if issue.author else None
            }
            
            self.logger.info(f"Retrieved GitLab issue: {issue.iid} from project {project_id}")
            return result
            
        except Exception as e:
            self.logger.error(f"Failed to get GitLab issue: {str(e)}")
            raise
    
    async def _list_issues(self, parameters: Dict[str, Any], data: WorkflowData) -> Dict[str, Any]:
        """Listar issues de GitLab"""
        try:
            project_id = parameters.get('project_id')
            state = parameters.get('state', 'opened')
            labels = parameters.get('labels', [])
            
            if not project_id:
                raise ValueError("project_id is required for listing issues")
            
            project = self.client.projects.get(project_id)
            
            list_params = {'state': state}
            if labels:
                list_params['labels'] = labels
            
            issues = project.issues.list(**list_params)
            
            issues_data = []
            for issue in issues:
                issues_data.append({
                    'gitlab_issue_id': issue.iid,
                    'gitlab_issue_web_url': issue.web_url,
                    'title': issue.title,
                    'description': issue.description,
                    'state': issue.state,
                    'labels': issue.labels,
                    'created_at': issue.created_at,
                    'updated_at': issue.updated_at
                })
            
            result = {
                'gitlab_project_id': project_id,
                'issues': issues_data,
                'count': len(issues_data)
            }
            
            self.logger.info(f"Listed {len(issues_data)} GitLab issues from project {project_id}")
            return result
            
        except Exception as e:
            self.logger.error(f"Failed to list GitLab issues: {str(e)}")
            raise
    
    async def _close_issue(self, parameters: Dict[str, Any], data: WorkflowData) -> Dict[str, Any]:
        """Cerrar issue en GitLab"""
        try:
            project_id = parameters.get('project_id')
            issue_iid = parameters.get('issue_iid') or data.get('gitlab_issue_id')
            
            if not project_id or not issue_iid:
                raise ValueError("project_id and issue_iid are required for closing issue")
            
            project = self.client.projects.get(project_id)
            issue = project.issues.get(issue_iid)
            
            issue.state_event = 'close'
            issue.save()
            
            result = {
                'gitlab_issue_id': issue.iid,
                'gitlab_issue_web_url': issue.web_url,
                'gitlab_project_id': project_id,
                'title': issue.title,
                'state': 'closed',
                'updated_at': issue.updated_at
            }
            
            self.logger.info(f"Closed GitLab issue: {issue.iid} in project {project_id}")
            return result
            
        except Exception as e:
            self.logger.error(f"Failed to close GitLab issue: {str(e)}")
            raise


class GitLabWebhookTrigger(TriggerConnector):
    """Trigger para webhooks de GitLab"""
    
    def __init__(self, **config):
        super().__init__(**config)
        self.validate_required_config(['url', 'token'])
    
    async def test_connection(self) -> bool:
        """Probar conexión a GitLab"""
        gitlab_connector = GitLabConnector(**self.config)
        return await gitlab_connector.test_connection()
    
    async def execute_action(self, parameters: Dict[str, Any], data: WorkflowData) -> Optional[Dict[str, Any]]:
        """Los triggers no ejecutan acciones, solo pasan datos"""
        return data.payload
    
    async def setup_trigger(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Configurar webhook en GitLab"""
        try:
            project_id = parameters.get('project_id')
            webhook_url = parameters.get('webhook_url')
            events = parameters.get('events', ['issues_events'])
            
            if not project_id or not webhook_url:
                raise ValueError("project_id and webhook_url are required")
            
            client = gitlab.Gitlab(
                url=self.get_config('url'),
                private_token=self.get_config('token')
            )
            
            project = client.projects.get(project_id)
            
            hook_data = {
                'url': webhook_url,
                'issues_events': 'issues_events' in events,
                'merge_requests_events': 'merge_requests_events' in events,
                'push_events': 'push_events' in events,
                'wiki_page_events': 'wiki_page_events' in events,
                'token': parameters.get('secret_token', '')
            }
            
            hook = project.hooks.create(hook_data)
            
            self.logger.info(f"Created GitLab webhook: {hook.id} for project {project_id}")
            return {
                'webhook_id': hook.id,
                'webhook_url': hook.url,
                'project_id': project_id
            }
            
        except Exception as e:
            self.logger.error(f"Failed to setup GitLab webhook: {str(e)}")
            raise
    
    async def cleanup_trigger(self, trigger_id: str) -> bool:
        """Eliminar webhook de GitLab"""
        try:
            # El trigger_id debe contener project_id y webhook_id
            parts = trigger_id.split(':')
            if len(parts) != 2:
                raise ValueError("Invalid trigger_id format. Expected: project_id:webhook_id")
            
            project_id, webhook_id = parts
            
            client = gitlab.Gitlab(
                url=self.get_config('url'),
                private_token=self.get_config('token')
            )
            
            project = client.projects.get(project_id)
            hook = project.hooks.get(webhook_id)
            hook.delete()
            
            self.logger.info(f"Deleted GitLab webhook: {webhook_id} from project {project_id}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to cleanup GitLab webhook: {str(e)}")
            return False