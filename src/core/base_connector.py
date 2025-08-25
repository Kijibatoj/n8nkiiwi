from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)


class BaseConnector(ABC):
    """Conector base para todos los servicios (GitLab, Taiga, etc.)"""
    
    def __init__(self, **config):
        self.config = config
        self.logger = logging.getLogger(f"{self.__class__.__module__}.{self.__class__.__name__}")
    
    @abstractmethod
    async def test_connection(self) -> bool:
        """Probar conexión al servicio"""
        pass
    
    @abstractmethod
    async def execute_action(self, parameters: Dict[str, Any], data: Any) -> Optional[Dict[str, Any]]:
        """Ejecutar acción del conector"""
        pass
    
    async def evaluate_condition(self, parameters: Dict[str, Any], data: Any) -> bool:
        """Evaluar condición (opcional, por defecto True)"""
        return True
    
    async def transform_data(self, parameters: Dict[str, Any], data: Any) -> Dict[str, Any]:
        """Transformar datos (opcional, por defecto retorna los datos sin cambios)"""
        return data.payload if hasattr(data, 'payload') else {}
    
    def get_config(self, key: str, default=None):
        """Obtener valor de configuración"""
        return self.config.get(key, default)
    
    def validate_required_config(self, required_keys: list):
        """Validar que existen las claves requeridas en la configuración"""
        missing_keys = []
        for key in required_keys:
            if key not in self.config or not self.config[key]:
                missing_keys.append(key)
        
        if missing_keys:
            raise ValueError(f"Missing required configuration keys: {', '.join(missing_keys)}")


class TriggerConnector(BaseConnector):
    """Conector base para triggers (webhooks, polling, etc.)"""
    
    @abstractmethod
    async def setup_trigger(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Configurar trigger"""
        pass
    
    @abstractmethod
    async def cleanup_trigger(self, trigger_id: str) -> bool:
        """Limpiar trigger"""
        pass


class ActionConnector(BaseConnector):
    """Conector base para acciones"""
    
    @abstractmethod
    async def execute_action(self, parameters: Dict[str, Any], data: Any) -> Optional[Dict[str, Any]]:
        """Ejecutar acción"""
        pass