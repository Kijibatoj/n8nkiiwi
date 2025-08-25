"""
Módulo de monitoreo para APIs
Proporciona métricas, logs y funciones de diagnóstico
"""

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
from pydantic import BaseModel
import os
import logging
import json
from collections import defaultdict, deque
import time

# Imports opcionales para funcionalidades avanzadas
try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False
    logging.warning("psutil not available. System metrics will be limited.")

try:
    import aiohttp
    AIOHTTP_AVAILABLE = True
except ImportError:
    AIOHTTP_AVAILABLE = False
    logging.warning("aiohttp not available. Endpoint testing will be limited.")

logger = logging.getLogger(__name__)

# Almacenamiento en memoria para métricas (en producción usar Redis/InfluxDB)
class MetricsStore:
    def __init__(self):
        self.requests = defaultdict(list)  # endpoint -> [timestamp, response_time, status_code]
        self.system_metrics = deque(maxlen=1000)  # métricas del sistema
        self.error_counts = defaultdict(int)
        self.start_time = datetime.now()
    
    def record_request(self, endpoint: str, method: str, status_code: int, response_time: float):
        """Registrar una petición"""
        timestamp = datetime.now()
        self.requests[f"{method} {endpoint}"].append({
            'timestamp': timestamp,
            'response_time': response_time,
            'status_code': status_code
        })
        
        # Mantener solo las últimas 1000 peticiones por endpoint
        if len(self.requests[f"{method} {endpoint}"]) > 1000:
            self.requests[f"{method} {endpoint}"].pop(0)
        
        # Contar errores
        if status_code >= 400:
            self.error_counts[f"{method} {endpoint}"] += 1
    
    def record_system_metrics(self):
        """Registrar métricas del sistema"""
        try:
            if PSUTIL_AVAILABLE:
                cpu_percent = psutil.cpu_percent()
                memory = psutil.virtual_memory()
                disk = psutil.disk_usage('/')
                
                self.system_metrics.append({
                    'timestamp': datetime.now(),
                    'cpu_percent': cpu_percent,
                    'memory_percent': memory.percent,
                    'memory_available': memory.available,
                    'disk_percent': disk.percent,
                    'disk_free': disk.free
                })
            else:
                # Métricas básicas sin psutil
                self.system_metrics.append({
                    'timestamp': datetime.now(),
                    'cpu_percent': 0.0,
                    'memory_percent': 0.0,
                    'memory_available': 0,
                    'disk_percent': 0.0,
                    'disk_free': 0
                })
        except Exception as e:
            logger.error(f"Error recording system metrics: {e}")
    
    def get_endpoint_metrics(self, endpoint: str, method: str, hours: int = 24) -> Dict[str, Any]:
        """Obtener métricas de un endpoint específico"""
        key = f"{method} {endpoint}"
        requests_data = self.requests.get(key, [])
        
        # Filtrar por tiempo
        since = datetime.now() - timedelta(hours=hours)
        recent_requests = [r for r in requests_data if r['timestamp'] > since]
        
        if not recent_requests:
            return {
                'endpoint': endpoint,
                'method': method,
                'total_requests': 0,
                'avg_response_time': 0,
                'error_rate': 0,
                'status_codes': {},
                'requests_per_hour': []
            }
        
        # Calcular métricas
        total_requests = len(recent_requests)
        avg_response_time = sum(r['response_time'] for r in recent_requests) / total_requests
        error_count = sum(1 for r in recent_requests if r['status_code'] >= 400)
        error_rate = (error_count / total_requests) * 100
        
        # Contar códigos de estado
        status_codes = defaultdict(int)
        for r in recent_requests:
            status_codes[str(r['status_code'])] += 1
        
        # Requests por hora (últimas 24 horas)
        requests_per_hour = []
        for i in range(hours):
            hour_start = datetime.now() - timedelta(hours=i+1)
            hour_end = datetime.now() - timedelta(hours=i)
            hour_requests = sum(1 for r in recent_requests 
                              if hour_start <= r['timestamp'] < hour_end)
            requests_per_hour.insert(0, {
                'hour': hour_start.strftime('%H:00'),
                'requests': hour_requests
            })
        
        return {
            'endpoint': endpoint,
            'method': method,
            'total_requests': total_requests,
            'avg_response_time': round(avg_response_time, 2),
            'error_rate': round(error_rate, 2),
            'status_codes': dict(status_codes),
            'requests_per_hour': requests_per_hour[-24:]  # Últimas 24 horas
        }
    
    def get_system_health(self) -> Dict[str, Any]:
        """Obtener salud general del sistema"""
        if not self.system_metrics:
            self.record_system_metrics()
        
        latest = self.system_metrics[-1] if self.system_metrics else None
        if not latest:
            return {'status': 'unknown', 'details': 'No metrics available'}
        
        # Determinar estado general
        status = 'healthy'
        issues = []
        
        if PSUTIL_AVAILABLE:
            if latest['cpu_percent'] > 80:
                status = 'warning'
                issues.append('High CPU usage')
            
            if latest['memory_percent'] > 85:
                status = 'warning' if status != 'critical' else 'critical'
                issues.append('High memory usage')
            
            if latest['disk_percent'] > 90:
                status = 'critical'
                issues.append('Low disk space')
        else:
            issues.append('System monitoring limited (psutil not available)')
        
        return {
            'status': status,
            'uptime_seconds': int((datetime.now() - self.start_time).total_seconds()),
            'cpu_percent': latest['cpu_percent'],
            'memory_percent': latest['memory_percent'],
            'disk_percent': latest['disk_percent'],
            'issues': issues,
            'timestamp': latest['timestamp'].isoformat()
        }

