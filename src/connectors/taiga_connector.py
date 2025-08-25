import requests
import asyncio
import aiohttp
from typing import Dict, Any, Optional, List
from ..core.base_connector import ActionConnector, TriggerConnector
from ..core.workflow_engine import WorkflowData
import logging
import json

logger = logging.getLogger(__name__)


class TaigaConnector(ActionConnector):
    """Conector para Taiga API"""
    
    def __init__(self, **config):
        super().__init__(**config)
        self.validate_required_config(['url', 'username', 'password'])
        self.session = None
        self.auth_token = None
        self.base_url = self.get_config('url')
        
    async def _authenticate(self):
        """Autenticar con Taiga"""
        if self.auth_token:
            return
            
        auth_data = {
            'type': 'normal',
            'username': self.get_config('username'),
            'password': self.get_config('password')
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(f"{self.base_url}/auth", json=auth_data) as response:
                    if response.status == 200:
                        data = await response.json()
                        self.auth_token = data.get('auth_token')
                        self.logger.info("Authenticated with Taiga successfully")
                    else:
                        raise Exception(f"Taiga authentication failed: {response.status}")
        except Exception as e:
            self.logger.error(f"Failed to authenticate with Taiga: {str(e)}")
            raise
    
    async def test_connection(self) -> bool:
        """Probar conexión a Taiga"""
        try:
            await self._authenticate()
            
            # Probar obtener el usuario actual
            headers = {'Authorization': f'Bearer {self.auth_token}'}
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.base_url}/users/me", headers=headers) as response:
                    if response.status == 200:
                        user_data = await response.json()
                        self.logger.info(f"Taiga connection test successful. User: {user_data.get('full_name')}")
                        return True
                    else:
                        return False
                        
        except Exception as e:
            self.logger.error(f"Taiga connection test failed: {str(e)}")
            return False
    
    async def execute_action(self, parameters: Dict[str, Any], data: WorkflowData) -> Optional[Dict[str, Any]]:
        """Ejecutar acción en Taiga"""
        await self._authenticate()
        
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
            raise ValueError(f"Unknown Taiga action: {action}")
    
    async def _create_issue(self, parameters: Dict[str, Any], data: WorkflowData) -> Dict[str, Any]:
        """Crear issue en Taiga"""
        try:
            project_id = parameters.get('project_id')
            subject = parameters.get('subject') or data.get('title') or data.get('subject')
            description = parameters.get('description') or data.get('description', '')
            type_id = parameters.get('type_id', 1)  # Default issue type
            status_id = parameters.get('status_id', 1)  # Default status
            priority_id = parameters.get('priority_id', 3)  # Default priority
            severity_id = parameters.get('severity_id', 3)  # Default severity
            assigned_to = parameters.get('assigned_to')
            tags = parameters.get('tags', [])
            
            if not project_id or not subject:
                raise ValueError("project_id and subject are required for creating issue")
            
            issue_data = {
                'project': project_id,
                'subject': subject,
                'description': description,
                'type': type_id,
                'status': status_id,
                'priority': priority_id,
                'severity': severity_id,
                'tags': tags
            }
            
            if assigned_to:
                issue_data['assigned_to'] = assigned_to
            
            headers = {
                'Authorization': f'Bearer {self.auth_token}',
                'Content-Type': 'application/json'
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.post(f"{self.base_url}/issues", 
                                      json=issue_data, 
                                      headers=headers) as response:
                    if response.status == 201:
                        issue = await response.json()
                        
                        result = {
                            'taiga_issue_id': issue.get('id'),
                            'taiga_issue_ref': issue.get('ref'),
                            'taiga_project_id': project_id,
                            'subject': issue.get('subject'),
                            'description': issue.get('description'),
                            'status': issue.get('status_extra_info', {}).get('name', 'Unknown'),
                            'created_date': issue.get('created_date'),
                            'permalink': f"{self.base_url.replace('/api/v1', '')}/project/{issue.get('project_extra_info', {}).get('slug', '')}/issue/{issue.get('ref')}"
                        }
                        
                        self.logger.info(f"Created Taiga issue: {issue.get('ref')} in project {project_id}")
                        return result
                    else:
                        error_text = await response.text()
                        raise Exception(f"Failed to create Taiga issue: {response.status} - {error_text}")
                        
        except Exception as e:
            self.logger.error(f"Failed to create Taiga issue: {str(e)}")
            raise
    
    async def _update_issue(self, parameters: Dict[str, Any], data: WorkflowData) -> Dict[str, Any]:
        """Actualizar issue en Taiga"""
        try:
            issue_id = parameters.get('issue_id') or data.get('taiga_issue_id')
            
            if not issue_id:
                raise ValueError("issue_id is required for updating issue")
            
            # Primero obtenemos la issue actual para preservar campos no modificados
            headers = {'Authorization': f'Bearer {self.auth_token}'}
            
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.base_url}/issues/{issue_id}", headers=headers) as response:
                    if response.status != 200:
                        raise Exception(f"Failed to get Taiga issue {issue_id}")
                    
                    current_issue = await response.json()
                    version = current_issue.get('version')
                    
                    # Preparar datos de actualización
                    update_data = {'version': version}
                    
                    if 'subject' in parameters:
                        update_data['subject'] = parameters['subject']
                    if 'description' in parameters:
                        update_data['description'] = parameters['description']
                    if 'status_id' in parameters:
                        update_data['status'] = parameters['status_id']
                    if 'assigned_to' in parameters:
                        update_data['assigned_to'] = parameters['assigned_to']
                    if 'tags' in parameters:
                        update_data['tags'] = parameters['tags']
                    
                    headers['Content-Type'] = 'application/json'
                    
                    async with session.patch(f"{self.base_url}/issues/{issue_id}", 
                                           json=update_data, 
                                           headers=headers) as update_response:
                        if update_response.status == 200:
                            updated_issue = await update_response.json()
                            
                            result = {
                                'taiga_issue_id': updated_issue.get('id'),
                                'taiga_issue_ref': updated_issue.get('ref'),
                                'taiga_project_id': updated_issue.get('project'),
                                'subject': updated_issue.get('subject'),
                                'description': updated_issue.get('description'),
                                'status': updated_issue.get('status_extra_info', {}).get('name', 'Unknown'),
                                'modified_date': updated_issue.get('modified_date'),
                                'permalink': f"{self.base_url.replace('/api/v1', '')}/project/{updated_issue.get('project_extra_info', {}).get('slug', '')}/issue/{updated_issue.get('ref')}"
                            }
                            
                            self.logger.info(f"Updated Taiga issue: {updated_issue.get('ref')}")
                            return result
                        else:
                            error_text = await update_response.text()
                            raise Exception(f"Failed to update Taiga issue: {update_response.status} - {error_text}")
                            
        except Exception as e:
            self.logger.error(f"Failed to update Taiga issue: {str(e)}")
            raise
    
    async def _get_issue(self, parameters: Dict[str, Any], data: WorkflowData) -> Dict[str, Any]:
        """Obtener issue de Taiga"""
        try:
            issue_id = parameters.get('issue_id') or data.get('taiga_issue_id')
            
            if not issue_id:
                raise ValueError("issue_id is required for getting issue")
            
            headers = {'Authorization': f'Bearer {self.auth_token}'}
            
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.base_url}/issues/{issue_id}", headers=headers) as response:
                    if response.status == 200:
                        issue = await response.json()
                        
                        result = {
                            'taiga_issue_id': issue.get('id'),
                            'taiga_issue_ref': issue.get('ref'),
                            'taiga_project_id': issue.get('project'),
                            'subject': issue.get('subject'),
                            'description': issue.get('description'),
                            'status': issue.get('status_extra_info', {}).get('name', 'Unknown'),
                            'type': issue.get('type_extra_info', {}).get('name', 'Unknown'),
                            'priority': issue.get('priority_extra_info', {}).get('name', 'Unknown'),
                            'severity': issue.get('severity_extra_info', {}).get('name', 'Unknown'),
                            'tags': issue.get('tags', []),
                            'created_date': issue.get('created_date'),
                            'modified_date': issue.get('modified_date'),
                            'permalink': f"{self.base_url.replace('/api/v1', '')}/project/{issue.get('project_extra_info', {}).get('slug', '')}/issue/{issue.get('ref')}",
                            'owner': {
                                'id': issue.get('owner_extra_info', {}).get('id'),
                                'full_name': issue.get('owner_extra_info', {}).get('full_name'),
                                'username': issue.get('owner_extra_info', {}).get('username')
                            } if issue.get('owner_extra_info') else None
                        }
                        
                        self.logger.info(f"Retrieved Taiga issue: {issue.get('ref')}")
                        return result
                    else:
                        error_text = await response.text()
                        raise Exception(f"Failed to get Taiga issue: {response.status} - {error_text}")
                        
        except Exception as e:
            self.logger.error(f"Failed to get Taiga issue: {str(e)}")
            raise
    
    async def _list_issues(self, parameters: Dict[str, Any], data: WorkflowData) -> Dict[str, Any]:
        """Listar issues de Taiga"""
        try:
            project_id = parameters.get('project_id')
            status_id = parameters.get('status_id')
            assigned_to = parameters.get('assigned_to')
            tags = parameters.get('tags', [])
            
            if not project_id:
                raise ValueError("project_id is required for listing issues")
            
            # Construir parámetros de consulta
            query_params = {'project': project_id}
            if status_id:
                query_params['status'] = status_id
            if assigned_to:
                query_params['assigned_to'] = assigned_to
            if tags:
                query_params['tags'] = ','.join(tags)
            
            headers = {'Authorization': f'Bearer {self.auth_token}'}
            
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.base_url}/issues", 
                                     headers=headers, 
                                     params=query_params) as response:
                    if response.status == 200:
                        issues = await response.json()
                        
                        issues_data = []
                        for issue in issues:
                            issues_data.append({
                                'taiga_issue_id': issue.get('id'),
                                'taiga_issue_ref': issue.get('ref'),
                                'subject': issue.get('subject'),
                                'description': issue.get('description'),
                                'status': issue.get('status_extra_info', {}).get('name', 'Unknown'),
                                'type': issue.get('type_extra_info', {}).get('name', 'Unknown'),
                                'tags': issue.get('tags', []),
                                'created_date': issue.get('created_date'),
                                'modified_date': issue.get('modified_date'),
                                'permalink': f"{self.base_url.replace('/api/v1', '')}/project/{issue.get('project_extra_info', {}).get('slug', '')}/issue/{issue.get('ref')}"
                            })
                        
                        result = {
                            'taiga_project_id': project_id,
                            'issues': issues_data,
                            'count': len(issues_data)
                        }
                        
                        self.logger.info(f"Listed {len(issues_data)} Taiga issues from project {project_id}")
                        return result
                    else:
                        error_text = await response.text()
                        raise Exception(f"Failed to list Taiga issues: {response.status} - {error_text}")
                        
        except Exception as e:
            self.logger.error(f"Failed to list Taiga issues: {str(e)}")
            raise
    
    async def _close_issue(self, parameters: Dict[str, Any], data: WorkflowData) -> Dict[str, Any]:
        """Cerrar issue en Taiga"""
        try:
            issue_id = parameters.get('issue_id') or data.get('taiga_issue_id')
            closed_status_id = parameters.get('closed_status_id', 4)  # Assuming status 4 is "closed"
            
            if not issue_id:
                raise ValueError("issue_id is required for closing issue")
            
            # Actualizar el status a cerrado
            close_params = {
                'status_id': closed_status_id
            }
            
            return await self._update_issue(close_params, WorkflowData({'taiga_issue_id': issue_id}))
            
        except Exception as e:
            self.logger.error(f"Failed to close Taiga issue: {str(e)}")
            raise


