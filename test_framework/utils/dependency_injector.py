"""依赖注入容器

用于管理各个组件之间的依赖关系，实现核心逻辑与外部依赖分离
"""

import logging
from typing import Dict, Any, Type, TypeVar, Optional, Callable

logger = logging.getLogger(__name__)

T = TypeVar('T')


class DependencyInjector:
    """依赖注入容器
    
    用于管理组件的注册和解析，支持单例和工厂模式
    """
    
    def __init__(self):
        self._services: Dict[str, Dict[str, Any]] = {}
        self._instances: Dict[str, Any] = {}
    
    def register( 
        self, 
        name: str, 
        service_type: Type[T], 
        dependencies: Optional[Dict[str, str]] = None, 
        singleton: bool = True, 
        factory: Optional[Callable[..., T]] = None
    ) -> None:
        """注册服务
        
        Args:
            name: 服务名称
            service_type: 服务类型
            dependencies: 依赖关系映射，键为服务构造函数参数名，值为依赖服务名称
            singleton: 是否为单例模式
            factory: 工厂函数，用于创建服务实例
        """
        self._services[name] = {
            'type': service_type,
            'dependencies': dependencies or {},
            'singleton': singleton,
            'factory': factory
        }
        logger.info(f"已注册服务: {name} (类型: {service_type.__name__}, 单例: {singleton})")
    
    def register_instance(self, name: str, instance: Any) -> None:
        """注册已创建的实例
        
        Args:
            name: 服务名称
            instance: 服务实例
        """
        self._instances[name] = instance
        logger.info(f"已注册实例: {name} (类型: {type(instance).__name__})")
    
    def get(self, name: str) -> Any:
        """获取服务实例
        
        Args:
            name: 服务名称
        
        Returns:
            服务实例
        
        Raises:
            ValueError: 服务未注册
        """
        if name in self._instances:
            return self._instances[name]
        
        if name not in self._services:
            raise ValueError(f"服务 '{name}' 未注册")
        
        service_info = self._services[name]
        service_type = service_info['type']
        dependencies = service_info['dependencies']
        singleton = service_info['singleton']
        factory = service_info['factory']
        
        # 解析依赖
        resolved_deps = {}
        for param_name, dep_name in dependencies.items():
            resolved_deps[param_name] = self.get(dep_name)
        
        # 创建实例
        if factory:
            instance = factory(**resolved_deps)
        else:
            instance = service_type(**resolved_deps)
        
        # 如果是单例，保存实例
        if singleton:
            self._instances[name] = instance
        
        logger.debug(f"已创建服务实例: {name} (类型: {type(instance).__name__})")
        return instance
    
    def get_all(self) -> Dict[str, Any]:
        """获取所有已注册的服务实例
        
        Returns:
            所有服务实例的字典
        """
        instances = {}
        for name in self._services:
            instances[name] = self.get(name)
        return instances
    
    def clear(self) -> None:
        """清除所有已创建的实例
        
        用于测试或重置容器状态
        """
        self._instances.clear()
        logger.info("已清除所有服务实例")
    
    def has(self, name: str) -> bool:
        """检查服务是否已注册
        
        Args:
            name: 服务名称
        
        Returns:
            服务是否已注册
        """
        return name in self._services or name in self._instances


# 创建全局依赖注入容器
global_injector = DependencyInjector()


def inject(service_name: str):
    """依赖注入装饰器
    
    用于自动注入服务到类的属性中
    
    Args:
        service_name: 服务名称
    """
    def decorator(func: Callable):
        def wrapper(*args, **kwargs):
            instance = func(*args, **kwargs)
            setattr(instance, service_name, global_injector.get(service_name))
            return instance
        return wrapper
    return decorator


def injectable(name: str, dependencies: Optional[Dict[str, str]] = None, singleton: bool = True):
    """可注入类装饰器
    
    用于自动注册类为可注入服务
    
    Args:
        name: 服务名称
        dependencies: 依赖关系
        singleton: 是否为单例模式
    """
    def decorator(cls: Type[T]) -> Type[T]:
        global_injector.register(name, cls, dependencies=dependencies, singleton=singleton)
        return cls
    return decorator
