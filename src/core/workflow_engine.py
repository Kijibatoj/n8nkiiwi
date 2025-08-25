import asyncio
import json
import logging
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, field
from enum import Enum
import uuid
from datetime import datetime

logger = logging.getLogger(__name__)


class NodeType(Enum):
    TRIGGER = "trigger"
    ACTION = "action"
    CONDITION = "condition"
    TRANSFORM = "transform"


class NodeStatus(Enum):
    PENDING = "pending"
    RUNNING = "running" 
    SUCCESS = "success"
    ERROR = "error"
    SKIPPED = "skipped"


@dataclass
class WorkflowData:
    """Datos que fluyen a través del workflow"""
    payload: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    context: Dict[str, Any] = field(default_factory=dict)
    
    def get(self, key: str, default=None):
        return self.payload.get(key, default)
    
    def set(self, key: str, value: Any):
        self.payload[key] = value


@dataclass 
class Node:
    """Nodo del workflow similar a n8n"""
    id: str
    name: str
    type: NodeType
    connector_type: str
    parameters: Dict[str, Any] = field(default_factory=dict)
    position: Dict[str, int] = field(default_factory=dict)
    connections: List[str] = field(default_factory=list)
    status: NodeStatus = NodeStatus.PENDING
    
    def __post_init__(self):
        if not self.id:
            self.id = str(uuid.uuid4())


@dataclass
class Workflow:
    """Workflow que contiene nodos y conexiones"""
    id: str
    name: str
    nodes: List[Node] = field(default_factory=list)
    active: bool = True
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)
    
    def __post_init__(self):
        if not self.id:
            self.id = str(uuid.uuid4())
    
    def add_node(self, node: Node):
        """Añadir nodo al workflow"""
        self.nodes.append(node)
        self.updated_at = datetime.now()
    
    def get_node(self, node_id: str) -> Optional[Node]:
        """Obtener nodo por ID"""
        for node in self.nodes:
            if node.id == node_id:
                return node
        return None
    
    def get_trigger_nodes(self) -> List[Node]:
        """Obtener nodos trigger del workflow"""
        return [node for node in self.nodes if node.type == NodeType.TRIGGER]


class WorkflowEngine:
    """Motor de workflows similar a n8n"""
    
    def __init__(self):
        self.workflows: Dict[str, Workflow] = {}
        self.connectors: Dict[str, Any] = {}
        self.running_executions: Dict[str, Dict] = {}
        
    def register_connector(self, connector_type: str, connector_class):
        """Registrar un conector (GitLab, Taiga, etc.)"""
        self.connectors[connector_type] = connector_class
        logger.info(f"Registered connector: {connector_type}")
    
    def create_workflow(self, name: str) -> Workflow:
        """Crear nuevo workflow"""
        workflow = Workflow(id=str(uuid.uuid4()), name=name)
        self.workflows[workflow.id] = workflow
        logger.info(f"Created workflow: {name} ({workflow.id})")
        return workflow
    
    def get_workflow(self, workflow_id: str) -> Optional[Workflow]:
        """Obtener workflow por ID"""
        return self.workflows.get(workflow_id)
    
    async def execute_workflow(self, workflow_id: str, initial_data: WorkflowData = None) -> Dict[str, Any]:
        """Ejecutar workflow completo"""
        workflow = self.get_workflow(workflow_id)
        if not workflow:
            raise ValueError(f"Workflow not found: {workflow_id}")
        
        if not workflow.active:
            logger.warning(f"Workflow {workflow_id} is not active")
            return {"status": "skipped", "reason": "workflow_inactive"}
        
        execution_id = str(uuid.uuid4())
        execution_context = {
            "id": execution_id,
            "workflow_id": workflow_id,
            "started_at": datetime.now(),
            "status": "running",
            "data": initial_data or WorkflowData()
        }
        
        self.running_executions[execution_id] = execution_context
        
        try:
            # Ejecutar nodos trigger primero
            trigger_nodes = workflow.get_trigger_nodes()
            if not trigger_nodes:
                logger.warning(f"No trigger nodes found in workflow {workflow_id}")
                return {"status": "error", "reason": "no_trigger_nodes"}
            
            # Ejecutar cada trigger node
            for trigger_node in trigger_nodes:
                await self._execute_node_chain(workflow, trigger_node, execution_context["data"])
            
            execution_context["status"] = "completed"
            execution_context["completed_at"] = datetime.now()
            
            return {
                "status": "success", 
                "execution_id": execution_id,
                "data": execution_context["data"].payload
            }
            
        except Exception as e:
            logger.error(f"Workflow execution failed: {str(e)}")
            execution_context["status"] = "error"
            execution_context["error"] = str(e)
            return {"status": "error", "error": str(e)}
        
        finally:
            if execution_id in self.running_executions:
                del self.running_executions[execution_id]
    
    async def _execute_node_chain(self, workflow: Workflow, start_node: Node, data: WorkflowData):
        """Ejecutar cadena de nodos a partir de un nodo inicial"""
        current_node = start_node
        visited_nodes = set()
        
        while current_node and current_node.id not in visited_nodes:
            visited_nodes.add(current_node.id)
            
            # Ejecutar nodo actual
            await self._execute_node(current_node, data)
            
            # Obtener siguiente nodo
            if current_node.connections:
                next_node_id = current_node.connections[0]  # Tomar primera conexión
                current_node = workflow.get_node(next_node_id)
            else:
                break
    
    async def _execute_node(self, node: Node, data: WorkflowData):
        """Ejecutar un nodo individual"""
        logger.info(f"Executing node: {node.name} ({node.id})")
        
        node.status = NodeStatus.RUNNING
        
        try:
            # Obtener conector
            if node.connector_type not in self.connectors:
                raise ValueError(f"Connector not found: {node.connector_type}")
            
            connector_class = self.connectors[node.connector_type]
            connector = connector_class(**node.parameters)
            
            # Ejecutar según tipo de nodo
            if node.type == NodeType.TRIGGER:
                # Los triggers generalmente no modifican datos, solo los pasan
                pass
            elif node.type == NodeType.ACTION:
                result = await connector.execute_action(node.parameters, data)
                if result:
                    data.payload.update(result)
            elif node.type == NodeType.CONDITION:
                # Evaluar condición
                condition_result = await connector.evaluate_condition(node.parameters, data)
                data.set("condition_result", condition_result)
            elif node.type == NodeType.TRANSFORM:
                # Transformar datos
                transformed_data = await connector.transform_data(node.parameters, data)
                data.payload.update(transformed_data)
            
            node.status = NodeStatus.SUCCESS
            logger.info(f"Node executed successfully: {node.name}")
            
        except Exception as e:
            node.status = NodeStatus.ERROR
            logger.error(f"Node execution failed: {node.name} - {str(e)}")
            raise
    
    def list_workflows(self) -> List[Dict[str, Any]]:
        """Listar todos los workflows"""
        return [
            {
                "id": w.id,
                "name": w.name,
                "active": w.active,
                "nodes_count": len(w.nodes),
                "created_at": w.created_at.isoformat(),
                "updated_at": w.updated_at.isoformat()
            }
            for w in self.workflows.values()
        ]
    
    def get_execution_status(self, execution_id: str) -> Optional[Dict[str, Any]]:
        """Obtener estado de ejecución"""
        return self.running_executions.get(execution_id)


# Instancia global del motor de workflows
workflow_engine = WorkflowEngine()