class TaigaWebhookTrigger(TriggerConnector):
    """Trigger para webhooks de Taiga"""
    
    def __init__(self, **config):
        super().__init__(**config)
        self.validate_required_config(['url', 'username', 'password'])
    
    async def test_connection(self) -> bool:
        """Probar conexión a Taiga"""
        taiga_connector = TaigaConnector(**self.config)
        return await taiga_connector.test_connection()
    
    async def execute_action(self, parameters: Dict[str, Any], data: WorkflowData) -> Optional[Dict[str, Any]]:
        """Los triggers no ejecutan acciones, solo pasan datos"""
        return data.payload
    
    async def setup_trigger(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Configurar webhook en Taiga"""
        try:
            project_id = parameters.get('project_id')
            webhook_url = parameters.get('webhook_url')
            webhook_key = parameters.get('webhook_key', '')
            
            if not project_id or not webhook_url:
                raise ValueError("project_id and webhook_url are required")
            
            # Autenticar
            connector = TaigaConnector(**self.config)
            await connector._authenticate()
            
            webhook_data = {
                'project': project_id,
                'name': f'Workflow Webhook {webhook_url}',
                'url': webhook_url,
                'key': webhook_key
            }
            
            headers = {
                'Authorization': f'Bearer {connector.auth_token}',
                'Content-Type': 'application/json'
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.post(f"{connector.base_url}/webhooks", 
                                      json=webhook_data, 
                                      headers=headers) as response:
                    if response.status == 201:
                        webhook = await response.json()
                        
                        self.logger.info(f"Created Taiga webhook: {webhook.get('id')} for project {project_id}")
                        return {
                            'webhook_id': webhook.get('id'),
                            'webhook_url': webhook.get('url'),
                            'project_id': project_id
                        }
                    else:
                        error_text = await response.text()
                        raise Exception(f"Failed to create Taiga webhook: {response.status} - {error_text}")
                        
        except Exception as e:
            self.logger.error(f"Failed to setup Taiga webhook: {str(e)}")
            raise
    
    async def cleanup_trigger(self, trigger_id: str) -> bool:
        """Eliminar webhook de Taiga"""
        try:
            # El trigger_id debe ser el webhook_id
            webhook_id = trigger_id
            
            # Autenticar
            connector = TaigaConnector(**self.config)
            await connector._authenticate()
            
            headers = {'Authorization': f'Bearer {connector.auth_token}'}
            
            async with aiohttp.ClientSession() as session:
                async with session.delete(f"{connector.base_url}/webhooks/{webhook_id}", 
                                        headers=headers) as response:
                    if response.status == 204:
                        self.logger.info(f"Deleted Taiga webhook: {webhook_id}")
                        return True
                    else:
                        self.logger.error(f"Failed to delete Taiga webhook: {response.status}")
                        return False
                        
        except Exception as e:
            self.logger.error(f"Failed to cleanup Taiga webhook: {str(e)}")
            return False