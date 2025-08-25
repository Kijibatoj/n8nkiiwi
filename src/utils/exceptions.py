"""
Excepciones personalizadas para el sistema de workflow
"""


class WorkflowEngineException(Exception):
    """Excepción base para el motor de workflow"""
    def __init__(self, message: str, code: str = None, details: dict = None):
        self.message = message
        self.code = code or "WORKFLOW_ERROR"
        self.details = details or {}
        super().__init__(self.message)
    
    def to_dict(self):
        """Convertir excepción a diccionario para serialización"""
        return {
            "error": self.code,
            "message": self.message,
            "details": self.details
        }


class ConnectorException(WorkflowEngineException):
    """Excepciones relacionadas con conectores"""
    def __init__(self, connector_type: str, message: str, details: dict = None):
        self.connector_type = connector_type
        super().__init__(
            message=f"[{connector_type}] {message}",
            code="CONNECTOR_ERROR",
            details={"connector_type": connector_type, **(details or {})}
        )


class GitLabConnectorException(ConnectorException):
    """Excepciones específicas del conector GitLab"""
    def __init__(self, message: str, details: dict = None):
        super().__init__("gitlab", message, details)


class TaigaConnectorException(ConnectorException):
    """Excepciones específicas del conector Taiga"""
    def __init__(self, message: str, details: dict = None):
        super().__init__("taiga", message, details)


class AuthenticationException(ConnectorException):
    """Excepciones de autenticación"""
    def __init__(self, connector_type: str, message: str = None, details: dict = None):
        message = message or "Authentication failed"
        super().__init__(connector_type, message, details)
        self.code = "AUTHENTICATION_ERROR"


class ConfigurationException(WorkflowEngineException):
    """Excepciones de configuración"""
    def __init__(self, message: str, missing_keys: list = None, details: dict = None):
        self.missing_keys = missing_keys or []
        details = details or {}
        if self.missing_keys:
            details["missing_keys"] = self.missing_keys
            
        super().__init__(
            message=message,
            code="CONFIGURATION_ERROR", 
            details=details
        )


class WorkflowNotFoundException(WorkflowEngineException):
    """Excepción cuando no se encuentra un workflow"""
    def __init__(self, workflow_id: str):
        super().__init__(
            message=f"Workflow not found: {workflow_id}",
            code="WORKFLOW_NOT_FOUND",
            details={"workflow_id": workflow_id}
        )


class NodeNotFoundException(WorkflowEngineException):
    """Excepción cuando no se encuentra un nodo"""
    def __init__(self, node_id: str, workflow_id: str = None):
        details = {"node_id": node_id}
        if workflow_id:
            details["workflow_id"] = workflow_id
            
        super().__init__(
            message=f"Node not found: {node_id}",
            code="NODE_NOT_FOUND",
            details=details
        )


class WorkflowExecutionException(WorkflowEngineException):
    """Excepciones durante la ejecución de workflows"""
    def __init__(self, workflow_id: str, node_id: str = None, message: str = None, details: dict = None):
        self.workflow_id = workflow_id
        self.node_id = node_id
        
        details = details or {}
        details["workflow_id"] = workflow_id
        if node_id:
            details["node_id"] = node_id
            
        message = message or "Workflow execution failed"
        if node_id:
            message = f"{message} at node {node_id}"
            
        super().__init__(
            message=message,
            code="WORKFLOW_EXECUTION_ERROR",
            details=details
        )


class NodeExecutionException(WorkflowExecutionException):
    """Excepciones específicas de ejecución de nodos"""
    def __init__(self, workflow_id: str, node_id: str, message: str, details: dict = None):
        super().__init__(
            workflow_id=workflow_id,
            node_id=node_id,
            message=f"Node execution failed: {message}",
            details=details
        )
        self.code = "NODE_EXECUTION_ERROR"


class WebhookException(WorkflowEngineException):
    """Excepciones relacionadas con webhooks"""
    def __init__(self, message: str, source: str = None, details: dict = None):
        self.source = source
        details = details or {}
        if source:
            details["source"] = source
            
        super().__init__(
            message=message,
            code="WEBHOOK_ERROR",
            details=details
        )


