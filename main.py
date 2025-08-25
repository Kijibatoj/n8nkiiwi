#!/usr/bin/env python3
"""
FlowCraft - Sistema de Automatización Inteligente
Punto de entrada principal de la aplicación
"""

import os
import sys
import asyncio
from pathlib import Path

# Añadir el directorio src al path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.utils.logging import init_logging
from src.api.main import app
import uvicorn

# Configurar logging
logger = init_logging()

def main():
    """Función principal"""
    logger.info("Starting FlowCraft Engine...")
    logger.info("=================================")
    logger.info("FlowCraft - Automatización Inteligente")
    logger.info("GitLab-Taiga Issue Sync")
    logger.info("=================================")
    
    # Configuración del servidor
    host = os.getenv('HOST', 'localhost')
    port = int(os.getenv('PORT', 8000))
    debug = os.getenv('DEBUG', 'true').lower() == 'true'
    
    logger.info(f"Server will start on {host}:{port}")
    logger.info(f"Debug mode: {debug}")
    
    # Configuración de uvicorn
    if debug:
        uvicorn_config = {
            "app": "src.api.main:app",
            "host": host,
            "port": port,
            "reload": True,
            "log_level": "debug"
        }
    else:
        uvicorn_config = {
            "app": app,
            "host": host,
            "port": port,
            "reload": False,
            "log_level": "info"
        }
    
    try:
        uvicorn.run(**uvicorn_config)
    except KeyboardInterrupt:
        logger.info("Server stopped by user")
    except Exception as e:
        logger.error(f"Server error: {str(e)}")
        sys.exit(1)

if __name__ == "__main__":
    main()