"""
Conector para JSONPlaceholder API - API de pruebas libre
https://jsonplaceholder.typicode.com/
"""
import logging
import aiohttp
from typing import Dict, Any, Optional
from ..core.base_connector import BaseConnector

logger = logging.getLogger(__name__)


class JSONPlaceholderConnector(BaseConnector):
    """Conector para JSONPlaceholder API de pruebas"""
    
    def __init__(self, **config):
        super().__init__(**config)
        self.base_url = config.get('url', 'https://jsonplaceholder.typicode.com')
        logger.info(f"JSONPlaceholder connector initialized with URL: {self.base_url}")
    
    async def test_connection(self) -> bool:
        """Probar conexión a JSONPlaceholder"""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.base_url}/posts/1") as response:
                    return response.status == 200
        except Exception:
            return False
    
    async def execute_action(self, parameters: Dict[str, Any], data) -> Optional[Dict[str, Any]]:
        """Ejecutar acción en JSONPlaceholder"""
        action_type = parameters.get('action_type', 'get_posts')
        
        try:
            if action_type == 'create_post':
                return await self._create_post(parameters, data)
            elif action_type == 'get_posts':
                return await self._get_posts(parameters)
            elif action_type == 'get_users':
                return await self._get_users(parameters)
            elif action_type == 'create_comment':
                return await self._create_comment(parameters, data)
            else:
                raise ValueError(f"Unknown action type: {action_type}")
                
        except Exception as e:
            logger.error(f"JSONPlaceholder action failed: {str(e)}")
            raise
    
    async def _create_post(self, parameters: Dict[str, Any], data) -> Dict[str, Any]:
        """Crear un nuevo post"""
        post_data = {
            'title': parameters.get('title', data.get('title', 'Test Post')),
            'body': parameters.get('body', data.get('body', 'Test post body')),
            'userId': parameters.get('user_id', data.get('user_id', 1))
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(f"{self.base_url}/posts", json=post_data) as response:
                if response.status == 201:
                    result = await response.json()
                    logger.info(f"Created post with ID: {result.get('id')}")
                    return {
                        'success': True,
                        'post_id': result.get('id'),
                        'post_data': result,
                        'action': 'create_post'
                    }
                else:
                    raise Exception(f"Failed to create post: HTTP {response.status}")
    
    async def _get_posts(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Obtener posts"""
        user_id = parameters.get('user_id')
        limit = parameters.get('limit', 10)
        
        url = f"{self.base_url}/posts"
        if user_id:
            url += f"?userId={user_id}"
        
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as response:
                if response.status == 200:
                    posts = await response.json()
                    # Limitar resultados
                    posts = posts[:limit]
                    logger.info(f"Retrieved {len(posts)} posts")
                    return {
                        'success': True,
                        'posts': posts,
                        'count': len(posts),
                        'action': 'get_posts'
                    }
                else:
                    raise Exception(f"Failed to get posts: HTTP {response.status}")
    
    async def _get_users(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Obtener usuarios"""
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{self.base_url}/users") as response:
                if response.status == 200:
                    users = await response.json()
                    logger.info(f"Retrieved {len(users)} users")
                    return {
                        'success': True,
                        'users': users,
                        'count': len(users),
                        'action': 'get_users'
                    }
                else:
                    raise Exception(f"Failed to get users: HTTP {response.status}")
    
    async def _create_comment(self, parameters: Dict[str, Any], data) -> Dict[str, Any]:
        """Crear un comentario"""
        comment_data = {
            'postId': parameters.get('post_id', data.get('post_id', 1)),
            'name': parameters.get('name', data.get('name', 'Test Commenter')),
            'email': parameters.get('email', data.get('email', 'test@example.com')),
            'body': parameters.get('body', data.get('comment_body', 'Test comment'))
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(f"{self.base_url}/comments", json=comment_data) as response:
                if response.status == 201:
                    result = await response.json()
                    logger.info(f"Created comment with ID: {result.get('id')}")
                    return {
                        'success': True,
                        'comment_id': result.get('id'),
                        'comment_data': result,
                        'action': 'create_comment'
                    }
                else:
                    raise Exception(f"Failed to create comment: HTTP {response.status}")
    
    async def evaluate_condition(self, parameters: Dict[str, Any], data) -> bool:
        """Evaluar condición basada en datos"""
        condition_type = parameters.get('condition_type', 'always_true')
        
        if condition_type == 'always_true':
            return True
        elif condition_type == 'has_posts':
            posts = data.get('posts', [])
            return len(posts) > 0
        elif condition_type == 'user_count_gt':
            users = data.get('users', [])
            threshold = parameters.get('threshold', 5)
            return len(users) > threshold
        elif condition_type == 'post_title_contains':
            posts = data.get('posts', [])
            keyword = parameters.get('keyword', '').lower()
            for post in posts:
                if keyword in post.get('title', '').lower():
                    return True
            return False
        else:
            return True
    
    async def transform_data(self, parameters: Dict[str, Any], data) -> Dict[str, Any]:
        """Transformar datos"""
        transform_type = parameters.get('transform_type', 'passthrough')
        
        if transform_type == 'extract_titles':
            posts = data.get('posts', [])
            titles = [post.get('title', '') for post in posts]
            return {'titles': titles, 'title_count': len(titles)}
        
        elif transform_type == 'user_summary':
            users = data.get('users', [])
            summary = {
                'total_users': len(users),
                'user_names': [user.get('name', '') for user in users],
                'domains': list(set([user.get('email', '').split('@')[1] 
                                   for user in users if '@' in user.get('email', '')]))
            }
            return summary
        
        elif transform_type == 'post_stats':
            posts = data.get('posts', [])
            stats = {
                'total_posts': len(posts),
                'avg_title_length': sum(len(p.get('title', '')) for p in posts) / len(posts) if posts else 0,
                'unique_users': len(set(p.get('userId') for p in posts))
            }
            return stats
        
        else:
            return data.payload if hasattr(data, 'payload') else {}
    
    def get_webhook_config(self) -> Dict[str, Any]:
        """Configuración de webhook (simulado)"""
        return {
            'webhook_url': f"{self.base_url}/webhook-simulation",
            'supported_events': ['post.created', 'comment.added', 'user.updated'],
            'secret': 'jsonplaceholder_webhook_secret'
        }