class ValidationException(WorkflowEngineException):
    """Excepciones de validación"""
    def __init__(self, message: str, field: str = None, value=None, details: dict = None):
        self.field = field
        self.value = value
        
        details = details or {}
        if field:
            details["field"] = field
        if value is not None:
            details["value"] = str(value)
            
        super().__init__(
            message=message,
            code="VALIDATION_ERROR",
            details=details
        )


class RateLimitException(ConnectorException):
    """Excepciones de límite de tasa"""
    def __init__(self, connector_type: str, retry_after: int = None, details: dict = None):
        self.retry_after = retry_after
        
        message = "Rate limit exceeded"
        if retry_after:
            message += f", retry after {retry_after} seconds"
            
        details = details or {}
        if retry_after:
            details["retry_after"] = retry_after
            
        super().__init__(connector_type, message, details)
        self.code = "RATE_LIMIT_ERROR"


class NetworkException(ConnectorException):
    """Excepciones de red"""
    def __init__(self, connector_type: str, message: str, status_code: int = None, details: dict = None):
        self.status_code = status_code
        
        details = details or {}
        if status_code:
            details["status_code"] = status_code
            message = f"HTTP {status_code}: {message}"
            
        super().__init__(connector_type, message, details)
        self.code = "NETWORK_ERROR"


class DataMappingException(WorkflowEngineException):
    """Excepciones de mapeo de datos"""
    def __init__(self, source_field: str, target_field: str = None, message: str = None, details: dict = None):
        self.source_field = source_field
        self.target_field = target_field
        
        message = message or f"Failed to map field: {source_field}"
        if target_field:
            message += f" to {target_field}"
            
        details = details or {}
        details["source_field"] = source_field
        if target_field:
            details["target_field"] = target_field
            
        super().__init__(
            message=message,
            code="DATA_MAPPING_ERROR",
            details=details
        )


# Funciones utilitarias para manejo de excepciones

def handle_connector_exception(func):
    """Decorador para manejar excepciones de conectores"""
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            # Si ya es una excepción de conector, re-raise
            if isinstance(e, ConnectorException):
                raise
            
            # Convertir otras excepciones
            connector_type = getattr(args[0], 'connector_type', 'unknown') if args else 'unknown'
            raise ConnectorException(connector_type, str(e)) from e
    return wrapper


async def handle_async_connector_exception(func):
    """Decorador async para manejar excepciones de conectores"""
    async def wrapper(*args, **kwargs):
        try:
            return await func(*args, **kwargs)
        except Exception as e:
            # Si ya es una excepción de conector, re-raise
            if isinstance(e, ConnectorException):
                raise
            
            # Convertir otras excepciones
            connector_type = getattr(args[0], 'connector_type', 'unknown') if args else 'unknown'
            raise ConnectorException(connector_type, str(e)) from e
    return wrapper


def format_exception_for_api(exception: Exception) -> dict:
    """Formatear excepción para respuesta de API"""
    if isinstance(exception, WorkflowEngineException):
        return exception.to_dict()
    
    # Excepción genérica
    return {
        "error": "INTERNAL_ERROR",
        "message": str(exception),
        "details": {
            "type": type(exception).__name__
        }
    }


def is_retryable_exception(exception: Exception) -> bool:
    """Determinar si una excepción es recuperable"""
    retryable_exceptions = [
        NetworkException,
        RateLimitException
    ]
    
    # Verificar por tipo de excepción
    for exc_type in retryable_exceptions:
        if isinstance(exception, exc_type):
            return True
    
    # Verificar por código de error
    if isinstance(exception, WorkflowEngineException):
        retryable_codes = ["NETWORK_ERROR", "RATE_LIMIT_ERROR", "TIMEOUT_ERROR"]
        return exception.code in retryable_codes
    
    return False


def get_retry_delay(exception: Exception) -> int:
    """Obtener delay de reintento para una excepción"""
    if isinstance(exception, RateLimitException) and exception.retry_after:
        return exception.retry_after
    
    # Delay por defecto basado en tipo de error
    if isinstance(exception, NetworkException):
        return 30  # 30 segundos para errores de red
    elif isinstance(exception, RateLimitException):
        return 60  # 1 minuto para rate limiting
    
    return 10  # 10 segundos por defecto