# Instancia global del store
metrics_store = MetricsStore()

# Modelos de respuesta
class EndpointMetrics(BaseModel):
    endpoint: str
    method: str
    total_requests: int
    avg_response_time: float
    error_rate: float
    status_codes: Dict[str, int]
    requests_per_hour: List[Dict[str, Any]]

class SystemHealth(BaseModel):
    status: str
    uptime_seconds: int
    cpu_percent: float
    memory_percent: float
    disk_percent: float
    issues: List[str]
    timestamp: str

class ApiLog(BaseModel):
    timestamp: str
    level: str
    endpoint: str
    method: str
    status_code: int
    response_time: float
    message: str

# Router para endpoints de monitoreo
monitoring_router = APIRouter(prefix="/api/monitoring", tags=["monitoring"])

@monitoring_router.get("/health", response_model=SystemHealth)
async def get_system_health():
    """Obtener salud del sistema"""
    metrics_store.record_system_metrics()
    return metrics_store.get_system_health()

@monitoring_router.get("/endpoints")
async def get_all_endpoints_metrics(hours: int = Query(24, ge=1, le=168)):
    """Obtener métricas de todos los endpoints"""
    # Lista de endpoints conocidos
    endpoints = [
        ("GET", "/api/health"),
        ("GET", "/api/info"),
        ("GET", "/api/config"),
        ("POST", "/api/config/services"),
        ("GET", "/api/config/services"),
        ("DELETE", "/api/config/services/{service_name}"),
        ("GET", "/api/workflows"),
        ("POST", "/api/workflows/execute"),
        ("POST", "/api/sync/setup"),
        ("GET", "/api/sync/status"),
        ("POST", "/api/sync/existing"),
        ("POST", "/webhook/gitlab"),
        ("POST", "/webhook/taiga"),
        ("GET", "/webhook/health")
    ]
    
    metrics = []
    for method, endpoint in endpoints:
        endpoint_metrics = metrics_store.get_endpoint_metrics(endpoint, method, hours)
        metrics.append(endpoint_metrics)
    
    return {
        "endpoints": metrics,
        "total_endpoints": len(endpoints),
        "healthy_endpoints": sum(1 for m in metrics if m['error_rate'] < 5),
        "total_requests": sum(m['total_requests'] for m in metrics),
        "avg_response_time": round(sum(m['avg_response_time'] for m in metrics if m['total_requests'] > 0) / 
                                 max(1, sum(1 for m in metrics if m['total_requests'] > 0)), 2)
    }

@monitoring_router.get("/endpoints/{endpoint_path:path}")
async def get_endpoint_metrics(
    endpoint_path: str,
    method: str = Query("GET"),
    hours: int = Query(24, ge=1, le=168)
):
    """Obtener métricas de un endpoint específico"""
    # Agregar / al inicio si no está presente
    if not endpoint_path.startswith('/'):
        endpoint_path = '/' + endpoint_path
    
    return metrics_store.get_endpoint_metrics(endpoint_path, method, hours)

@monitoring_router.get("/logs")
async def get_api_logs(
    level: Optional[str] = Query(None, regex="^(DEBUG|INFO|WARNING|ERROR)$"),
    limit: int = Query(100, ge=1, le=1000),
    search: Optional[str] = None
):
    """Obtener logs de API"""
    # Simular logs (en producción leer de archivo de log)
    sample_logs = [
        {
            "timestamp": datetime.now().isoformat(),
            "level": "INFO",
            "endpoint": "/api/health",
            "method": "GET",
            "status_code": 200,
            "response_time": 25.4,
            "message": "Health check successful"
        },
        {
            "timestamp": (datetime.now() - timedelta(minutes=5)).isoformat(),
            "level": "WARNING",
            "endpoint": "/api/workflows/execute",
            "method": "POST",
            "status_code": 200,
            "response_time": 1250.0,
            "message": "Slow response time detected"
        },
        {
            "timestamp": (datetime.now() - timedelta(minutes=10)).isoformat(),
            "level": "ERROR",
            "endpoint": "/api/config/services",
            "method": "POST",
            "status_code": 400,
            "response_time": 45.2,
            "message": "Invalid JSON payload"
        }
    ]
    
    # Filtrar por nivel si se especifica
    if level:
        sample_logs = [log for log in sample_logs if log['level'] == level]
    
    # Filtrar por búsqueda si se especifica
    if search:
        search_lower = search.lower()
        sample_logs = [log for log in sample_logs 
                      if search_lower in log['endpoint'].lower() or 
                         search_lower in log['message'].lower()]
    
    # Limitar resultados
    sample_logs = sample_logs[:limit]
    
    return {
        "logs": sample_logs,
        "total": len(sample_logs),
        "filtered": bool(level or search)
    }

