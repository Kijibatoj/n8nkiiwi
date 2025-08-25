import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional
import os


class ColoredFormatter(logging.Formatter):
    """Formatter personalizado con colores para diferentes niveles de log"""
    
    # Códigos de color ANSI
    COLORS = {
        'DEBUG': '\033[36m',     # Cian
        'INFO': '\033[32m',      # Verde
        'WARNING': '\033[33m',   # Amarillo
        'ERROR': '\033[31m',     # Rojo
        'CRITICAL': '\033[35m',  # Magenta
        'RESET': '\033[0m'       # Reset
    }
    
    def format(self, record):
        # Obtener color para el nivel
        color = self.COLORS.get(record.levelname, self.COLORS['RESET'])
        reset = self.COLORS['RESET']
        
        # Formatear el mensaje con color
        record.levelname = f"{color}{record.levelname}{reset}"
        
        return super().format(record)


def setup_logging(
    log_level: str = "INFO",
    log_file: Optional[str] = None,
    enable_console: bool = True,
    enable_colors: bool = True
) -> logging.Logger:
    """
    Configurar sistema de logging para la aplicación
    
    Args:
        log_level: Nivel de logging (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: Archivo donde guardar los logs (opcional)
        enable_console: Habilitar output en consola
        enable_colors: Habilitar colores en consola
    
    Returns:
        Logger configurado
    """
    
    # Configurar nivel de logging
    numeric_level = getattr(logging, log_level.upper(), None)
    if not isinstance(numeric_level, int):
        raise ValueError(f'Invalid log level: {log_level}')
    
    # Crear logger raíz
    root_logger = logging.getLogger()
    root_logger.setLevel(numeric_level)
    
    # Limpiar handlers existentes
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)
    
    # Formato de log
    log_format = '%(asctime)s | %(name)s | %(levelname)s | %(message)s'
    date_format = '%Y-%m-%d %H:%M:%S'
    
    # Handler para consola
    if enable_console:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(numeric_level)
        
        if enable_colors and sys.stdout.isatty():
            # Usar formatter con colores si la consola lo soporta
            console_formatter = ColoredFormatter(log_format, date_format)
        else:
            console_formatter = logging.Formatter(log_format, date_format)
            
        console_handler.setFormatter(console_formatter)
        root_logger.addHandler(console_handler)
    
    # Handler para archivo
    if log_file:
        # Crear directorio si no existe
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setLevel(numeric_level)
        
        file_formatter = logging.Formatter(log_format, date_format)
        file_handler.setFormatter(file_formatter)
        root_logger.addHandler(file_handler)
    
    # Configurar loggers específicos
    _configure_specific_loggers()
    
    # Log inicial
    logger = logging.getLogger(__name__)
    logger.info("Logging system initialized")
    logger.info(f"Log level: {log_level}")
    if log_file:
        logger.info(f"Log file: {log_file}")
    
    return root_logger


def _configure_specific_loggers():
    """Configurar loggers específicos para diferentes módulos"""
    
    # Reducir verbosidad de librerías externas
    logging.getLogger('urllib3').setLevel(logging.WARNING)
    logging.getLogger('requests').setLevel(logging.WARNING)
    logging.getLogger('httpx').setLevel(logging.WARNING)
    logging.getLogger('gitlab').setLevel(logging.WARNING)
    logging.getLogger('uvicorn.access').setLevel(logging.WARNING)
    
    # Configurar loggers de la aplicación
    app_loggers = [
        'src.core',
        'src.connectors', 
        'src.workflows',
        'src.api',
        'src.utils'
    ]
    
    for logger_name in app_loggers:
        logger = logging.getLogger(logger_name)
        logger.setLevel(logging.INFO)


class WorkflowLogger:
    """Logger especializado para workflows"""
    
    def __init__(self, workflow_id: str, workflow_name: str):
        self.workflow_id = workflow_id
        self.workflow_name = workflow_name
        self.logger = logging.getLogger(f"workflow.{workflow_name}")
        
    def info(self, message: str, node_id: str = None):
        """Log de información"""
        formatted_message = self._format_message(message, node_id)
        self.logger.info(formatted_message)
        
    def warning(self, message: str, node_id: str = None):
        """Log de advertencia"""
        formatted_message = self._format_message(message, node_id)
        self.logger.warning(formatted_message)
        
    def error(self, message: str, node_id: str = None, exc_info=None):
        """Log de error"""
        formatted_message = self._format_message(message, node_id)
        self.logger.error(formatted_message, exc_info=exc_info)
        
    def debug(self, message: str, node_id: str = None):
        """Log de debug"""
        formatted_message = self._format_message(message, node_id)
        self.logger.debug(formatted_message)
        
    def _format_message(self, message: str, node_id: str = None) -> str:
        """Formatear mensaje con información del workflow"""
        prefix = f"[{self.workflow_id}]"
        if node_id:
            prefix += f" [{node_id}]"
        return f"{prefix} {message}"


def get_workflow_logger(workflow_id: str, workflow_name: str) -> WorkflowLogger:
    """Obtener logger para workflow específico"""
    return WorkflowLogger(workflow_id, workflow_name)


# Configuración por defecto para desarrollo
def setup_development_logging():
    """Configuración de logging para desarrollo"""
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    
    log_file = log_dir / f"workflow_engine_{datetime.now().strftime('%Y%m%d')}.log"
    
    return setup_logging(
        log_level="DEBUG",
        log_file=str(log_file),
        enable_console=True,
        enable_colors=True
    )


# Configuración por defecto para producción
def setup_production_logging():
    """Configuración de logging para producción"""
    log_dir = Path("/var/log/workflow_engine")
    log_dir.mkdir(exist_ok=True, parents=True)
    
    log_file = log_dir / "application.log"
    
    return setup_logging(
        log_level="INFO",
        log_file=str(log_file),
        enable_console=False,
        enable_colors=False
    )


# Auto-configuración basada en variables de entorno
def setup_auto_logging():
    """Configuración automática basada en el entorno"""
    env = os.getenv('ENVIRONMENT', 'development').lower()
    
    if env == 'production':
        return setup_production_logging()
    else:
        return setup_development_logging()


# Función de conveniencia
def init_logging(
    level: Optional[str] = None,
    file: Optional[str] = None,
    auto: bool = True
) -> logging.Logger:
    """
    Inicializar logging con configuración automática o manual
    
    Args:
        level: Nivel de log (si no se especifica, usa variable de entorno LOG_LEVEL o INFO)
        file: Archivo de log (si no se especifica, usa configuración automática)
        auto: Si True, usa configuración automática basada en ENVIRONMENT
    
    Returns:
        Logger configurado
    """
    if auto and not level and not file:
        return setup_auto_logging()
    
    # Configuración manual
    log_level = level or os.getenv('LOG_LEVEL', 'INFO')
    log_file = file or os.getenv('LOG_FILE')
    
    return setup_logging(
        log_level=log_level,
        log_file=log_file,
        enable_console=True,
        enable_colors=True
    )