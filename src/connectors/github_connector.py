"""
Conector para GitHub API pública - Sin autenticación requerida
https://api.github.com
"""
import logging
import aiohttp
from typing import Dict, Any, Optional
from ..core.base_connector import BaseConnector

logger = logging.getLogger(__name__)


class GitHubConnector(BaseConnector):
    """Conector para GitHub API pública"""
    
    def __init__(self, **config):
        super().__init__(**config)
        self.base_url = config.get('url', 'https://api.github.com')
        self.token = config.get('token', '')  # Token opcional
        self.headers = {
            'Accept': 'application/vnd.github.v3+json',
            'User-Agent': 'FlowCraft-Automation/2.0'
        }
        if self.token:
            self.headers['Authorization'] = f'token {self.token}'
        
        logger.info(f"GitHub connector initialized with URL: {self.base_url}")
    
    async def test_connection(self) -> bool:
        """Probar conexión a GitHub API"""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(f"{self.base_url}/users/octocat", 
                                     headers=self.headers) as response:
                    return response.status == 200
        except Exception:
            return False
    
    async def execute_action(self, parameters: Dict[str, Any], data) -> Optional[Dict[str, Any]]:
        """Ejecutar acción en GitHub"""
        action_type = parameters.get('action_type', 'get_user')
        
        try:
            if action_type == 'get_user':
                return await self._get_user(parameters)
            elif action_type == 'get_repos':
                return await self._get_repos(parameters)
            elif action_type == 'get_repo_issues':
                return await self._get_repo_issues(parameters)
            elif action_type == 'search_repos':
                return await self._search_repos(parameters)
            elif action_type == 'get_user_events':
                return await self._get_user_events(parameters)
            else:
                raise ValueError(f"Unknown action type: {action_type}")
                
        except Exception as e:
            logger.error(f"GitHub action failed: {str(e)}")
            raise
    
    async def _get_user(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Obtener información de usuario"""
        username = parameters.get('username', 'octocat')
        
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{self.base_url}/users/{username}", 
                                 headers=self.headers) as response:
                if response.status == 200:
                    user = await response.json()
                    logger.info(f"Retrieved user: {username}")
                    return {
                        'success': True,
                        'user': user,
                        'action': 'get_user'
                    }
                else:
                    raise Exception(f"Failed to get user: HTTP {response.status}")
    
    async def _get_repos(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Obtener repositorios de un usuario"""
        username = parameters.get('username', 'octocat')
        per_page = min(parameters.get('per_page', 10), 30)  # Límite API
        
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{self.base_url}/users/{username}/repos",
                                 params={'per_page': per_page, 'sort': 'updated'},
                                 headers=self.headers) as response:
                if response.status == 200:
                    repos = await response.json()
                    logger.info(f"Retrieved {len(repos)} repositories for {username}")
                    return {
                        'success': True,
                        'repos': repos,
                        'count': len(repos),
                        'username': username,
                        'action': 'get_repos'
                    }
                else:
                    raise Exception(f"Failed to get repos: HTTP {response.status}")
    
    async def _get_repo_issues(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Obtener issues de un repositorio"""
        owner = parameters.get('owner', 'octocat')
        repo = parameters.get('repo', 'Hello-World')
        state = parameters.get('state', 'open')
        per_page = min(parameters.get('per_page', 10), 30)
        
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{self.base_url}/repos/{owner}/{repo}/issues",
                                 params={'state': state, 'per_page': per_page},
                                 headers=self.headers) as response:
                if response.status == 200:
                    issues = await response.json()
                    logger.info(f"Retrieved {len(issues)} issues from {owner}/{repo}")
                    return {
                        'success': True,
                        'issues': issues,
                        'count': len(issues),
                        'repo': f"{owner}/{repo}",
                        'action': 'get_repo_issues'
                    }
                else:
                    raise Exception(f"Failed to get issues: HTTP {response.status}")
    
    async def _search_repos(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Buscar repositorios"""
        query = parameters.get('query', 'language:python')
        sort = parameters.get('sort', 'stars')
        per_page = min(parameters.get('per_page', 10), 30)
        
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{self.base_url}/search/repositories",
                                 params={'q': query, 'sort': sort, 'per_page': per_page},
                                 headers=self.headers) as response:
                if response.status == 200:
                    result = await response.json()
                    repos = result.get('items', [])
                    logger.info(f"Found {len(repos)} repositories for query: {query}")
                    return {
                        'success': True,
                        'repos': repos,
                        'total_count': result.get('total_count', 0),
                        'count': len(repos),
                        'query': query,
                        'action': 'search_repos'
                    }
                else:
                    raise Exception(f"Failed to search repos: HTTP {response.status}")
    
    async def _get_user_events(self, parameters: Dict[str, Any]) -> Dict[str, Any]:
        """Obtener eventos públicos de un usuario"""
        username = parameters.get('username', 'octocat')
        per_page = min(parameters.get('per_page', 10), 30)
        
        async with aiohttp.ClientSession() as session:
            async with session.get(f"{self.base_url}/users/{username}/events/public",
                                 params={'per_page': per_page},
                                 headers=self.headers) as response:
                if response.status == 200:
                    events = await response.json()
                    logger.info(f"Retrieved {len(events)} events for {username}")
                    return {
                        'success': True,
                        'events': events,
                        'count': len(events),
                        'username': username,
                        'action': 'get_user_events'
                    }
                else:
                    raise Exception(f"Failed to get events: HTTP {response.status}")
    
    async def evaluate_condition(self, parameters: Dict[str, Any], data) -> bool:
        """Evaluar condición basada en datos de GitHub"""
        condition_type = parameters.get('condition_type', 'always_true')
        
        if condition_type == 'always_true':
            return True
        elif condition_type == 'has_repos':
            repos = data.get('repos', [])
            return len(repos) > 0
        elif condition_type == 'repo_has_issues':
            issues = data.get('issues', [])
            return len(issues) > 0
        elif condition_type == 'user_has_followers':
            user = data.get('user', {})
            min_followers = parameters.get('min_followers', 1)
            return user.get('followers', 0) >= min_followers
        elif condition_type == 'repo_language':
            repos = data.get('repos', [])
            target_language = parameters.get('language', 'Python')
            for repo in repos:
                if repo.get('language') == target_language:
                    return True
            return False
        else:
            return True
    
    async def transform_data(self, parameters: Dict[str, Any], data) -> Dict[str, Any]:
        """Transformar datos de GitHub"""
        transform_type = parameters.get('transform_type', 'passthrough')
        
        if transform_type == 'repo_summary':
            repos = data.get('repos', [])
            summary = {
                'total_repos': len(repos),
                'languages': list(set([r.get('language') for r in repos if r.get('language')])),
                'total_stars': sum(r.get('stargazers_count', 0) for r in repos),
                'total_forks': sum(r.get('forks_count', 0) for r in repos),
                'repo_names': [r.get('name') for r in repos]
            }
            return summary
        
        elif transform_type == 'issue_summary':
            issues = data.get('issues', [])
            summary = {
                'total_issues': len(issues),
                'open_issues': len([i for i in issues if i.get('state') == 'open']),
                'labels': list(set([l.get('name') for i in issues for l in i.get('labels', [])])),
                'assignees': list(set([a.get('login') for i in issues for a in i.get('assignees', [])]))
            }
            return summary
        
        elif transform_type == 'user_profile':
            user = data.get('user', {})
            profile = {
                'login': user.get('login'),
                'name': user.get('name'),
                'company': user.get('company'),
                'location': user.get('location'),
                'followers': user.get('followers', 0),
                'following': user.get('following', 0),
                'public_repos': user.get('public_repos', 0)
            }
            return profile
        
        else:
            return data.payload if hasattr(data, 'payload') else {}
    
    def get_webhook_config(self) -> Dict[str, Any]:
        """Configuración de webhook para GitHub"""
        return {
            'webhook_url': f"{self.base_url}/webhook-simulation",
            'supported_events': ['push', 'pull_request', 'issues', 'release'],
            'secret': 'github_webhook_secret'
        }