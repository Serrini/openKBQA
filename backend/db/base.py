from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional


class DatabaseClient(ABC):

    @abstractmethod
    def execute_query(self, query: str, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        pass
    
    @abstractmethod
    def get_query_language(self) -> str:
        pass
    
    @abstractmethod
    def close(self):
        pass

