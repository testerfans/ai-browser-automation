"""日志管理工具

实现详细的日志记录功能，支持不同日志级别、日志格式、日志文件轮转等
"""

import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional


class LoggerManager:
    """日志管理器
    
    用于配置和管理日志记录，支持多种日志处理方式
    """
    
    def __init__(self):
        self._loggers = {}
        self._root_logger = logging.getLogger()
        self._configured = False
    
    def configure(
        self,
        log_level: str = "INFO",
        log_file: Optional[str] = None,
        log_dir: Optional[str] = None,
        log_format: Optional[str] = None,
        max_bytes: int = 10 * 1024 * 1024,  # 10MB
        backup_count: int = 5,
        enable_console: bool = True
    ) -> None:
        """配置日志系统
        
        Args:
            log_level: 日志级别，可选值：DEBUG, INFO, WARNING, ERROR, CRITICAL
            log_file: 日志文件名
            log_dir: 日志文件目录
            log_format: 日志格式
            max_bytes: 单个日志文件最大字节数，用于日志轮转
            backup_count: 日志文件备份数量
            enable_console: 是否启用控制台日志
        """
        if self._configured:
            logging.warning("日志系统已经配置，将重新配置")
            # 清除现有的handler
            for handler in self._root_logger.handlers[:]:
                self._root_logger.removeHandler(handler)
        
        # 设置日志级别
        level = getattr(logging, log_level.upper(), logging.INFO)
        self._root_logger.setLevel(level)
        
        # 设置日志格式
        default_format = "%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s"
        formatter = logging.Formatter(log_format or default_format)
        
        # 启用控制台日志
        if enable_console:
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setLevel(level)
            console_handler.setFormatter(formatter)
            self._root_logger.addHandler(console_handler)
        
        # 启用文件日志
        if log_file:
            if log_dir:
                Path(log_dir).mkdir(parents=True, exist_ok=True)
                log_file_path = os.path.join(log_dir, log_file)
            else:
                log_file_path = log_file
            
            # 使用RotatingFileHandler实现日志轮转
            file_handler = logging.handlers.RotatingFileHandler(
                log_file_path,
                maxBytes=max_bytes,
                backupCount=backup_count,
                encoding="utf-8"
            )
            file_handler.setLevel(level)
            file_handler.setFormatter(formatter)
            self._root_logger.addHandler(file_handler)
        
        self._configured = True
        logging.info(f"日志系统配置完成，日志级别: {log_level}")
    
    def get_logger(self, name: str = None) -> logging.Logger:
        """获取日志记录器
        
        Args:
            name: 日志记录器名称
        
        Returns:
            logging.Logger: 日志记录器实例
        """
        if name is None:
            return self._root_logger
        
        if name not in self._loggers:
            self._loggers[name] = logging.getLogger(name)
        
        return self._loggers[name]
    
    def set_level(self, level: str, logger_name: str = None) -> None:
        """设置日志级别
        
        Args:
            level: 日志级别
            logger_name: 日志记录器名称，None表示根记录器
        """
        log_level = getattr(logging, level.upper(), logging.INFO)
        if logger_name:
            logger = self.get_logger(logger_name)
            logger.setLevel(log_level)
        else:
            self._root_logger.setLevel(log_level)
        logging.info(f"已设置日志级别为: {level}")
    
    def add_file_handler(
        self,
        log_file: str,
        log_dir: Optional[str] = None,
        log_level: str = "INFO",
        max_bytes: int = 10 * 1024 * 1024,
        backup_count: int = 5,
        log_format: Optional[str] = None
    ) -> None:
        """添加文件处理器
        
        Args:
            log_file: 日志文件名
            log_dir: 日志文件目录
            log_level: 日志级别
            max_bytes: 单个日志文件最大字节数
            backup_count: 日志文件备份数量
            log_format: 日志格式
        """
        if log_dir:
            Path(log_dir).mkdir(parents=True, exist_ok=True)
            log_file_path = os.path.join(log_dir, log_file)
        else:
            log_file_path = log_file
        
        level = getattr(logging, log_level.upper(), logging.INFO)
        default_format = "%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s"
        formatter = logging.Formatter(log_format or default_format)
        
        file_handler = logging.handlers.RotatingFileHandler(
            log_file_path,
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding="utf-8"
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        
        self._root_logger.addHandler(file_handler)
        logging.info(f"已添加文件日志处理器: {log_file_path}")


# 创建全局日志管理器实例
global_logger_manager = LoggerManager()


# 便捷函数
def get_logger(name: str = None) -> logging.Logger:
    """获取日志记录器
    
    Args:
        name: 日志记录器名称
    
    Returns:
        logging.Logger: 日志记录器实例
    """
    return global_logger_manager.get_logger(name)


def configure_logger(**kwargs) -> None:
    """配置日志系统
    
    Args:
        **kwargs: 日志配置参数
    """
    global_logger_manager.configure(**kwargs)


def set_log_level(level: str, logger_name: str = None) -> None:
    """设置日志级别
    
    Args:
        level: 日志级别
        logger_name: 日志记录器名称
    """
    global_logger_manager.set_level(level, logger_name)
