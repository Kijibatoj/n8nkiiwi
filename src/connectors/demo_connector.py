"""
Conector de demostración - Simulado para pruebas
No requiere APIs externas
"""
import logging
import asyncio
from typing import Dict, Any, Optional
from datetime import datetime, timedelta
import random
from ..core.base_connector import BaseConnector

logger = logging.getLogger(__name__)


class DemoConnector(BaseConnector):
    """Conector de demostración para pruebas"""
    
    def __init__(self, **config):
        super().__init__(**config)
        self.base_url = config.get('url', 'demo://localhost')
        self.simulate_delay = config.get('simulate_delay', True)
        logger.info(f"Demo connector initialized")
    
    async def test_connection(self) -> bool:
        """Probar conexión (siempre exitosa para demo)"""
        return True
    
    async def execute_action(self, parameters: Dict[str, Any], data) -> Optional[Dict[str, Any]]:
        """Ejecutar acción simulada"""
        if self.simulate_delay:
            await asyncio.sleep(random.uniform(0.1, 0.5))  # Simular latencia
        
        action_type = parameters.get('action_type', 'generate_data')
        
        try:
            if action_type == 'generate_data':
                return await self._generate_data(parameters)
            elif action_type == 'process_items':
                return await self._process_items(parameters, data)
            elif action_type == 'send_notification':
                return await self._send_notification(parameters, data)
            elif action_type == 'log_event':
                return await self._log_event(parameters, data)
            elif action_type == 'calculate_metrics':
                return await self._calculate_metrics(parameters, data)
            else:
                raise ValueError(f"Unknown action type: {action_type}")
                
        except Exception as e:
            logger.error(f"Demo action failed: {str(e)}")
            raise
    
    async def _generate_data(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Generar datos de prueba"""
        data_type = parameters.get('data_type', 'users')
        count = parameters.get('count', 5)
        
        if data_type == 'users':
            users = []
            for i in range(count):
                users.append({
                    'id': i + 1,
                    'name': f'User {i + 1}',
                    'email': f'user{i + 1}@demo.com',
                    'status': random.choice(['active', 'inactive']),
                    'created_at': (datetime.now() - timedelta(days=random.randint(1, 365))).isoformat()
                })
            
            logger.info(f"Generated {len(users)} demo users")
            return {
                'success': True,
                'users': users,
                'count': len(users),
                'data_type': 'users',
                'action': 'generate_data'
            }
        
        elif data_type == 'tasks':
            tasks = []
            statuses = ['pending', 'in_progress', 'completed', 'cancelled']
            priorities = ['low', 'medium', 'high', 'urgent']
            
            for i in range(count):
                tasks.append({
                    'id': i + 1,
                    'title': f'Task {i + 1}: Demo Task',
                    'description': f'This is demo task number {i + 1}',
                    'status': random.choice(statuses),
                    'priority': random.choice(priorities),
                    'assigned_to': f'user{random.randint(1, 5)}@demo.com',
                    'due_date': (datetime.now() + timedelta(days=random.randint(1, 30))).isoformat(),
                    'created_at': (datetime.now() - timedelta(hours=random.randint(1, 72))).isoformat()
                })
            
            logger.info(f"Generated {len(tasks)} demo tasks")
            return {
                'success': True,
                'tasks': tasks,
                'count': len(tasks),
                'data_type': 'tasks',
                'action': 'generate_data'
            }
        
        elif data_type == 'metrics':
            metrics = {
                'total_requests': random.randint(100, 1000),
                'success_rate': round(random.uniform(85, 99), 2),
                'avg_response_time': round(random.uniform(50, 200), 2),
                'error_count': random.randint(0, 10),
                'active_users': random.randint(20, 100),
                'timestamp': datetime.now().isoformat()
            }
            
            logger.info("Generated demo metrics")
            return {
                'success': True,
                'metrics': metrics,
                'action': 'generate_data'
            }
    
    async def _process_items(self, parameters: Dict[str, Any], data) -> Dict[str, Any]:
        """Procesar elementos"""
        items = data.get('users', data.get('tasks', []))
        action = parameters.get('process_action', 'count')
        
        if action == 'count':
            return {
                'success': True,
                'total_items': len(items),
                'action': 'process_items'
            }
        
        elif action == 'filter_active':
            active_items = [item for item in items if item.get('status') in ['active', 'in_progress', 'pending']]
            return {
                'success': True,
                'active_items': active_items,
                'active_count': len(active_items),
                'total_count': len(items),
                'action': 'process_items'
            }
        
        elif action == 'group_by_status':
            groups = {}
            for item in items:
                status = item.get('status', 'unknown')
                if status not in groups:
                    groups[status] = []
                groups[status].append(item)
            
            return {
                'success': True,
                'groups': groups,
                'group_counts': {k: len(v) for k, v in groups.items()},
                'action': 'process_items'
            }
    
    async def _send_notification(self, parameters: Dict[str, Any], data) -> Dict[str, Any]:
        """Simular envío de notificación"""
        message = parameters.get('message', 'Demo notification')
        channel = parameters.get('channel', 'email')
        recipients = parameters.get('recipients', ['admin@demo.com'])
        
        # Simular envío
        notification_id = f"notif_{random.randint(1000, 9999)}"
        
        logger.info(f"Simulated notification sent: {notification_id}")
        return {
            'success': True,
            'notification_id': notification_id,
            'message': message,
            'channel': channel,
            'recipients': recipients,
            'sent_at': datetime.now().isoformat(),
            'action': 'send_notification'
        }
    
    async def _log_event(self, parameters: Dict[str, Any], data) -> Dict[str, Any]:
        """Registrar evento"""
        event_type = parameters.get('event_type', 'workflow_execution')
        details = parameters.get('details', {})
        
        event = {
            'id': f"event_{random.randint(1000, 9999)}",
            'type': event_type,
            'details': details,
            'timestamp': datetime.now().isoformat(),
            'source': 'demo_connector'
        }
        
        logger.info(f"Logged event: {event['id']}")
        return {
            'success': True,
            'event': event,
            'action': 'log_event'
        }
    
    async def _calculate_metrics(self, parameters: Dict[str, Any], data) -> Dict[str, Any]:
        """Calcular métricas"""
        items = data.get('users', data.get('tasks', data.get('items', [])))
        
        if not items:
            return {
                'success': True,
                'metrics': {'total_items': 0},
                'action': 'calculate_metrics'
            }
        
        # Calcular estadísticas básicas
        total_items = len(items)
        active_items = len([i for i in items if i.get('status') in ['active', 'in_progress', 'pending']])
        
        # Si son tasks, calcular métricas específicas
        if data.get('tasks'):
            completed_tasks = len([t for t in items if t.get('status') == 'completed'])
            high_priority = len([t for t in items if t.get('priority') == 'high'])
            
            metrics = {
                'total_tasks': total_items,
                'completed_tasks': completed_tasks,
                'active_tasks': active_items,
                'high_priority_tasks': high_priority,
                'completion_rate': round((completed_tasks / total_items * 100), 2) if total_items > 0 else 0
            }
        else:
            metrics = {
                'total_items': total_items,
                'active_items': active_items,
                'activity_rate': round((active_items / total_items * 100), 2) if total_items > 0 else 0
            }
        
        logger.info("Calculated demo metrics")
        return {
            'success': True,
            'metrics': metrics,
            'action': 'calculate_metrics'
        }
    
    async def evaluate_condition(self, parameters: Dict[str, Any], data) -> bool:
        """Evaluar condición"""
        condition_type = parameters.get('condition_type', 'always_true')
        
        if condition_type == 'always_true':
            return True
        elif condition_type == 'always_false':
            return False
        elif condition_type == 'random':
            return random.choice([True, False])
        elif condition_type == 'has_items':
            items = data.get('users', data.get('tasks', []))
            return len(items) > 0
        elif condition_type == 'item_count_gt':
            items = data.get('users', data.get('tasks', []))
            threshold = parameters.get('threshold', 5)
            return len(items) > threshold
        elif condition_type == 'success_rate_gt':
            metrics = data.get('metrics', {})
            threshold = parameters.get('threshold', 90)
            success_rate = metrics.get('success_rate', 0)
            return success_rate > threshold
        else:
            return True
    
    async def transform_data(self, parameters: Dict[str, Any], data) -> Dict[str, Any]:
        """Transformar datos"""
        transform_type = parameters.get('transform_type', 'passthrough')
        
        if transform_type == 'extract_names':
            items = data.get('users', [])
            names = [item.get('name', '') for item in items]
            return {'names': names, 'name_count': len(names)}
        
        elif transform_type == 'status_summary':
            items = data.get('users', data.get('tasks', []))
            status_counts = {}
            for item in items:
                status = item.get('status', 'unknown')
                status_counts[status] = status_counts.get(status, 0) + 1
            
            return {
                'status_summary': status_counts,
                'total_items': len(items)
            }
        
        elif transform_type == 'date_range':
            items = data.get('tasks', [])
            if not items:
                return {'date_range': 'no_data'}
            
            dates = [item.get('created_at', '') for item in items if item.get('created_at')]
            if dates:
                return {
                    'earliest_date': min(dates),
                    'latest_date': max(dates),
                    'date_count': len(dates)
                }
            else:
                return {'date_range': 'no_dates'}
        
        else:
            return data.payload if hasattr(data, 'payload') else {}
    
    def get_webhook_config(self) -> Dict[str, Any]:
        """Configuración de webhook simulado"""
        return {
            'webhook_url': 'http://localhost:8001/webhook/demo',
            'supported_events': ['data.created', 'data.updated', 'task.completed'],
            'secret': 'demo_webhook_secret'
        }