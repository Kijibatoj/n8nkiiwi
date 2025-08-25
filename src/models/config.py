from pydantic import BaseModel, Field
from typing import Dict, Any, List, Optional
from datetime import datetime
import json


class ServiceConfig(BaseModel):
    """Configuración de servicio base"""
    name: str
    type: str
    url: str
    enabled: bool = True
    config: Dict[str, Any] = Field(default_factory=dict)
    
    class Config:
        extra = "allow"


class GitLabConfig(ServiceConfig):
    """Configuración específica de GitLab"""
    type: str = "gitlab"
    token: str
    project_id: Optional[str] = None
    
    def __init__(self, **data):
        if 'type' not in data:
            data['type'] = 'gitlab'
        super().__init__(**data)


class TaigaConfig(ServiceConfig):
    """Configuración específica de Taiga"""
    type: str = "taiga"
    username: str
    password: str
    project_id: Optional[str] = None
    
    def __init__(self, **data):
        if 'type' not in data:
            data['type'] = 'taiga'
        super().__init__(**data)


class WorkflowNodeConfig(BaseModel):
    """Configuración de nodo de workflow"""
    id: str
    name: str
    type: str  # trigger, action, condition, transform
    connector_type: str
    parameters: Dict[str, Any] = Field(default_factory=dict)
    position: Dict[str, int] = Field(default_factory=dict)
    connections: List[str] = Field(default_factory=list)


class WorkflowConfig(BaseModel):
    """Configuración completa de workflow"""
    id: str
    name: str
    description: Optional[str] = None
    active: bool = True
    nodes: List[WorkflowNodeConfig] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class SyncPairConfig(BaseModel):
    """Configuración de par de sincronización"""
    id: str
    name: str
    source_service: str
    source_project_id: str
    target_service: str  
    target_project_id: str
    bidirectional: bool = True
    active: bool = True
    workflows: Dict[str, str] = Field(default_factory=dict)  # workflow_ids
    created_at: datetime = Field(default_factory=datetime.now)
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


class SystemConfig(BaseModel):
    """Configuración completa del sistema"""
    services: Dict[str, ServiceConfig] = Field(default_factory=dict)
    workflows: Dict[str, WorkflowConfig] = Field(default_factory=dict)
    sync_pairs: Dict[str, SyncPairConfig] = Field(default_factory=dict)
    
    # Configuración global
    webhook_base_url: str = "http://localhost:8000"
    webhook_secret: Optional[str] = None
    database_url: str = "sqlite:///./workflow_engine.db"
    log_level: str = "INFO"
    
    def add_service(self, service: ServiceConfig):
        """Añadir servicio a la configuración"""
        self.services[service.name] = service
    
    def add_workflow(self, workflow: WorkflowConfig):
        """Añadir workflow a la configuración"""
        self.workflows[workflow.id] = workflow
        workflow.updated_at = datetime.now()
    
    def add_sync_pair(self, sync_pair: SyncPairConfig):
        """Añadir par de sincronización"""
        self.sync_pairs[sync_pair.id] = sync_pair
    
    def get_service_config(self, service_name: str) -> Optional[ServiceConfig]:
        """Obtener configuración de servicio"""
        return self.services.get(service_name)
    
    def get_gitlab_config(self, service_name: str) -> Optional[Dict[str, Any]]:
        """Obtener configuración de GitLab como dict"""
        service = self.get_service_config(service_name)
        if service and service.type == 'gitlab':
            return {
                'url': service.url,
                'token': service.config.get('token', getattr(service, 'token', None))
            }
        return None
    
    def get_taiga_config(self, service_name: str) -> Optional[Dict[str, Any]]:
        """Obtener configuración de Taiga como dict"""
        service = self.get_service_config(service_name)
        if service and service.type == 'taiga':
            return {
                'url': service.url,
                'username': service.config.get('username', getattr(service, 'username', None)),
                'password': service.config.get('password', getattr(service, 'password', None))
            }
        return None
    
    def to_json(self) -> str:
        """Exportar configuración a JSON"""
        return self.json(indent=2)
    
    @classmethod
    def from_json(cls, json_str: str) -> 'SystemConfig':
        """Importar configuración desde JSON"""
        return cls.parse_raw(json_str)
    
    def save_to_file(self, file_path: str):
        """Guardar configuración en archivo"""
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(self.to_json())
    
    @classmethod
    def load_from_file(cls, file_path: str) -> 'SystemConfig':
        """Cargar configuración desde archivo"""
        with open(file_path, 'r', encoding='utf-8') as f:
            return cls.from_json(f.read())


# Configuración predefinida para GitLab-Taiga sync
def create_gitlab_taiga_sync_config(
    gitlab_url: str,
    gitlab_token: str,
    gitlab_project_id: str,
    taiga_url: str,
    taiga_username: str,
    taiga_password: str,
    taiga_project_id: str,
    webhook_base_url: str = "http://localhost:8000"
) -> SystemConfig:
    """Crear configuración preconfigurada para sincronización GitLab-Taiga"""
    
    config = SystemConfig(webhook_base_url=webhook_base_url)
    
    # Configurar GitLab
    gitlab_config = GitLabConfig(
        name="gitlab",
        url=gitlab_url,
        token=gitlab_token,
        project_id=gitlab_project_id
    )
    config.add_service(gitlab_config)
    
    # Configurar Taiga
    taiga_config = TaigaConfig(
        name="taiga",
        url=taiga_url,
        username=taiga_username,
        password=taiga_password,
        project_id=taiga_project_id
    )
    config.add_service(taiga_config)
    
    # Crear par de sincronización
    sync_pair = SyncPairConfig(
        id="gitlab_taiga_sync",
        name="GitLab-Taiga Issue Sync",
        source_service="gitlab",
        source_project_id=gitlab_project_id,
        target_service="taiga",
        target_project_id=taiga_project_id,
        bidirectional=True
    )
    config.add_sync_pair(sync_pair)
    
    return config