@monitoring_router.post("/test-endpoint")
async def test_endpoint_connectivity(endpoint: str, method: str = "GET"):
    """Probar conectividad de un endpoint"""
    if not AIOHTTP_AVAILABLE:
        return {
            "endpoint": endpoint,
            "method": method,
            "status_code": 0,
            "response_time_ms": 0,
            "status": "error",
            "error": "aiohttp not available for endpoint testing",
            "timestamp": datetime.now().isoformat()
        }
    
    try:
        # Construir URL completa
        base_url = "http://localhost:8000"  # Debería venir de configuración
        full_url = f"{base_url}{endpoint}"
        
        start_time = time.time()
        
        async with aiohttp.ClientSession() as session:
            async with session.request(method, full_url) as response:
                response_time = (time.time() - start_time) * 1000  # en ms
                
                return {
                    "endpoint": endpoint,
                    "method": method,
                    "status_code": response.status,
                    "response_time_ms": round(response_time, 2),
                    "status": "success" if response.status < 400 else "error",
                    "timestamp": datetime.now().isoformat()
                }
    
    except Exception as e:
        return {
            "endpoint": endpoint,
            "method": method,
            "status_code": 0,
            "response_time_ms": 0,
            "status": "error",
            "error": str(e),
            "timestamp": datetime.now().isoformat()
        }

@monitoring_router.get("/alerts")
async def get_system_alerts():
    """Obtener alertas del sistema"""
    alerts = []
    
    # Obtener salud del sistema
    health = metrics_store.get_system_health()
    
    # Generar alertas basadas en el estado
    if health['status'] != 'healthy':
        for issue in health['issues']:
            alerts.append({
                'type': 'system',
                'level': 'warning' if health['status'] == 'warning' else 'critical',
                'message': issue,
                'timestamp': datetime.now().isoformat(),
                'resolved': False
            })
    
    # Alertas de endpoints con alta tasa de error - usando función directa
    try:
        endpoints_metrics = await get_all_endpoints_metrics(24)  # 24 horas por defecto
        for endpoint in endpoints_metrics['endpoints']:
            if endpoint['total_requests'] > 10 and endpoint['error_rate'] > 20:
                alerts.append({
                    'type': 'api',
                    'level': 'warning',
                    'message': f"High error rate ({endpoint['error_rate']}%) on {endpoint['method']} {endpoint['endpoint']}",
                    'timestamp': datetime.now().isoformat(),
                    'resolved': False
                })
            
            if endpoint['total_requests'] > 0 and endpoint['avg_response_time'] > 1000:
                alerts.append({
                    'type': 'performance',
                    'level': 'warning',
                    'message': f"Slow response time ({endpoint['avg_response_time']}ms) on {endpoint['method']} {endpoint['endpoint']}",
                    'timestamp': datetime.now().isoformat(),
                    'resolved': False
                })
    except Exception as e:
        logger.error(f"Error getting endpoint metrics for alerts: {e}")
    
    return {
        'alerts': alerts,
        'total': len(alerts),
        'critical': sum(1 for a in alerts if a['level'] == 'critical'),
        'warnings': sum(1 for a in alerts if a['level'] == 'warning')
    }

@monitoring_router.post("/simulate-load")
async def simulate_api_load():
    """Simular carga de API para pruebas de monitoreo"""
    import random
    
    # Simular peticiones a diferentes endpoints
    endpoints = [
        ("GET", "/api/health"),
        ("GET", "/api/config"),
        ("POST", "/api/workflows/execute"),
        ("GET", "/api/sync/status")
    ]
    
    for _ in range(50):  # 50 peticiones simuladas
        method, endpoint = random.choice(endpoints)
        status_code = random.choices([200, 400, 500], weights=[85, 10, 5])[0]
        response_time = random.uniform(10, 500)
        
        metrics_store.record_request(endpoint, method, status_code, response_time)
    
    return {
        "message": "Load simulation completed",
        "simulated_requests": 50,
        "timestamp": datetime.now().isoformat()
    }

def create_monitoring_routes(app):
    """Agregar rutas de monitoreo a la aplicación FastAPI"""
    app.include_router(monitoring_router)
    logger.info("Monitoring routes added successfully")

# Middleware para capturar métricas automáticamente
class MetricsMiddleware:
    def __init__(self, app):
        self.app = app
    
    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            start_time = time.time()
            
            # Envolver la función send para capturar la respuesta
            response_status = None
            
            async def send_wrapper(message):
                nonlocal response_status
                if message["type"] == "http.response.start":
                    response_status = message.get("status", 0)
                await send(message)
            
            await self.app(scope, receive, send_wrapper)
            
            # Registrar métricas
            if response_status is not None:
                response_time = (time.time() - start_time) * 1000  # en ms
                method = scope.get("method", "")
                path = scope.get("path", "")
                
                # Registrar en el metrics store
                metrics_store.record_request(path, method, response_status, response_time)
        else:
            await self.app(scope, receive, send)